"""Health-check токенов публикации (Фаза 9, приоритет 3).

Проблема: токены протухают тихо. YouTube refresh_token можно отозвать в
Google-аккаунте, Instagram long-lived живёт ~60 дней. Узнаём мы об этом
обычно в момент публикации — когда ролик УЖЕ провалился. Этот джоб бьёт
тревогу ЗАРАНЕЕ, до провала, и пишет алерт в админку.

Стоимость: 0 units квоты YouTube Data API.
  YT — обмен refresh_token на token endpoint (не Data API), уже есть
       get_access_token(). invalid_grant / retryable=False = мёртв.
  IG — Graph debug_token (нужны META_APP_ID|META_APP_SECRET), отдаёт точный
       expires_at. Значит умеем предупреждать за N дней, а не только по факту.

Дедуп: по одному активному алерту на платформу (dedup_key). Токен снова
жив -> resolve_alert гасит активный. Джоб идемпотентен, гоняется раз в 6ч.

Весь код в try/except на каждую платформу: сбой проверки одной не должен
ронять вторую и уж тем более scheduler.
"""
import logging
from datetime import timezone

import requests

from src.config import settings
from src.services.alerts import raise_alert, resolve_alert
from src.utils.time_utils import utc_now

logger = logging.getLogger(__name__)

# Порог раннего предупреждения по IG: за сколько дней до истечения бить warning.
IG_WARN_DAYS = 10
_HTTP_TIMEOUT = 15


REMEDIATION = {
    "youtube_setup": (
        "Настрой YOUTUBE_REFRESH_TOKEN: пройди OAuth Google (scope youtube.upload), "
        "получи refresh_token, впиши в .env, перезапусти scheduler."
    ),
    "youtube_dead": (
        "refresh_token отозван/недействителен. Заново пройди OAuth Google "
        "(scope youtube.upload), обнови YOUTUBE_REFRESH_TOKEN в .env, перезапусти scheduler."
    ),
    "instagram_setup": (
        "Настрой INSTAGRAM_ACCESS_TOKEN: получи long-lived токен в Meta Graph API, "
        "впиши в .env, перезапусти scheduler."
    ),
    "instagram_dead": (
        "Токен недействителен. Перевыпусти long-lived access_token "
        "(Meta Graph /oauth/access_token с META_APP_ID/SECRET), обнови "
        "INSTAGRAM_ACCESS_TOKEN в .env, перезапусти scheduler."
    ),
    "instagram_expiring": (
        "Перевыпусти long-lived access_token до истечения "
        "(Meta Graph /oauth/access_token), обнови INSTAGRAM_ACCESS_TOKEN в .env."
    ),
}


def _check_youtube(s) -> None:
    """0 units: обмен refresh_token. retryable=False -> токен мёртв (critical)."""
    dk = "token_dead:youtube"
    if not settings.YOUTUBE_REFRESH_TOKEN:
        # токен не настроен вовсе — это не «мёртв», а «не подключён»
        raise_alert(
            s, severity="warning", category="token_dead",
            title="YouTube: refresh_token не настроен",
            message="settings.YOUTUBE_REFRESH_TOKEN пуст — публикация в YT невозможна.",
            dedup_key=dk, meta={"platform": "youtube", "configured": False, "remediation": REMEDIATION["youtube_setup"]},
        )
        return

    from src.services.video.publish.youtube import get_access_token, YouTubeError
    try:
        get_access_token()  # успех = токен жив
        resolve_alert(s, dedup_key=dk)  # причина ушла, гасим активный алерт
        logger.info("token_health: YouTube OK")
    except YouTubeError as e:
        if getattr(e, "retryable", False):
            # временная сеть/5xx — это НЕ смерть токена, не шумим в админку
            logger.warning("token_health: YouTube временная ошибка, пропуск: %s", e)
            return
        raise_alert(
            s, severity="critical", category="token_dead",
            title="YouTube: refresh_token отозван/недействителен",
            message=(str(e) or "")[:2000],
            dedup_key=dk,
            meta={"platform": "youtube", "status": getattr(e, "status", 0), "remediation": REMEDIATION["youtube_dead"]},
        )
        logger.error("token_health: YouTube токен МЁРТВ")


