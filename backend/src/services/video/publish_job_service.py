"""
services/video/publish_job_service.py — публикация VideoRenderJob (Фаза 8.3).

ЧТО ДЕЛАЕТ:
  enqueue_publish_jobs(job_id) — создаёт VideoPublishJob по строке на платформу
  run_publish_job(publish_job_id) — исполняет ОДНУ публикацию

DRY-RUN (settings.PUBLISH_DRY_RUN=True, дефолт): прогоняются ВСЕ шаги —
    валидация, сборка текстов, HEAD-проверка публичного URL, переходы
    статусов — кроме собственно вызова API платформы. Реальные адаптеры
    появятся на 8.6/8.7 и подключатся сюда же.

ПРЕДОХРАНИТЕЛИ (каждый закрывает конкретный дорогой сбой):
  1. review_status == 'approved'      -> случайный ролик не улетит в ленту
  2. UNIQUE(job, platform) в БД       -> дубль в ленте невозможен
  3. attempts >= PUBLISH_MAX_ATTEMPTS -> нет вечных ретраев
  4. compliance-проверка текстов      -> нет ограничений от платформ
  5. HEAD публичного URL (для IG)     -> Meta не упрётся в 404
Паттерн сессии — как в thumbnail_job_service.py.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

from src.config import settings
from src.db.database import SessionLocal
from src.db.models import VideoRenderJob, VideoPublishJob, GeneratedScript
from src.services.video.caption import build_captions
from src.services.video.publish.base import (
    ALL_PLATFORMS, PLATFORM_INSTAGRAM, PLATFORM_YOUTUBE,
    ST_DONE, ST_FAILED, ST_PENDING, ST_PUBLISHING,
    DRYRUN_URL_PREFIX, PublishResult, build_public_url,
    probe_duration, validate_media_file,
)
from src.services.video.publish.schedule import next_slot

logger = logging.getLogger(__name__)

_UPLOADS_PREFIX = "uploads/"
_MEDIA_MOUNT = "/media/"


def _to_media_url(path: Optional[str]) -> Optional[str]:
    """
    Путь на диске -> относительный URL под /media.
    Логика ИДЕНТИЧНА api/routers/video.py::_to_media_url — URL обязан
    совпадать байт-в-байт с тем, что реально отдаёт StaticFiles.
    """
    if not path or not os.path.isfile(path):
        return None
    norm = path.replace("\\", "/")
    if norm.startswith(_UPLOADS_PREFIX):
        return _MEDIA_MOUNT + norm[len(_UPLOADS_PREFIX):]
    return None


# =====================================================================
# 1. Постановка в очередь
# =====================================================================
def enqueue_publish_jobs(job_id: int, *, db=None, platforms=None,
                         dry_run: Optional[bool] = None,
                         publish_now: bool = False,
                         at=None) -> dict:
    """
    Создаёт VideoPublishJob для одобренного рендер-джоба (по строке на платформу).

    Идемпотентно: уже существующие (job, platform) пропускаются —
    защищено UNIQUE-констрейнтом в БД.
    """
    owns = db is None
    s = db or SessionLocal()
    res = {"job_id": job_id, "ok": False, "created": [], "skipped": [], "error": None}
    try:
        job: Optional[VideoRenderJob] = s.get(VideoRenderJob, job_id)
        if job is None:
            res["error"] = f"VideoRenderJob id={job_id} не найден"
            return res
        if job.status != "done":
            res["error"] = f"job.status={job.status!r}, нужен 'done'"
            return res
        if job.review_status != "approved":
            res["error"] = (f"job.review_status={job.review_status!r}, нужен 'approved' "
                            f"(полуавтомат: публикуем только одобренное)")
            return res
        if not job.output_path or not os.path.isfile(job.output_path):
            res["error"] = f"нет файла видео: {job.output_path!r}"
            return res

        media_url = _to_media_url(job.output_path)
        effective_dry = settings.PUBLISH_DRY_RUN if dry_run is None else bool(dry_run)

        for platform in (platforms or ALL_PLATFORMS):
            exists = (s.query(VideoPublishJob)
                      .filter(VideoPublishJob.video_render_job_id == job.id,
                              VideoPublishJob.platform == platform)
                      .first())
            if exists:
                res["skipped"].append({"platform": platform, "id": exists.id,
                                       "status": exists.status})
                continue
            # Слот: ближайшее свободное окно для ЭТОЙ платформы.
            # taken — уже запланированные времена, чтобы не поставить
            # два поста в одно окно (залп читается платформами как спам).
            taken = [
                r[0] for r in s.query(VideoPublishJob.scheduled_at)
                .filter(VideoPublishJob.platform == platform,
                        VideoPublishJob.scheduled_at.isnot(None),
                        VideoPublishJob.status.in_((ST_PENDING, ST_PUBLISHING)))
                .all()
            ]
            # publish_now: человек нажал «Опубликовать» и ждёт результат.
            # Слоты защищают от ночного залпа при АВТО-публикации; для
            # осознанного ручного действия эта защита только мешает.
            # Приоритет: точное время (слот автопилота) > «сейчас» (ручная
            # публикация) > ближайшее окно PUBLISH_SLOTS (авто-фолбэк).
            if at is not None:
                slot = at
            elif publish_now:
                slot = _now()
            else:
                slot = next_slot(_now(), settings.PUBLISH_SLOTS,
                                 platform=platform, taken=taken)
            pj = VideoPublishJob(
                video_render_job_id=job.id, platform=platform,
                status=ST_PENDING, dry_run=effective_dry, attempts=0,
                media_path=job.output_path, media_url=media_url,
                scheduled_at=slot,
            )
            s.add(pj)
            s.flush()
            res["created"].append({"platform": platform, "id": pj.id,
                                   "scheduled_at": slot.isoformat()})

        s.commit()
        res["ok"] = True
        logger.info("publish_enqueue: job=%s created=%s skipped=%s dry_run=%s",
                    job_id, res["created"], res["skipped"], effective_dry)
        return res
    except Exception as e:
        s.rollback()
        logger.exception("publish_enqueue: инфраструктурный сбой job=%s: %s", job_id, e)
        raise
    finally:
        if owns:
            s.close()


# =====================================================================
# 2. Исполнение одной публикации
# =====================================================================
def run_publish_job(publish_job_id: int, *, db=None) -> dict:
    """
    Исполняет ОДНУ публикацию. Доменная ошибка -> status='failed' + ok=False
    (исключение НЕ бросаем: сбой платформы не должен ронять поллер).
    """
    owns = db is None
    s = db or SessionLocal()
    out = {"publish_job_id": publish_job_id, "ok": False, "platform": None,
           "status": None, "dry_run": None, "external_url": None, "error": None}
    try:
        pj: Optional[VideoPublishJob] = s.get(VideoPublishJob, publish_job_id)
        if pj is None:
            out["error"] = f"VideoPublishJob id={publish_job_id} не найден"
            return out

        out["platform"], out["dry_run"] = pj.platform, pj.dry_run
        if pj.status in (ST_DONE,):
            out.update(ok=True, status=pj.status, external_url=pj.external_url)
            return out
        if pj.attempts >= settings.PUBLISH_MAX_ATTEMPTS:
            out["error"] = (f"исчерпаны попытки ({pj.attempts}/"
                            f"{settings.PUBLISH_MAX_ATTEMPTS})")
            _fail(s, pj, out["error"])
            out["status"] = pj.status
            return out

        job: Optional[VideoRenderJob] = s.get(VideoRenderJob, pj.video_render_job_id)
        if job is None:
            _fail(s, pj, "родительский VideoRenderJob исчез")
            out.update(error=pj.error_message, status=pj.status)
            return out
        if job.review_status != "approved":
            _fail(s, pj, f"review_status={job.review_status!r}, публикация запрещена")
            out.update(error=pj.error_message, status=pj.status)
            return out

        pj.status = ST_PUBLISHING
        pj.attempts += 1
        s.commit()

        # --- 1. файл против спеки платформы ---
        # Длительность меряем ДО заливки: Reels жёстко режет на 90с,
        # узнать это после upload'а 16МБ — дорого. None -> проверка
        # пропускается, публикация не блокируется.
        duration = probe_duration(pj.media_path)
        problems = validate_media_file(pj.media_path, pj.platform, duration)
        if problems:
            _fail(s, pj, "; ".join(problems))
            out.update(error=pj.error_message, status=pj.status)
            return out

        # --- 2. тексты + комплаенс ---
        g = (s.get(GeneratedScript, job.generated_script_id)
             if job.generated_script_id else None)
        if job.format == "clips":
            from src.services.video.clips.clip_caption import build_clips_bundle
            bundle = build_clips_bundle(s, job)
        else:
            bundle = build_captions(
            job_id=job.id, fmt=job.format,
            # source_data нужен для тега реальной лиги и цифры перевеса
            # в заголовке — без него теги статические и часто не те.
            source_data=getattr(g, "source_data", None),
            title=getattr(g, "title", None),
            hook_text=getattr(g, "hook_text", None),
            cta_text=getattr(g, "cta_text", None),
            scenes=getattr(g, "scenes", None),
            music_attribution=job.music_attribution,
        )
        if not bundle.ok:
            _fail(s, pj, "комплаенс: " + "; ".join(bundle.violations))
            out.update(error=pj.error_message, status=pj.status)
            return out

        if pj.platform == PLATFORM_YOUTUBE:
            pj.title, pj.caption = bundle.yt_title, bundle.yt_description
        else:
            pj.title, pj.caption = None, bundle.ig_caption
        s.commit()

        # --- 3. публичный URL (Instagram качает файл сам) ---
        public_url = build_public_url(settings.PUBLIC_BASE_URL, pj.media_url)
        if pj.platform == PLATFORM_INSTAGRAM and not public_url:
            _fail(s, pj, f"нет валидного HTTPS public URL "
                         f"(base={settings.PUBLIC_BASE_URL!r}, media={pj.media_url!r})")
            out.update(error=pj.error_message, status=pj.status)
            return out

        # --- 4. публикация ---
        if pj.dry_run:
            result = PublishResult.ok(
                pj.platform, external_id=f"dryrun-{pj.platform}-{pj.id}",
                # НЕ ссылка на наш .mp4: её легко принять за реальный пост.
                external_url=f"{DRYRUN_URL_PREFIX}{pj.platform}/{pj.id}",
                dry_run=True, public_url=public_url,
                duration_sec=duration,
                note="DRY-RUN: API платформы не вызывался",
                title_len=len(pj.title or ""), caption_len=len(pj.caption or ""),
                tags=bundle.yt_tags if pj.platform == PLATFORM_YOUTUBE else None,
            )
        else:
            result = _publish_real(pj, bundle, public_url)

        if result.success:
            pj.status = ST_DONE
            pj.external_id = result.external_id
            pj.external_url = result.external_url
            pj.published_at = _now()
            pj.error_message = None
            pj.extra = {**(pj.extra or {}), **(result.extra or {})}
            s.commit()
            s.refresh(pj)
            out.update(ok=True, status=pj.status, external_url=pj.external_url)
            logger.info("publish: OK job=%s platform=%s dry_run=%s url=%s",
                        job.id, pj.platform, pj.dry_run, pj.external_url)
        else:
            _fail(s, pj, result.error or "неизвестная ошибка платформы")
            out.update(error=pj.error_message, status=pj.status)
        return out

    except Exception as e:
        s.rollback()
        logger.exception("publish: инфраструктурный сбой pj=%s: %s", publish_job_id, e)
        raise
    finally:
        if owns:
            s.close()


def _publish_real(pj, bundle, public_url) -> PublishResult:
    """
    Диспетчер реальных адаптеров.

    YouTube получает ЛОКАЛЬНЫЙ путь — байты заливаем мы сами (resumable).
    Instagram получит public_url — Meta скачивает файл по HTTPS сама.
    Разные механики, поэтому одна общая сигнатура адаптеров невозможна.

    Импорт внутри функции: адаптеры тянут requests и конфиг платформ,
    а модуль импортируется поллером на каждом тике даже без публикаций.
    """
    if pj.platform == PLATFORM_YOUTUBE:
        from src.services.video.publish.youtube import publish_video

        return publish_video(
            pj.media_path,
            title=pj.title or bundle.yt_title,
            description=pj.caption or bundle.yt_description,
            tags=bundle.yt_tags,
            duration_sec=(pj.extra or {}).get("duration_sec"),
        )

    if pj.platform == PLATFORM_INSTAGRAM:
        from src.services.video.publish.instagram import publish_reel

        # public_url, а не media_path: Meta скачивает файл сама.
        # Валидность URL сервис проверил выше (шаг 3), здесь он гарантированно есть.
        return publish_reel(
            public_url,
            caption=pj.caption or bundle.ig_caption,
            duration_sec=(pj.extra or {}).get("duration_sec"),
        )

    return PublishResult.fail(pj.platform, f"неизвестная платформа: {pj.platform!r}")


def _fail(s, pj, message: str) -> None:
    pj.status = ST_FAILED
    pj.error_message = message[:2000]
    s.commit()
    s.refresh(pj)
    logger.warning("publish: FAIL pj=%s platform=%s: %s", pj.id, pj.platform, message)
    # Алерт в админку. Единая точка окончательного провала -> одна врезка
    # покрывает все пути fail. Импорт локальный: разрыв цикла
    # (alerts -> models, publish -> alerts). Алерт не должен ронять публикацию,
    # поэтому в try/except с логом.
    try:
        from src.services.alerts import raise_alert
        low = (message or "").lower()
        is_quota = "quotaexceeded" in low or "uploadlimitexceeded" in low
        raise_alert(
            s,
            severity="warning" if is_quota else "critical",
            category="quota_hit" if is_quota else "publish_fail",
            title=(
                f"{pj.platform}: квота платформы исчерпана"
                if is_quota
                else f"{pj.platform}: публикация провалена (pj #{pj.id})"
            ),
            message=message,
            # quota дедупим по платформе (одна активная строка, гаснет с новыми
            # сутками). publish_fail разовый по конкретной джобе — не дедупим.
            dedup_key=(f"quota_hit:{pj.platform}" if is_quota else None),
            meta={
                "publish_job_id": pj.id,
                "platform": pj.platform,
                "attempts": pj.attempts,
            },
        )
    except Exception:
        logger.exception("publish: не удалось создать алерт для pj=%s", pj.id)


def _now():
    from src.utils.time_utils import utc_now
    return utc_now()
