"""
publish/instagram.py — публикация Reels через Instagram Graph API (Фаза 8.1).

ТРИ ШАГА, НЕ ОДИН (в отличие от YouTube):
  1) POST /{ig_id}/media  media_type=REELS + video_url  -> creation_id
     Байты НЕ отправляем: Meta скачивает файл с нашего сервера сама.
     Отсюда жёсткое требование к публичному HTTPS URL.
  2) GET /{creation_id}?fields=status_code — ПОЛЛИНГ, пока IN_PROGRESS.
     Meta транскодирует видео у себя, это занимает 10-90 секунд.
  3) POST /{ig_id}/media_publish  creation_id -> id опубликованного медиа.

ПОЧЕМУ ПОЛЛИНГ, А НЕ СРАЗУ PUBLISH: media_publish на необработанном
контейнере вернёт ошибку. Ждём FINISHED.

КВОТА МЯГКАЯ: 100 постов / 24ч (проверено на боевом аккаунте) — против
6 роликов у YouTube. Ретраи здесь не так опасны, но контейнер живёт 24ч,
и повторный шаг 1 создаёт НОВЫЙ контейнер: дубликат поста при неудачном
ретрае на шаге 3 — реальный риск. Поэтому на 3-м шаге не ретраим слепо.

⚠️ У Instagram НЕТ аналога privacy=private. Любой пост сразу публичный.

МОДУЛЬ НЕ ЗНАЕТ ПРО БД И МОДЕЛИ: на вход URL+тексты, на выход PublishResult.
"""
from __future__ import annotations

import logging
import time
from typing import Optional

import requests

from src.config import settings
from src.services.video.publish.base import PLATFORM_INSTAGRAM, PublishResult

logger = logging.getLogger(__name__)

GRAPH = "https://graph.facebook.com/v21.0"

CONNECT_TIMEOUT = 30
READ_TIMEOUT = 120

# Поллинг обработки. 47-секундный Reel обычно готов за 15-40 с.
POLL_INTERVAL = 5
POLL_MAX_SEC = 420          # 7 минут: запас на очередь у Meta

MAX_CAPTION = 2200
MAX_HASHTAGS = 30           # больше — Meta может отклонить или обрезать

REELS_MAX_SEC = 90          # спека base.py: max_duration_sec=90


class InstagramError(Exception):
    """Ошибка API. retryable=True -> имеет смысл повторить попытку."""

    def __init__(self, message: str, *, retryable: bool = False, status: int = 0):
        super().__init__(message)
        self.retryable = retryable
        self.status = status


def _retryable_status(code: int) -> bool:
    return code in (429, 500, 502, 503, 504)


def _explain(payload: dict) -> str:
    """
    Человекочитаемая причина. Meta прячет суть в error_user_msg / code+subcode,
    а message бывает бесполезным ("Invalid parameter").
    """
    err = (payload or {}).get("error") or {}
    parts = [
        err.get("error_user_msg") or err.get("message") or "неизвестная ошибка",
        f"code={err.get('code')}",
    ]
    if err.get("error_subcode"):
        parts.append(f"subcode={err['error_subcode']}")
    if err.get("error_user_title"):
        parts.insert(0, err["error_user_title"])
    return " | ".join(str(p) for p in parts)


def _clean_caption(caption: str) -> str:
    """Обрезка под 2200 символов и лимит хештегов. Всё усечение — в лог."""
    c = caption or ""
    tags = [w for w in c.split() if w.startswith("#")]
    if len(tags) > MAX_HASHTAGS:
        logger.warning("instagram: %d хештегов > %d — лишние будут удалены",
                       len(tags), MAX_HASHTAGS)
        drop = set(tags[MAX_HASHTAGS:])
        c = " ".join(w for w in c.split() if w not in drop)
    if len(c) > MAX_CAPTION:
        logger.warning("instagram: caption %d символов -> обрезан до %d",
                       len(c), MAX_CAPTION)
        c = c[:MAX_CAPTION].rstrip()
    return c


def _create_container(ig_id: str, token: str, video_url: str, caption: str) -> str:
    """Шаг 1. Возвращает creation_id."""
    r = requests.post(
        f"{GRAPH}/{ig_id}/media",
        data={
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "share_to_feed": "true",     # Reel виден и в основной сетке профиля
            "access_token": token,
        },
        timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
    )
    try:
        payload = r.json()
    except ValueError:
        raise InstagramError(f"нечитаемый ответ HTTP {r.status_code}: {r.text[:300]}",
                             retryable=_retryable_status(r.status_code))
    if r.status_code != 200 or "id" not in payload:
        raise InstagramError(f"создание контейнера: {_explain(payload)}",
                             retryable=_retryable_status(r.status_code),
                             status=r.status_code)
    return str(payload["id"])


