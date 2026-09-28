"""
services/video/tts_job_service.py — интеграция TTS с VideoRenderJob (Фаза 3.2b).

Связывает: GeneratedScript (готовый скрипт со сценами) + synthesize_script (3.2a)
-> VideoRenderJob (статусы/progress/манифест сцен с аудио).

Статусы job (жизненный цикл TTS-этапа):
  queued -> tts -> tts_done   (успех)
  queued -> tts -> failed     (ошибка синтеза; не крашим пайплайн)

Источник голоса (воспроизводимость): script.variety['voice_profile'] + ['voice_id'],
т.е. то самое решение, что зафиксировано при генерации скрипта. Фолбэк —
formats[format]['voice_profile'], если variety пуст.

Пути аудио: uploads/videos/jobs/{job_id}/tts/scene_N.mp3
  (job_id известен только после commit -> порядок: создать job -> синтез -> манифест)

Паттерн сессии — как в проекте (script_gen/bet_decision_service):
  owns_session = db is None; try/commit/refresh/finally close.
"""
from __future__ import annotations

import os
import shutil
import logging
from typing import Optional

from src.db.database import SessionLocal
from src.db.models import VideoRenderJob, GeneratedScript
from src.services.video.formats import get_format
from src.services.video.tts import synthesize_script, TTSError

logger = logging.getLogger(__name__)

# Корень для аудио/видео артефактов (совпадает с VIDEO_OUTPUT_DIR проекта).
VIDEO_OUTPUT_DIR = os.environ.get("VIDEO_OUTPUT_DIR", "uploads/videos")


def _resolve_voice(script: GeneratedScript) -> tuple[str, Optional[str]]:
    """Голос из variety (приоритет) или из formats (фолбэк). Без хардкода."""
    variety = script.variety or {}
    voice_profile = variety.get("voice_profile")
    voice_id = variety.get("voice_id")
    if not voice_profile:
        # фолбэк: профиль из формата (formats[key].voice_profile)
        fmt = get_format(script.format)
        voice_profile = fmt.get("voice_profile")
    if not voice_profile:
        raise TTSError(
            f"не удалось определить voice_profile для script id={script.id} "
            f"(нет ни в variety, ни в formats[{script.format}])"
        )
    return voice_profile, voice_id


def _job_tts_dir(job_id: int) -> str:
    """uploads/videos/jobs/{job_id}/tts/ — все аудио сцен джоба в одном месте."""
    return os.path.join(VIDEO_OUTPUT_DIR, "jobs", str(job_id), "tts")


