"""
services/video/orchestrator.py — управление пайплайном VideoRenderJob (Фаза 7.3).

Прогоняет один job через все этапы, вызывая УЖЕ существующие job-сервисы.
Сам ничего не считает: только маршрутизация по статусам + логи.

Фактические контракты сервисов (проверены по коду, не по догадке):
  run_tts_for_script(script_id, *, db=None, job_id=None)  <- вход СКРИПТ + опц. job
  run_subtitles_for_job(job_id, *, db=None)
  run_backgrounds_for_job(job_id, *, db=None)
  run_render_for_job(job_id, *, db=None, keep_temp=False)
  run_thumbnail_for_job(job_id, *, db=None, force=False)

Граф статусов:
  pending  — api поставил в очередь (дефолт модели, в пайплайне не занят)
  queued   — ВНУТРЕННИЙ статус tts_job_service (job только что создан им же);
             оркестратор его тоже принимает как точку входа в TTS
  tts -> tts_done -> subs -> subs_done -> bg -> bg_done -> composing -> done
  failed   — на любом этапе (сервис сам пишет error_message)

Идемпотентность: вызов на job с любым промежуточным статусом продолжает
    с текущего места. Уже пройденные этапы не переделываются.

Не крашит на доменных ошибках (сервисы сами пишут failed).
Крашит только на инфраструктурных сбоях БД — после rollback, наверх.
"""
from __future__ import annotations

import logging
from typing import Optional

from src.db.database import SessionLocal
from src.db.models import VideoRenderJob
from src.services.video.tts_job_service import run_tts_for_script
from src.services.video.subtitles_job_service import run_subtitles_for_job
from src.services.video.backgrounds_job_service import run_backgrounds_for_job
from src.services.video.render_job_service import run_render_for_job
from src.services.video.thumbnail_job_service import run_thumbnail_for_job

logger = logging.getLogger(__name__)

# Статусы, с которых начинается озвучка (TTS вызывается по script_id, не по job_id)
_TTS_ENTRY_STATUSES = ("pending", "queued")

# Этапы ПОСЛЕ tts: (ожидаемый статус, имя шага, функция по job_id)
_PIPELINE_AFTER_TTS = (
    ("tts_done", "subs", run_subtitles_for_job),
    ("subs_done", "bg", run_backgrounds_for_job),
    ("bg_done", "render", run_render_for_job),
)

# Защита от бесконечного цикла, если сервис не сдвинул статус
_MAX_ITERATIONS = 12


def orchestrate_job(job_id: int, *, db=None) -> dict:
    """
    Прогнать VideoRenderJob через пайплайн (или продолжить с текущего статуса).

    Возвращает:
      {'job_id','final_status','steps_executed','error'}
    """
    owns_session = db is None
    session = db or SessionLocal()
    result: dict = {
        "job_id": job_id,
        "final_status": "unknown",
        "steps_executed": [],
        "error": None,
    }
    try:
        job: Optional[VideoRenderJob] = session.get(VideoRenderJob, job_id)
        if job is None:
            result["error"] = f"VideoRenderJob id={job_id} не найден"
            logger.warning("orchestrator: %s", result["error"])
            return result

        logger.info(
            "orchestrator: START job=%s status=%s format=%s script_id=%s",
            job.id, job.status, job.format, job.generated_script_id,
        )

        for _ in range(_MAX_ITERATIONS):
            status_before = job.status

            # --- терминальные состояния ---
            if job.status == "failed":
                result["final_status"] = "failed"
                result["error"] = job.error_message or "job в статусе failed"
                logger.warning("orchestrator: job=%s FAILED: %s", job.id, result["error"])
                return result

            if job.status == "done":
                break  # превью добьём ниже

            # --- этап TTS (особая сигнатура: по script_id) ---
            if job.status in _TTS_ENTRY_STATUSES:
                if not job.generated_script_id:
                    # Не доменная ошибка сервиса, а неполный job -> помечаем сами.
                    job.status = "failed"
                    job.error_message = (
                        "нет generated_script_id: озвучивать нечего "
                        "(job должен создаваться со ссылкой на GeneratedScript)"
                    )
                    session.commit()
                    session.refresh(job)
                    result["final_status"] = "failed"
                    result["error"] = job.error_message
                    logger.warning("orchestrator: job=%s FAILED: %s", job.id, result["error"])
                    return result

                logger.info("orchestrator: job=%s -> tts (script=%s)", job.id, job.generated_script_id)
                run_tts_for_script(job.generated_script_id, db=session, job_id=job.id)
                result["steps_executed"].append("tts")
                session.refresh(job)

            # --- остальные этапы (по job_id) ---
            else:
                step_fn = None
                step_name = ""
                for expected, name, fn in _PIPELINE_AFTER_TTS:
                    if job.status == expected:
                        step_fn, step_name = fn, name
                        break

                if step_fn is None:
                    # Промежуточный статус (tts/subs/bg/composing) без обработчика:
                    # значит предыдущий вызов оборвался посреди этапа.
                    result["final_status"] = job.status
                    result["error"] = (
                        f"нет обработчика для статуса '{job.status}' "
                        f"(этап прерван ранее, нужен ручной разбор)"
                    )
                    logger.warning("orchestrator: job=%s %s", job.id, result["error"])
                    return result

                logger.info("orchestrator: job=%s -> %s", job.id, step_name)
                step_fn(job.id, db=session)
                result["steps_executed"].append(step_name)
                session.refresh(job)

            # --- страховка от зацикливания ---
            if job.status == status_before:
                result["final_status"] = job.status
                result["error"] = (
                    f"статус не изменился после этапа ('{status_before}') — "
                    f"останов, чтобы не крутиться впустую"
                )
                logger.error("orchestrator: job=%s %s", job.id, result["error"])
                return result
        else:
            result["final_status"] = job.status
            result["error"] = f"превышен лимит итераций ({_MAX_ITERATIONS})"
            logger.error("orchestrator: job=%s %s", job.id, result["error"])
            return result

        # --- превью: сбой НЕ роняет job (видео валидно и публикуемо) ---
        if job.status == "done" and not job.thumbnail_path:
            logger.info("orchestrator: job=%s -> thumbnail", job.id)
            thumb = run_thumbnail_for_job(job.id, db=session)
            if thumb["ok"]:
                result["steps_executed"].append("thumbnail")
            else:
                logger.warning(
                    "orchestrator: превью не вышло job=%s: %s (не критично)",
                    job.id, thumb["error"],
                )

        session.refresh(job)
        result["final_status"] = job.status
        logger.info(
            "orchestrator: DONE job=%s final=%s steps=%s",
            job.id, job.status, result["steps_executed"],
        )
        return result

    except Exception as e:
        session.rollback()
        logger.exception("orchestrator: инфраструктурный сбой job=%s: %s", job_id, e)
        raise
    finally:
        if owns_session:
            session.close()
