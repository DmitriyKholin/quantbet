"""
services/video/thumbnail_job_service.py — превью для VideoRenderJob (Фаза 7.1).

Читает job.output_path, кладёт кадр в jobs/{id}/thumb.jpg, пишет job.thumbnail_path.

ВАЖНОЕ РЕШЕНИЕ: сбой превью НЕ переводит job в 'failed'.
    Видео валидно и публикуемо; превью — вспомогательный артефакт.
    Ронять успешный 'done' из-за косметики нельзя. Ошибка -> лог + ok=False.
    Статус job этот сервис не меняет вообще.

Идемпотентность: если thumb.jpg уже есть и force=False — возвращаем как есть.

Паттерн сессии — как в render_job_service.py:
    owns_session = db is None; try/commit/refresh/finally close.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

from src.db.database import SessionLocal
from src.db.models import VideoRenderJob
from src.services.video.thumbnail import extract_thumbnail, ThumbnailError

logger = logging.getLogger(__name__)

VIDEO_OUTPUT_DIR = os.environ.get("VIDEO_OUTPUT_DIR", "uploads/videos")
THUMB_FILENAME = "thumb.jpg"


def _job_dir(job_id: int) -> str:
    return os.path.join(VIDEO_OUTPUT_DIR, "jobs", str(job_id))


def _job_thumb_path(job_id: int) -> str:
    return os.path.join(_job_dir(job_id), THUMB_FILENAME)


def run_thumbnail_for_job(job_id: int, *, db=None, force: bool = False) -> dict:
    """
    Сделать превью для job и записать thumbnail_path.

    job_id — id VideoRenderJob с заполненным output_path (обычно status='done').
    force  — перегенерировать, даже если превью уже есть.

    Возвращает:
      {'job_id','ok','thumbnail_path','cached','width','height','size_bytes',
       'timecode_sec','brightness','error'}

    Не крашит на доменной ошибке (ok=False). Крашит только на сбое БД (после rollback).
    """
    owns_session = db is None
    session = db or SessionLocal()
    result = {
        "job_id": job_id, "ok": False, "thumbnail_path": None, "cached": False,
        "width": 0, "height": 0, "size_bytes": 0, "timecode_sec": 0.0,
        "brightness": -1.0, "error": None,
    }
    try:
        job: Optional[VideoRenderJob] = session.get(VideoRenderJob, job_id)
        if job is None:
            result["error"] = f"VideoRenderJob id={job_id} не найден"
            logger.warning("thumbnail_job: %s", result["error"])
            return result

        if not job.output_path:
            result["error"] = f"job id={job_id} без output_path (status={job.status})"
            logger.warning("thumbnail_job: %s", result["error"])
            return result

        if not os.path.isfile(job.output_path):
            result["error"] = f"файл видео отсутствует на диске: {job.output_path}"
            logger.warning("thumbnail_job: %s", result["error"])
            return result

        thumb_path = _job_thumb_path(job.id)

        # --- идемпотентность ---
        if not force and job.thumbnail_path and os.path.isfile(job.thumbnail_path):
            result.update(
                ok=True, cached=True, thumbnail_path=job.thumbnail_path,
                size_bytes=os.path.getsize(job.thumbnail_path),
            )
            logger.info("thumbnail_job: job=%s превью уже есть (cached)", job.id)
            return result

        try:
            thumb = extract_thumbnail(job.output_path, thumb_path)
        except ThumbnailError as e:
            result["error"] = f"Thumbnail failed: {e}"
            logger.warning("thumbnail_job: job=%s %s", job.id, result["error"])
            return result

        job.thumbnail_path = thumb.path
        session.commit()
        session.refresh(job)

        result.update(
            ok=True, thumbnail_path=thumb.path, width=thumb.width,
            height=thumb.height, size_bytes=thumb.size_bytes,
            timecode_sec=thumb.timecode_sec, brightness=thumb.brightness,
        )
        logger.info(
            "thumbnail_job: OK job=%s -> %s (%dx%d, %d КБ, t=%.2fs)",
            job.id, thumb.path, thumb.width, thumb.height,
            thumb.size_bytes // 1024, thumb.timecode_sec,
        )
        return result

    except Exception as e:
        session.rollback()
        logger.exception("thumbnail_job: инфраструктурный сбой job=%s: %s", job_id, e)
        raise
    finally:
        if owns_session:
            session.close()
