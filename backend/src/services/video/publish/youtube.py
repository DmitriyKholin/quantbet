"""
publish/youtube.py — заливка Shorts через YouTube Data API v3 (Фаза 8.2).

СИНХРОННЫЙ ПОРТ рабочего клиента TrendGen (там httpx/async, у нас requests):
последовательность вызовов, коды и таймауты скопированы, менялся только
транспорт. Наш поллер живёт в потоке APScheduler (max_instances=1),
блокирующий upload там безопасен.

RESUMABLE, А НЕ MULTIPART:
  1) POST /upload/...?uploadType=resumable&part=snippet,status
     + X-Upload-Content-Length/Type  ->  заголовок Location = upload URL
  2) PUT чанками на Location, Content-Range: bytes a-b/total
     промежуточный ответ 308, финальный 200/201 с JSON видео.
  Обрыв на 16МБ не сжигает всю попытку — докачиваем с нужного смещения.

КВОТА — ГЛАВНОЕ ОГРАНИЧЕНИЕ ФАЗЫ:
  10000 units/сутки, одна заливка = 1600 => ~6 роликов в день.
  Квота тратится и на НЕУДАЧНУЮ попытку. Поэтому ретраим ТОЛЬКО то, что
  лечится повтором (5xx, таймаут, обрыв). На 400/401/403 отдаём fail сразу:
  три ретрая по 1600 units выжгли бы половину суточного лимита впустую.

МОДУЛЬ НЕ ЗНАЕТ ПРО БД И МОДЕЛИ: на вход путь+тексты, на выход PublishResult.
"""
from __future__ import annotations

import json
import logging
import os
import time
from typing import Optional

import requests

from src.config import settings
from src.services.video.publish.base import PLATFORM_YOUTUBE, PublishResult

logger = logging.getLogger(__name__)

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = ("https://www.googleapis.com/upload/youtube/v3/videos"
              "?uploadType=resumable&part=snippet,status")

# Google требует кратности 256 КБ для ПРОМЕЖУТОЧНЫХ чанков.
CHUNK = 8 * 1024 * 1024          # 8 МБ = 32 * 256KB
CONNECT_TIMEOUT = 30
READ_TIMEOUT = 600               # тайминги TrendGen, обкатаны на боевых
CHUNK_RETRIES = 3                # ретраи ОДНОГО чанка, не всей заливки

# Лимиты YouTube. Режем сами: 400 от API стоит лишнего раунда и невнятен.
MAX_TITLE = 100
MAX_DESC = 5000
MAX_TAGS_TOTAL = 460             # лимит 500, оставляем запас на разделители

SHORTS_LIMIT_SEC = 60            # свыше — обычное видео, НЕ ошибка


class YouTubeError(Exception):
    """Ошибка API. retryable=True -> имеет смысл повторить попытку."""

    def __init__(self, message: str, *, retryable: bool = False, status: int = 0):
        super().__init__(message)
        self.retryable = retryable
        self.status = status


def _retryable_status(code: int) -> bool:
    # 5xx — на стороне Google. 429 — слишком часто, поможет пауза.
    return code in (429, 500, 502, 503, 504)


def get_access_token() -> str:
    """
    refresh_token -> access_token (живёт ~1 час). Стоит 0 units квоты.
    Не кэшируем: публикации редкие (2-3/день), кэш дал бы лишнее состояние.
    """
    if not (settings.YOUTUBE_CLIENT_ID and settings.YOUTUBE_CLIENT_SECRET
            and settings.YOUTUBE_REFRESH_TOKEN):
        raise YouTubeError("не заданы YOUTUBE_CLIENT_ID/SECRET/REFRESH_TOKEN")

    r = requests.post(TOKEN_URL, data={
        "client_id": settings.YOUTUBE_CLIENT_ID,
        "client_secret": settings.YOUTUBE_CLIENT_SECRET,
        "refresh_token": settings.YOUTUBE_REFRESH_TOKEN,
        "grant_type": "refresh_token",
    }, timeout=CONNECT_TIMEOUT)

    if r.status_code != 200:
        body = r.text[:400]
        # invalid_grant = токен отозван/протух. Ретрай не поможет никогда.
        if "invalid_grant" in body:
            raise YouTubeError(
                "refresh_token отозван или недействителен — нужно "
                "перевыпустить (myaccount.google.com/permissions)",
                retryable=False, status=r.status_code)
        raise YouTubeError(f"обмен refresh_token не удался HTTP {r.status_code}: {body}",
                           retryable=_retryable_status(r.status_code),
                           status=r.status_code)
    tok = r.json().get("access_token")
    if not tok:
        raise YouTubeError(f"в ответе нет access_token: {r.text[:200]}")
    return tok