def _check_instagram(s) -> None:
    """debug_token -> expires_at. days_left<=0 мёртв (critical),
    <=IG_WARN_DAYS истекает (warning), иначе жив -> resolve."""
    dead_dk = "token_dead:instagram"
    warn_dk = "token_expiring:instagram"

    token = settings.INSTAGRAM_ACCESS_TOKEN
    if not token:
        raise_alert(
            s, severity="warning", category="token_dead",
            title="Instagram: access_token не настроен",
            message="settings.INSTAGRAM_ACCESS_TOKEN пуст — публикация в IG невозможна.",
            dedup_key=dead_dk, meta={"platform": "instagram", "configured": False, "remediation": REMEDIATION["instagram_setup"]},
        )
        return

    if not (settings.META_APP_ID and settings.META_APP_SECRET):
        # без app-креденшелов точный срок не узнать. Деградируем до
        # бинарной проверки жив/мёртв через /me, честно отметив это.
        _check_instagram_liveness(s, token, dead_dk, warn_dk)
        return

    ver = settings.META_GRAPH_VERSION
    app_token = f"{settings.META_APP_ID}|{settings.META_APP_SECRET}"
    try:
        r = requests.get(
            f"https://graph.facebook.com/{ver}/debug_token",
            params={"input_token": token, "access_token": app_token},
            timeout=_HTTP_TIMEOUT,
        )
    except requests.RequestException as e:
        logger.warning("token_health: IG debug_token сеть, пропуск: %s", e)
        return

    if r.status_code != 200:
        logger.warning("token_health: IG debug_token HTTP %s: %s",
                       r.status_code, r.text[:200])
        return

    data = (r.json() or {}).get("data", {})
    is_valid = data.get("is_valid", False)
    expires_at = data.get("expires_at", 0)  # unix, 0 = бессрочный

    if not is_valid:
        resolve_alert(s, dedup_key=warn_dk)
        raise_alert(
            s, severity="critical", category="token_dead",
            title="Instagram: access_token недействителен",
            message=f"debug_token: is_valid=false. error={data.get('error')}",
            dedup_key=dead_dk,
            meta={"platform": "instagram", "debug": data, "remediation": REMEDIATION["instagram_dead"]},
        )
        logger.error("token_health: IG токен МЁРТВ")
        return

    # токен валиден -> гасим возможный dead
    resolve_alert(s, dedup_key=dead_dk)

    if not expires_at:  # 0 = не истекает (или page token) — всё хорошо
        resolve_alert(s, dedup_key=warn_dk)
        logger.info("token_health: IG OK (бессрочный)")
        return

    now_ts = utc_now().replace(tzinfo=timezone.utc).timestamp()
    days_left = int((expires_at - now_ts) // 86400)

    if days_left <= 0:
        resolve_alert(s, dedup_key=warn_dk)
        raise_alert(
            s, severity="critical", category="token_dead",
            title="Instagram: access_token истёк",
            message="debug_token: срок действия истёк, нужен перевыпуск long-lived токена.",
            dedup_key=dead_dk, meta={"platform": "instagram", "days_left": days_left, "remediation": REMEDIATION["instagram_dead"]},
        )
        logger.error("token_health: IG токен ИСТЁК")
    elif days_left <= IG_WARN_DAYS:
        raise_alert(
            s, severity="warning", category="token_expiring",
            title=f"Instagram: токен истекает через {days_left} дн.",
            message="Перевыпусти long-lived access_token до истечения, чтобы публикация не встала.",
            dedup_key=warn_dk, meta={"platform": "instagram", "days_left": days_left, "remediation": REMEDIATION["instagram_expiring"]},
        )
        logger.warning("token_health: IG истекает через %s дн.", days_left)
    else:
        resolve_alert(s, dedup_key=warn_dk)
        logger.info("token_health: IG OK (%s дн. до истечения)", days_left)


def _check_instagram_liveness(s, token, dead_dk, warn_dk) -> None:
    """Фолбэк без app-креденшелов: только жив/мёртв, без точной даты."""
    ver = settings.META_GRAPH_VERSION
    try:
        r = requests.get(
            f"https://graph.facebook.com/{ver}/me",
            params={"fields": "id", "access_token": token},
            timeout=_HTTP_TIMEOUT,
        )
    except requests.RequestException as e:
        logger.warning("token_health: IG /me сеть, пропуск: %s", e)
        return

    if r.status_code == 200:
        resolve_alert(s, dedup_key=dead_dk)
        logger.info("token_health: IG жив (liveness; срок неизвестен без META_APP_*)")
    elif r.status_code in (400, 401):
        resolve_alert(s, dedup_key=warn_dk)
        raise_alert(
            s, severity="critical", category="token_dead",
            title="Instagram: access_token недействителен",
            message=f"/me HTTP {r.status_code}: {r.text[:300]}",
            dedup_key=dead_dk,
            meta={"platform": "instagram", "status": r.status_code, "mode": "liveness", "remediation": REMEDIATION["instagram_dead"]},
        )
        logger.error("token_health: IG токен МЁРТВ (liveness)")
    else:
        logger.warning("token_health: IG /me HTTP %s, пропуск", r.status_code)


def check_token_health() -> dict:
    """Точка входа для scheduler. Открывает свою сессию, обе платформы
    изолированы try/except. Возвращает краткий итог для лога."""
    from src.db.database import SessionLocal
    s = SessionLocal()
    out = {"youtube": "ok", "instagram": "ok"}
    try:
        try:
            _check_youtube(s)
        except Exception:
            logger.exception("token_health: YouTube проверка упала")
            out["youtube"] = "error"
        try:
            _check_instagram(s)
        except Exception:
            logger.exception("token_health: Instagram проверка упала")
            out["instagram"] = "error"
        s.commit()
    finally:
        s.close()
    logger.info("token_health: итог %s", out)
    return out