def run_tts_for_script(
    script_id: int,
    *,
    db=None,
    job_id: Optional[int] = None,
) -> dict:
    """
    Главный вход 3.2b: озвучить скрипт и записать результат в VideoRenderJob.

    script_id — id готового GeneratedScript (status='ready', есть scenes).
    db        — опц. сессия; если None, сервис владеет своей (owns_session).
    job_id    — опц. существующий job для переозвучки; если None -> создаём новый.

    Возвращает краткий dict:
      {'job_id','status','scene_count','total_duration_sec','voice','error_message'}

    Не крашит на ошибке синтеза: пишет status='failed' + error_message.
    Крашит только на инфраструктурных сбоях БД (после rollback).
    """
    owns_session = db is None
    session = db or SessionLocal()
    job: Optional[VideoRenderJob] = None
    try:
        script = session.get(GeneratedScript, script_id)
        if script is None:
            raise TTSError(f"GeneratedScript id={script_id} не найден")
        if not script.scenes:
            raise TTSError(f"GeneratedScript id={script_id} без сцен (scenes пуст)")

        voice_profile, voice_id = _resolve_voice(script)
        variety = script.variety or {}
        style = variety.get("style")

        # --- 1. Создать/взять job и перевести в 'queued' -> 'tts' ---
        if job_id is not None:
            job = session.get(VideoRenderJob, job_id)
            if job is None:
                raise TTSError(f"VideoRenderJob id={job_id} не найден для переозвучки")
        else:
            job = VideoRenderJob(
                status="queued",
                progress=0,
                format=script.format,
                style=style,
                generated_script_id=script.id,
                topic=script.topic_ref,
                music_on=True,
            )
            session.add(job)
            session.commit()
            session.refresh(job)  # получаем job.id для путей

        job.status = "tts"
        job.progress = 0
        job.generated_script_id = script.id
        # Стиль выбирается ПРИ СОЗДАНИИ джоба (админка или автопилот) и
        # является источником правды. variety скрипта — лишь предложение
        # движка вариативности; раньше оно молча перезатирало выбор
        # пользователя, из-за чего все ролики выходили в дефолтном 'cinema'.
        if not job.style:
            job.style = style
        job.last_style = style
        job.error_message = None
        session.commit()
        session.refresh(job)

        # --- 2. Синтез по сценам ---
        out_dir = _job_tts_dir(job.id)
        # чистим прошлые артефакты этого джоба (идемпотентная переозвучка)
        shutil.rmtree(out_dir, ignore_errors=True)

        total = len(script.scenes)

        def _progress(done: int, total_scenes: int) -> None:
            # прогресс TTS-этапа: 0..100 по сценам (без промежуточных commit — дёшево)
            try:
                job.progress = int(done * 100 / max(total_scenes, 1))
            except Exception:  # noqa: BLE001 — прогресс не критичен
                pass

        try:
            result = synthesize_script(
                scenes=script.scenes,
                voice_profile=voice_profile,
                out_dir=out_dir,
                voice_id=voice_id,
                filename_prefix="scene",
                progress_cb=_progress,
            )
        except TTSError as e:
            job.status = "failed"
            job.error_message = f"TTS failed: {e}"
            session.commit()
            session.refresh(job)
            logger.warning("tts_job_service: TTS упал для script=%s job=%s: %s",
                           script_id, job.id, e)
            return {
                "job_id": job.id, "status": job.status, "scene_count": 0,
                "total_duration_sec": 0.0, "voice": None,
                "error_message": job.error_message,
            }

        # --- Контроль длины: формат объявляет duration_range_sec, но до сих пор
        # никто его не проверял — поэтому 65-секундный top3 при лимите 45
        # уехал в публикацию молча. Не блокируем (ролик уже озвучен), но
        # оставляем явный след в логе и в error_message.
        fmt_cfg = get_format(script.format)
        lo, hi = fmt_cfg.get("duration_range_sec", (0, 10**6))
        # +CTA-карточка добавит ~2.6с к финалу
        est_total = result.total_duration_sec + 2.6
        length_warn = None
        if est_total > hi:
            length_warn = (
                f"длина {est_total:.1f}с превышает лимит формата "
                f"{script.format} ({lo}-{hi}с): досматриваемость упадёт"
            )
            logger.warning("tts_job_service: job=%s %s", job.id, length_warn)
        elif est_total < lo:
            length_warn = f"длина {est_total:.1f}с ниже нижней границы {lo}с"
            logger.warning("tts_job_service: job=%s %s", job.id, length_warn)

        # --- 3. Записать манифест/голос/статус ---
        job.scenes = result.scenes              # обогащённые сцены (audio_path/duration/offset)
        job.voice = result.voice                # реальный ru-RU-*Neural
        job.progress = 100
        job.status = "tts_done"
        # Предупреждение о длине — не ошибка: статус остаётся tts_done,
        # пайплайн идёт дальше, но проблема видна в админке.
        job.error_message = f"⚠ {length_warn}" if length_warn else None
        session.commit()
        session.refresh(job)

        logger.info(
            "tts_job_service: OK script=%s job=%s scenes=%s dur=%.2fs voice=%s",
            script_id, job.id, result.scene_count, result.total_duration_sec, result.voice,
        )
        return {
            "job_id": job.id,
            "status": job.status,
            "scene_count": result.scene_count,
            "total_duration_sec": result.total_duration_sec,
            "voice": result.voice,
            "error_message": None,
        }

    except TTSError as e:
        # доменная ошибка ДО создания/на этапе job: если job есть — пометим failed
        if job is not None:
            try:
                job.status = "failed"
                job.error_message = str(e)
                session.commit()
            except Exception:  # noqa: BLE001
                session.rollback()
        logger.warning("tts_job_service: доменная ошибка script=%s: %s", script_id, e)
        return {
            "job_id": job.id if job else None, "status": "failed",
            "scene_count": 0, "total_duration_sec": 0.0, "voice": None,
            "error_message": str(e),
        }
    except Exception as e:
        session.rollback()
        logger.exception("tts_job_service: инфраструктурный сбой script=%s: %s", script_id, e)
        raise
    finally:
        if owns_session:
            session.close()