def _wait_ready(creation_id: str, token: str) -> None:
    """
    Шаг 2. Ждём FINISHED. ERROR/EXPIRED -> исключение с причиной от Meta.

    Отдельно ловим невозможность скачать файл: это самая частая ошибка
    на первом прогоне и она НЕ лечится ретраем — надо править раздачу статики.
    """
    deadline = time.monotonic() + POLL_MAX_SEC
    last = ""
    while time.monotonic() < deadline:
        r = requests.get(
            f"{GRAPH}/{creation_id}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=(CONNECT_TIMEOUT, 60),
        )
        payload = r.json() if r.content else {}
        if r.status_code != 200:
            raise InstagramError(f"опрос статуса: {_explain(payload)}",
                                 retryable=_retryable_status(r.status_code),
                                 status=r.status_code)

        code = payload.get("status_code")
        detail = payload.get("status") or ""
        if code != last:
            logger.info("instagram: контейнер %s -> %s %s",
                        creation_id, code, detail[:160])
            last = code

        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            low = detail.lower()
            if "fetch" in low or "download" in low or "curl" in low:
                raise InstagramError(
                    f"Meta не смогла скачать файл по video_url — проверь, что "
                    f"URL доступен извне по HTTPS с валидным сертификатом "
                    f"({detail[:200]})", retryable=False)
            raise InstagramError(f"обработка не удалась: {code} {detail[:250]}",
                                 retryable=False)
        time.sleep(POLL_INTERVAL)

    raise InstagramError(
        f"контейнер {creation_id} не готов за {POLL_MAX_SEC}с (последний "
        f"статус: {last}). Контейнер живёт 24ч — повтор создаст НОВЫЙ, "
        f"проверь вручную, не опубликовалось ли",
        retryable=False)


def _publish(ig_id: str, token: str, creation_id: str) -> str:
    """
    Шаг 3. Возвращает media_id.

    Ретраи здесь опасны: неясно, прошёл ли предыдущий вызов. Повтор может
    дать второй пост. Отдаём ошибку наверх и разбираемся глазами.
    """
    r = requests.post(
        f"{GRAPH}/{ig_id}/media_publish",
        data={"creation_id": creation_id, "access_token": token},
        timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
    )
    payload = r.json() if r.content else {}
    if r.status_code != 200 or "id" not in payload:
        raise InstagramError(
            f"media_publish: {_explain(payload)} "
            f"(creation_id={creation_id} — проверь профиль перед повтором, "
            f"чтобы не задублировать пост)",
            retryable=False, status=r.status_code)
    return str(payload["id"])


def _permalink(media_id: str, token: str) -> Optional[str]:
    """Реальная ссылка на пост. Некритично: пост уже опубликован."""
    try:
        r = requests.get(f"{GRAPH}/{media_id}",
                         params={"fields": "permalink", "access_token": token},
                         timeout=(CONNECT_TIMEOUT, 30))
        if r.status_code == 200:
            return r.json().get("permalink")
        logger.warning("instagram: permalink недоступен HTTP %d", r.status_code)
    except requests.RequestException as e:
        logger.warning("instagram: permalink не получен: %s", e)
    return None


def publish_reel(
    video_url: str,
    caption: str,
    *,
    duration_sec: Optional[float] = None,
) -> PublishResult:
    """
    Главная точка входа. Исключений наружу не бросает — только PublishResult.
    """
    p = PLATFORM_INSTAGRAM
    try:
        token = settings.INSTAGRAM_ACCESS_TOKEN
        ig_id = settings.INSTAGRAM_BUSINESS_ID
        if not token or not ig_id:
            return PublishResult.fail(
                p, "не заданы INSTAGRAM_ACCESS_TOKEN / INSTAGRAM_BUSINESS_ID")

        if not video_url or not video_url.lower().startswith("https://"):
            return PublishResult.fail(
                p, f"нужен публичный HTTPS URL, получено: {video_url!r}")

        if duration_sec and duration_sec > REELS_MAX_SEC:
            return PublishResult.fail(
                p, f"длительность {duration_sec:.1f}с > {REELS_MAX_SEC}с — "
                   f"Reels через API длиннее не принимает")

        cap = _clean_caption(caption)
        logger.info("instagram: старт публикации Reel url=%s caption=%d симв.",
                    video_url, len(cap))

        creation_id = _create_container(ig_id, token, video_url, cap)
        logger.info("instagram: контейнер создан id=%s, ждём обработки", creation_id)
        _wait_ready(creation_id, token)

        media_id = _publish(ig_id, token, creation_id)
        url = _permalink(media_id, token) or f"https://www.instagram.com/{ig_id}/"
        logger.info("instagram: OK media_id=%s url=%s", media_id, url)

        return PublishResult.ok(
            p, external_id=media_id, external_url=url,
            creation_id=creation_id, caption_len=len(cap),
            note="Reel опубликован ПУБЛИЧНО (приватного режима у IG нет)",
        )

    except InstagramError as e:
        logger.error("instagram: %s (retryable=%s)", e, e.retryable)
        return PublishResult.fail(p, str(e), retryable=e.retryable)
    except requests.RequestException as e:
        logger.error("instagram: сеть: %s", e)
        return PublishResult.fail(p, f"сетевая ошибка: {e}", retryable=True)
    except Exception as e:  # noqa: BLE001 — адаптер не имеет права уронить поллер
        logger.exception("instagram: неожиданная ошибка")
        return PublishResult.fail(p, f"неожиданная ошибка: {type(e).__name__}: {e}")
