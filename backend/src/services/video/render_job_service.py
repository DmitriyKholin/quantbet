"""
services/video/render_job_service.py — интеграция рендера с VideoRenderJob (Фаза 6.4).

Связывает compose.render_video (6.1-6.3) с жизненным циклом job. Читает готовые
артефакты (scenes с аудио/таймингом, background_paths, subtitles_path, style),
собирает финальный .mp4, пишет output_path.

Статусы (этап рендера идёт ПОСЛЕ bg_done):
  bg_done -> composing -> done     (успех)
  bg_done -> composing -> failed   (ошибка сборки; не крашим пайплайн)

Предусловие: job.status == 'bg_done', есть scenes/background_paths.
Стиль из job.style, fallback 'cinema'.

Путь финала: uploads/videos/jobs/{job_id}/output.mp4
Temp клипы:  uploads/videos/jobs/{job_id}/render/  (чистятся после успеха)

Паттерн сессии — идентичен backgrounds/subtitles job-сервисам:
  owns_session = db is None; try/commit/refresh/finally close.
  Идемпотентность: render-папка пересоздаётся, output перезаписывается.
  Не крашим на доменной ComposeError -> status='failed' + error_message.
  Крашим только на инфраструктурных сбоях БД (после rollback).
"""
from __future__ import annotations

import logging
import os
import shutil
from typing import Optional

from src.db.database import SessionLocal
from src.db.models import VideoRenderJob, GeneratedScript
from src.services.video import music as music_mod
from src.services.video.styles import get_style
from src.services.video.compose import render_video, ComposeError

logger = logging.getLogger(__name__)

VIDEO_OUTPUT_DIR = os.environ.get("VIDEO_OUTPUT_DIR", "uploads/videos")
_DEFAULT_STYLE = "cinema"


def _job_dir(job_id: int) -> str:
    return os.path.join(VIDEO_OUTPUT_DIR, "jobs", str(job_id))


def _job_render_dir(job_id: int) -> str:
    return os.path.join(_job_dir(job_id), "render")


def _job_output_path(job_id: int) -> str:
    return os.path.join(_job_dir(job_id), "output.mp4")


def run_render_for_job(
    job_id: int,
    *,
    db=None,
    keep_temp: bool = False,
) -> dict:
    """
    Главный вход 6.4: собрать финальный .mp4 для job и записать output_path.

    job_id    — id VideoRenderJob со status='bg_done'.
    db        — опц. сессия; None -> сервис владеет своей (owns_session).
    keep_temp — если True, не чистим render/ (для отладки).

    Возвращает краткий dict:
      {'job_id','status','output_path','duration_sec','width','height',
       'pix_fmt','has_audio','error_message'}

    Не крашит на ошибке сборки: status='failed' + error_message.
    Крашит только на инфраструктурных сбоях БД (после rollback).
    """
    owns_session = db is None
    session = db or SessionLocal()
    job: Optional[VideoRenderJob] = None
    try:
        job = session.get(VideoRenderJob, job_id)
        if job is None:
            raise ComposeError(f"VideoRenderJob id={job_id} не найден")

        if job.status != "bg_done":
            raise ComposeError(
                f"job id={job_id} в статусе '{job.status}', ожидался 'bg_done' "
                f"(рендер идёт после фонов)"
            )
        if not job.scenes:
            raise ComposeError(f"job id={job_id} без scenes (нечего рендерить)")
        if not job.background_paths:
            raise ComposeError(f"job id={job_id} без background_paths")

        style_key = job.style or _DEFAULT_STYLE
        try:
            style = get_style(style_key)
        except KeyError as e:
            raise ComposeError(f"неизвестный стиль '{style_key}': {e}") from e

        # --- перевод в 'composing' ---
        job.status = "composing"
        job.progress = 0
        job.error_message = None
        session.commit()
        session.refresh(job)

        work_dir = _job_render_dir(job.id)
        out_path = _job_output_path(job.id)
        # идемпотентность: чистая render-папка
        shutil.rmtree(work_dir, ignore_errors=True)
        os.makedirs(os.path.abspath(work_dir), exist_ok=True)

        def _progress(done: int, total: int) -> None:
            try:
                job.progress = int(done * 100 / max(total, 1))
                session.commit()
            except Exception:  # noqa: BLE001 — прогресс не критичен
                session.rollback()

        # --- музыка: mood из variety связанного скрипта -> трек (graceful) ---
        music_path = None
        if job.music_on and job.generated_script_id:
            gs = session.get(GeneratedScript, job.generated_script_id)
            mood = (gs.variety or {}).get("music_mood") if gs else None
            if mood:
                track = music_mod.pick_track(mood)
                if track:
                    music_path = track.path
                    # В БД — ОТНОСИТЕЛЬНЫЙ путь (как output_path/thumbnail_path).
                    # Абсолютный /app/... не собирается в публичный media-URL,
                    # а он нужен Instagram (video_url) в Фазе 8.
                    job.music_path = os.path.join("uploads", "music", track.file)
                    job.music_attribution = track.attribution
                    session.commit()
                    logger.info("render: mood=%s -> %s", mood, track.file)

        try:
            result = render_video(
                scenes=list(job.scenes),
                backgrounds=dict(job.background_paths),
                subtitles_ass=job.subtitles_path,
                style=style,
                work_dir=work_dir,
                out_path=out_path,
                progress_cb=_progress,
                music_path=music_path,
            )
        except ComposeError as e:
            job.status = "failed"
            job.error_message = f"Compose failed: {e}"
            session.commit()
            session.refresh(job)
            logger.warning("render_job_service: сборка упала job=%s: %s", job.id, e)
            return {
                "job_id": job.id, "status": job.status, "output_path": None,
                "duration_sec": 0.0, "width": 0, "height": 0, "pix_fmt": "",
                "has_audio": False, "error_message": job.error_message,
            }

        # --- успех: пишем output_path/статус ---
        job.output_path = result.output_path
        job.progress = 100
        job.status = "done"
        job.error_message = None
        session.commit()
        session.refresh(job)

        # чистим temp-клипы (финал уже в output.mp4)
        if not keep_temp:
            shutil.rmtree(work_dir, ignore_errors=True)

        logger.info(
            "render_job_service: OK job=%s -> %s (%dx%d %s %.2fs audio=%s)",
            job.id, result.output_path, result.width, result.height,
            result.pix_fmt, result.duration_sec, result.has_audio,
        )
        return {
            "job_id": job.id,
            "status": job.status,
            "output_path": result.output_path,
            "duration_sec": result.duration_sec,
            "width": result.width,
            "height": result.height,
            "pix_fmt": result.pix_fmt,
            "has_audio": result.has_audio,
            "error_message": None,
        }

    except ComposeError as e:
        if job is not None:
            try:
                job.status = "failed"
                job.error_message = str(e)
                session.commit()
            except Exception:  # noqa: BLE001
                session.rollback()
        logger.warning("render_job_service: доменная ошибка job=%s: %s", job_id, e)
        return {
            "job_id": job.id if job else None, "status": "failed",
            "output_path": None, "duration_sec": 0.0, "width": 0, "height": 0,
            "pix_fmt": "", "has_audio": False, "error_message": str(e),
        }
    except Exception as e:
        session.rollback()
        logger.exception("render_job_service: инфраструктурный сбой job=%s: %s", job_id, e)
        raise
    finally:
        if owns_session:
            session.close()
