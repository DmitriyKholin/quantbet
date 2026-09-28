"""
services/video/subtitles_job_service.py — интеграция субтитров с VideoRenderJob (Фаза 4.3).

Связывает: build_subtitles (4.1/4.2 — наш текст + тайминг Whisper) с жизненным
циклом VideoRenderJob. Читает озвученные сцены (job.scenes с audio_path/duration/
start_offset_sec, заполненные на этапе TTS), генерит один караоке .ass на весь
ролик и пишет путь в job.subtitles_path.

Статусы job (этап субтитров идёт ПОСЛЕ tts_done):
  tts_done -> subs -> subs_done   (успех)
  tts_done -> subs -> failed      (ошибка генерации; не крашим пайплайн)

Предусловие: job.status == 'tts_done' и job.scenes содержит audio_path у сцен.
Стиль берём из job.style (как записан на этапе TTS), fallback 'cinema'.

Путь .ass: uploads/videos/jobs/{job_id}/subs/subtitles.ass

Паттерн сессии — как в tts_job_service/bet_decision_service:
  owns_session = db is None; try/commit/refresh/finally close.
  Идемпотентность: rmtree subs-папки перед генерацией (пере-генерация чистая).
  Не крашим на доменной SubtitlesError -> status='failed' + error_message.
  Крашим только на инфраструктурных сбоях БД (после rollback).
"""
from __future__ import annotations

import os
import shutil
import logging
from typing import Optional

from src.db.database import SessionLocal
from src.db.models import VideoRenderJob
from src.services.video.subtitles import build_subtitles, SubtitlesError

logger = logging.getLogger(__name__)

VIDEO_OUTPUT_DIR = os.environ.get("VIDEO_OUTPUT_DIR", "uploads/videos")
_DEFAULT_STYLE = "cinema"


def _job_subs_dir(job_id: int) -> str:
    """uploads/videos/jobs/{job_id}/subs/ — субтитры джоба."""
    return os.path.join(VIDEO_OUTPUT_DIR, "jobs", str(job_id), "subs")


def run_subtitles_for_job(
    job_id: int,
    *,
    db=None,
    language: str = "ru",
) -> dict:
    """
    Главный вход 4.3: сгенерить караоке .ass для озвученного job и записать путь.

    job_id   — id VideoRenderJob со status='tts_done' (есть scenes с audio_path).
    db       — опц. сессия; если None, сервис владеет своей (owns_session).
    language — язык распознавания тайминга (Whisper), по умолчанию 'ru'.

    Возвращает краткий dict:
      {'job_id','status','subtitles_path','line_count','word_count',
       'total_duration_sec','error_message'}

    Не крашит на ошибке генерации: пишет status='failed' + error_message.
    Крашит только на инфраструктурных сбоях БД (после rollback).
    """
    owns_session = db is None
    session = db or SessionLocal()
    job: Optional[VideoRenderJob] = None
    try:
        job = session.get(VideoRenderJob, job_id)
        if job is None:
            raise SubtitlesError(f"VideoRenderJob id={job_id} не найден")

        # предусловие: озвучка должна быть готова
        if job.status != "tts_done":
            raise SubtitlesError(
                f"job id={job_id} в статусе '{job.status}', ожидался 'tts_done' "
                f"(субтитры генерятся после TTS)"
            )
        if not job.scenes:
            raise SubtitlesError(f"job id={job_id} без scenes (нечего субтитровать)")

        style_key = job.style or _DEFAULT_STYLE

        # --- перевод в 'subs' ---
        job.status = "subs"
        job.progress = 0
        job.error_message = None
        session.commit()
        session.refresh(job)

        # --- генерация (идемпотентно: чистим прошлые субтитры джоба) ---
        subs_dir = _job_subs_dir(job.id)
        shutil.rmtree(subs_dir, ignore_errors=True)
        out_path = os.path.join(subs_dir, "subtitles.ass")

        try:
            result = build_subtitles(
                scenes=job.scenes,
                style_key=style_key,
                out_path=out_path,
                language=language,
            )
        except SubtitlesError as e:
            job.status = "failed"
            job.error_message = f"Subtitles failed: {e}"
            session.commit()
            session.refresh(job)
            logger.warning("subtitles_job_service: генерация упала job=%s: %s", job.id, e)
            return {
                "job_id": job.id, "status": job.status, "subtitles_path": None,
                "line_count": 0, "word_count": 0, "total_duration_sec": 0.0,
                "error_message": job.error_message,
            }

        # --- записать путь/статус ---
        job.subtitles_path = result.ass_path
        job.progress = 100
        job.status = "subs_done"
        job.error_message = None
        session.commit()
        session.refresh(job)

        logger.info(
            "subtitles_job_service: OK job=%s lines=%s words=%s dur=%.2fs -> %s",
            job.id, result.line_count, result.word_count,
            result.total_duration_sec, result.ass_path,
        )
        return {
            "job_id": job.id,
            "status": job.status,
            "subtitles_path": result.ass_path,
            "line_count": result.line_count,
            "word_count": result.word_count,
            "total_duration_sec": result.total_duration_sec,
            "error_message": None,
        }

    except SubtitlesError as e:
        # доменная ошибка (предусловия/не найден): если job есть — пометим failed
        if job is not None:
            try:
                job.status = "failed"
                job.error_message = str(e)
                session.commit()
            except Exception:  # noqa: BLE001
                session.rollback()
        logger.warning("subtitles_job_service: доменная ошибка job=%s: %s", job_id, e)
        return {
            "job_id": job.id if job else None, "status": "failed",
            "subtitles_path": None, "line_count": 0, "word_count": 0,
            "total_duration_sec": 0.0, "error_message": str(e),
        }
    except Exception as e:
        session.rollback()
        logger.exception("subtitles_job_service: инфраструктурный сбой job=%s: %s", job_id, e)
        raise
    finally:
        if owns_session:
            session.close()