def _fullwidth_brackets(text: str) -> str:
    """
    '<' '>' -> '＜' '＞' (U+FF1C/U+FF1E).

    YouTube Data API возвращает invalidTitle/invalidDescription на угловые
    скобки — защита от HTML-инъекций на их стороне. Наш текст содержит
    осмысленное '>' в сравнении вероятностей, поэтому замена, а не вырезание:
    смысл сохраняется, глазом отличить невозможно.
    """
    if not text:
        return ""
    return text.replace("<", "\uff1c").replace(">", "\uff1e")


def _clean_desc(desc: str) -> str:
    """Описание под требования API: скобки + лимит 5000."""
    d = _fullwidth_brackets(desc or "")
    if "<" in (desc or "") or ">" in (desc or ""):
        logger.info("youtube: угловые скобки в description заменены на fullwidth")
    if len(d) > MAX_DESC:
        logger.warning("youtube: description %d символов -> обрезан до %d",
                       len(d), MAX_DESC)
        d = d[:MAX_DESC]
    return d


def _clean_title(title: str) -> str:
    """
    YouTube отклоняет < и > в заголовке. Режем до 100 символов.
    Обрезку логируем: молчаливое усечение маскировало бы баг в caption.py.
    """
    t = _fullwidth_brackets(title or "").strip()
    if not t:
        t = "QuantBet"
    if len(t) > MAX_TITLE:
        logger.warning("youtube: title %d символов -> обрезан до %d", len(t), MAX_TITLE)
        t = t[:MAX_TITLE].rstrip()
    return t


def _clean_tags(tags: Optional[list]) -> list:
    out, total = [], 0
    for tag in (tags or []):
        tag = _fullwidth_brackets(str(tag)).strip()
        if not tag:
            continue
        if total + len(tag) > MAX_TAGS_TOTAL:
            logger.warning("youtube: теги обрезаны на %d-м (лимит длины)", len(out) + 1)
            break
        out.append(tag)
        total += len(tag) + 1
    return out


def _init_session(access_token: str, body: dict, size: int) -> str:
    """Шаг 1: инициализация resumable-сессии. Возвращает upload URL."""
    r = requests.post(
        UPLOAD_URL,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(size),
            "X-Upload-Content-Type": "video/mp4",
        },
        data=json.dumps(body).encode("utf-8"),
        timeout=(CONNECT_TIMEOUT, 120),
    )
    if r.status_code not in (200, 201):
        text = r.text[:600]
        if "quotaExceeded" in text or "uploadLimitExceeded" in text:
            raise YouTubeError(
                "исчерпана суточная квота YouTube (10000 units, "
                "1600 за видео). Публикация возможна завтра.",
                retryable=False, status=r.status_code)
        raise YouTubeError(f"init resumable HTTP {r.status_code}: {text}",
                           retryable=_retryable_status(r.status_code),
                           status=r.status_code)
    location = r.headers.get("Location")
    if not location:
        raise YouTubeError("Google не вернул Location на init-запросе "
                           "(нечем продолжать заливку)")
    return location


