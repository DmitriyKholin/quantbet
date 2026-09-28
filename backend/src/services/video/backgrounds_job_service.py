"""
services/video/backgrounds_job_service.py — интеграция фонов с VideoRenderJob (Фаза 5.3).

Связывает: fetch_backgrounds_for_scenes (5.1/5.2) с жизненным циклом job.
Читает job.scenes (после субтитров содержат bg_keywords/duration_sec), качает/
генерит фон на каждую сцену, пишет манифест в job.background_paths.

Статусы job (этап фонов идёт ПОСЛЕ subs_done):
  subs_done -> bg -> bg_done   (успех)
  subs_done -> bg -> failed    (ошибка; не крашим пайплайн)

Предусловие: job.status == 'subs_done' и job.scenes непуст.
Стиль берём из job.style (как записан ранее), fallback 'cinema'.

background_paths (JSON/dict в модели) заполняем структурой:
  {"scenes":[{index,kind,path,query,source_url,cached}, ...],
   "provider_stats":{...}, "scene_count":N}

Паттерн сессии — идентичен tts/subtitles job-сервисам:
  owns_session = db is None; try/commit/refresh/finally close.
  Идемпотентность: фоны лежат в общем кэше (переиспользуются), в job пишем
  свежий манифест каждый раз (перегенерация чистая, файлы не дублируются).
  Не крашим на доменной BackgroundError -> status='failed' + error_message.
  Крашим только на инфраструктурных сбоях БД (после rollback).
"""
from __future__ import annotations

import logging
from typing import Optional

from src.db.database import SessionLocal
from src.db.models import VideoRenderJob
from src.services.video.styles import get_style
from src.services.video.backgrounds import (
    fetch_backgrounds_for_scenes,
    BackgroundError,
)

logger = logging.getLogger(__name__)

# Сколько прошлых роликов учитывать при дедупе фонов.
_HISTORY_JOBS = 20

_DEFAULT_STYLE = "cinema"


def run_backgrounds_for_job(
    job_id: int,
    *,
    db=None,
    allow_video: bool = True,
) -> dict:
    """
    Главный вход 5.3: добыть фоны для всех сцен job и записать манифест.

    job_id      — id VideoRenderJob со status='subs_done'.
    db          — опц. сессия; если None, сервис владеет своей (owns_session).
    allow_video — если False, пропускаем Pexels video (фото/ген) — тесты/лёгкие форматы.

    Возвращает краткий dict:
      {'job_id','status','scene_count','provider_stats','error_message'}

    Не крашит на ошибке добычи: пишет status='failed' + error_message.
    Крашит только на инфраструктурных сбоях БД (после rollback).
    """
    owns_session = db is None
    session = db or SessionLocal()
    job: Optional[VideoRenderJob] = None
    try:
        job = session.get(VideoRenderJob, job_id)
        if job is None:
            raise BackgroundError(f"VideoRenderJob id={job_id} не найден")

        # предусловие: субтитры должны быть готовы
        if job.status != "subs_done":
            raise BackgroundError(
                f"job id={job_id} в статусе '{job.status}', ожидался 'subs_done' "
                f"(фоны добываются после субтитров)"
            )
        if not job.scenes:
            raise BackgroundError(f"job id={job_id} без scenes (нечего оформлять)")

        style_key = job.style or _DEFAULT_STYLE
        style = get_style(style_key)  # KeyError -> уйдёт в infra-ветку? нет: это доменное
        # get_style бросает KeyError на плохом стиле — обернём в доменную ошибку:
        # (реально style_key валиден, т.к. писался из variety; guard на всякий)

        # --- перевод в 'bg' ---
        job.status = "bg"
        job.progress = 0
        job.error_message = None
        session.commit()
        session.refresh(job)

        scenes_snapshot = list(job.scenes)  # копия для передачи (не мутируем job.scenes)

        # Фоны, уже использованные в ПРОШЛЫХ роликах. Ключ кэша фона —
        # запрос+variant, поэтому одинаковый запрос в новом ролике давал
        # кэш-хит и тот же файл: по базе один футаж встретился 24 раза на
        # 49 уникальных файлов. Передаём историю в exclude — каскад уходит
        # на следующий variant и в новые запросы.
        # Берём последние _HISTORY_JOBS роликов: этого хватает, чтобы зритель
        # ленты не увидел повтор, и при этом не запрещаем вообще всё
        # (иначе каскад исчерпает сток и свалится в градиент).
        recent_bg: set = set()
        try:
            from src.db.models import VideoRenderJob as _VRJ
            rows = (
                session.query(_VRJ.background_paths)
                .filter(_VRJ.id != job.id,
                        _VRJ.background_paths.isnot(None))
                .order_by(_VRJ.id.desc())
                .limit(_HISTORY_JOBS)
                .all()
            )
            for (bp,) in rows:
                for s in (bp or {}).get("scenes", []):
                    p = s.get("path")
                    # Фото персон (assets/people) НЕ исключаем: их мало,
                    # они привязаны к герою ролика, и повтор лица Пеле в
                    # ролике про Пеле — это правильно, а не однообразие.
                    if p and not p.startswith("assets/"):
                        recent_bg.add(p)
        except Exception as e:  # noqa: BLE001 — история не критична
            logger.warning("backgrounds_job_service: история фонов недоступна: %s", e)
        logger.info("backgrounds: исключаем %d фонов из прошлых роликов", len(recent_bg))

        def _progress(done: int, total: int) -> None:
            try:
                job.progress = int(done * 100 / max(total, 1))
            except Exception:  # noqa: BLE001 — прогресс не критичен
                pass

        try:
            result = fetch_backgrounds_for_scenes(
                scenes=scenes_snapshot,
                style=style,
                allow_video=allow_video,
                progress_cb=_progress,
                exclude_paths=recent_bg,
            )
        except BackgroundError as e:
            job.status = "failed"
            job.error_message = f"Backgrounds failed: {e}"
            session.commit()
            session.refresh(job)
            logger.warning("backgrounds_job_service: добыча упала job=%s: %s", job.id, e)
            return {
                "job_id": job.id, "status": job.status, "scene_count": 0,
                "provider_stats": {}, "error_message": job.error_message,
            }

        # --- записать манифест/статус ---
        job.background_paths = result.as_dict()
        job.progress = 100
        job.status = "bg_done"
        job.error_message = None
        session.commit()
        session.refresh(job)

        logger.info(
            "backgrounds_job_service: OK job=%s scenes=%s stats=%s",
            job.id, result.scene_count, result.provider_stats,
        )
        return {
            "job_id": job.id,
            "status": job.status,
            "scene_count": result.scene_count,
            "provider_stats": result.provider_stats,
            "error_message": None,
        }

    except (BackgroundError, KeyError) as e:
        # доменная ошибка (предусловия/плохой стиль): если job есть — пометим failed
        if job is not None:
            try:
                job.status = "failed"
                job.error_message = str(e)
                session.commit()
            except Exception:  # noqa: BLE001
                session.rollback()
        logger.warning("backgrounds_job_service: доменная ошибка job=%s: %s", job_id, e)
        return {
            "job_id": job.id if job else None, "status": "failed",
            "scene_count": 0, "provider_stats": {}, "error_message": str(e),
        }
    except Exception as e:
        session.rollback()
        logger.exception("backgrounds_job_service: инфраструктурный сбой job=%s: %s", job_id, e)
        raise
    finally:
        if owns_session:
            session.close()