def _upload_chunks(upload_url: str, path: str, size: int) -> dict:
    """
    Шаг 2: PUT чанками. 308 = принято, продолжаем. 200/201 = готово.

    Ретраим ОДИН чанк, а не заливку целиком: сессия остаётся валидной,
    повторно шлём только тот кусок, что не долетел.
    """
    sent = 0
    with open(path, "rb") as f:
        while sent < size:
            f.seek(sent)
            data = f.read(CHUNK)
            end = sent + len(data) - 1
            headers = {
                "Content-Length": str(len(data)),
                "Content-Range": f"bytes {sent}-{end}/{size}",
            }
            last_err = None
            for attempt in range(1, CHUNK_RETRIES + 1):
                try:
                    r = requests.put(upload_url, headers=headers, data=data,
                                     timeout=(CONNECT_TIMEOUT, READ_TIMEOUT))
                except requests.RequestException as e:
                    last_err = YouTubeError(f"сеть на чанке {sent}: {e}", retryable=True)
                    logger.warning("youtube: чанк %d попытка %d/%d: %s",
                                   sent, attempt, CHUNK_RETRIES, e)
                    time.sleep(2 * attempt)
                    continue

                if r.status_code == 308:            # Resume Incomplete — норма
                    sent = end + 1
                    logger.info("youtube: залито %.1f/%.1f МБ",
                                sent / 1048576, size / 1048576)
                    break
                if r.status_code in (200, 201):     # финал
                    return r.json()
                if r.status_code == 404:
                    raise YouTubeError("upload-сессия истекла (404) — "
                                       "нужна новая попытка публикации",
                                       retryable=True, status=404)
                if _retryable_status(r.status_code):
                    last_err = YouTubeError(f"HTTP {r.status_code} на чанке {sent}",
                                            retryable=True, status=r.status_code)
                    time.sleep(2 * attempt)
                    continue
                raise YouTubeError(f"чанк {sent}: HTTP {r.status_code}: {r.text[:400]}",
                                   retryable=False, status=r.status_code)
            else:
                raise last_err or YouTubeError(f"чанк {sent} не залит", retryable=True)

    raise YouTubeError("файл отправлен целиком, но YouTube не вернул объект видео")


def publish_video(
    media_path: str,
    title: str,
    description: str,
    tags: Optional[list] = None,
    *,
    duration_sec: Optional[float] = None,
) -> PublishResult:
    """
    Главная точка входа. Исключений наружу не бросает — только PublishResult:
    сервис отличает ошибку публикации от падения кода.
    """
    p = PLATFORM_YOUTUBE
    try:
        if not media_path or not os.path.isfile(media_path):
            return PublishResult.fail(p, f"файл не найден: {media_path!r}")
        size = os.path.getsize(media_path)
        if size == 0:
            return PublishResult.fail(p, "файл пустой (0 байт)")

        if duration_sec and duration_sec > SHORTS_LIMIT_SEC:
            logger.warning("youtube: длительность %.1fс > %dс — ролик выйдет "
                           "обычным видео, НЕ Shorts", duration_sec, SHORTS_LIMIT_SEC)

        privacy = (settings.YOUTUBE_PRIVACY_STATUS or "private").strip().lower()
        if privacy not in ("public", "private", "unlisted"):
            logger.warning("youtube: privacy=%r некорректен -> private", privacy)
            privacy = "private"

        body = {
            "snippet": {
                "title": _clean_title(title),
                "description": _clean_desc(description),
                "tags": _clean_tags(tags),
                "categoryId": str(settings.YOUTUBE_CATEGORY_ID or "17"),
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": False,
            },
        }

        logger.info("youtube: старт заливки %.1f МБ privacy=%s title=%r",
                    size / 1048576, privacy, body["snippet"]["title"][:60])
        token = get_access_token()
        upload_url = _init_session(token, body, size)
        video = _upload_chunks(upload_url, media_path, size)

        vid = video.get("id")
        if not vid:
            return PublishResult.fail(p, f"нет id видео в ответе: {str(video)[:300]}")

        url = f"https://www.youtube.com/shorts/{vid}"
        logger.info("youtube: OK id=%s privacy=%s url=%s", vid, privacy, url)
        return PublishResult.ok(
            p, external_id=vid, external_url=url,
            privacy_status=privacy, size_mb=round(size / 1048576, 1),
            studio_url=f"https://studio.youtube.com/video/{vid}/edit",
        )

    except YouTubeError as e:
        logger.error("youtube: %s (retryable=%s)", e, e.retryable)
        return PublishResult.fail(p, str(e), retryable=e.retryable)
    except Exception as e:  # noqa: BLE001 — адаптер не имеет права уронить поллер
        logger.exception("youtube: неожиданная ошибка")
        return PublishResult.fail(p, f"неожиданная ошибка: {type(e).__name__}: {e}")
