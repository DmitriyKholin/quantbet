"""
QuantBet Clips — очистка временных файлов и старых роликов.

ПОЛИТИКА:
  1. Raw хайлайт удаляется сразу после compose (больше не нужен)
  2. State директория удаляется после успешного bridge
  3. Final ролик хранится 30 дней после публикации
  4. При ошибке — всё сохраняется для отладки (7 дней, потом удаление)

ТРИГГЕРЫ:
  - После успешного compose → удаляем raw
  - После успешного bridge → удаляем state
  - Scheduler (daily 03:00) → удаляем старые finals + failed jobs
"""
from __future__ import annotations

import logging
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from src.db.models import ClipsJob, VideoPublishJob
from src.utils.time_utils import utc_now

logger = logging.getLogger(__name__)

_CLIPS_BASE = Path("uploads/videos/clips")
_RAW_DIR = _CLIPS_BASE / "raw"
_STATE_DIR = _CLIPS_BASE / "state"
_RENDERED_DIR = _CLIPS_BASE / "rendered"

# Сроки хранения
_KEEP_FINAL_DAYS = 30        # финальный ролик после публикации
_KEEP_FAILED_DAYS = 7        # failed job со всеми артефактами
_KEEP_UNPUBLISHED_DAYS = 14  # done но не опубликованный

# ---------------------------------------------------------------------------
# Очистка после успешных шагов
# ---------------------------------------------------------------------------

def cleanup_after_compose(job: ClipsJob) -> None:
    """
    Вызывается из pipeline после успешного compose.
    Удаляет raw хайлайт (больше не нужен).
    """
    if not job.raw_path:
        return
    
    raw_path = Path(job.raw_path)
    if raw_path.exists():
        try:
            size_mb = raw_path.stat().st_size / (1024 * 1024)
            raw_path.unlink()
            logger.info("Cleanup: удалён raw хайлайт %.1f MB для job %s", size_mb, job.id)
        except Exception as exc:
            logger.warning("Failed to delete raw %s: %s", raw_path, exc)

def cleanup_after_bridge(job: ClipsJob) -> None:
    """
    Вызывается из pipeline после успешного bridge.
    Удаляет state директорию (клипы, кадры, TTS).
    """
    state_dir = _STATE_DIR / str(job.id)
    if state_dir.exists():
        try:
            # Считаем размер перед удалением
            total_size = sum(
                f.stat().st_size for f in state_dir.rglob('*') if f.is_file()
            )
            shutil.rmtree(state_dir)
            logger.info(
                "Cleanup: удалена state директория %.1f MB для job %s",
                total_size / (1024 * 1024), job.id
            )
        except Exception as exc:
            logger.warning("Failed to delete state dir %s: %s", state_dir, exc)

# ---------------------------------------------------------------------------
# Scheduled cleanup (вызывается из scheduler daily)
# ---------------------------------------------------------------------------

def cleanup_old_clips(db: Session, dry_run: bool = False) -> dict:
    """
    Удаляет старые финальные ролики и артефакты failed jobs.
    
    Args:
        db: сессия БД
        dry_run: если True — только логирует что будет удалено
    
    Returns:
        dict со статистикой
    """
    now = utc_now()
    stats = {
        "deleted_finals": 0,
        "deleted_failed": 0,
        "freed_mb": 0.0,
    }
    
    # 1. Удаляем финальные ролики старше 30 дней после публикации
    published_jobs = (
        db.query(ClipsJob)
        .filter(
            ClipsJob.status == "done",
            ClipsJob.render_job_id.isnot(None),
            ClipsJob.output_path.isnot(None),
        )
        .all()
    )
    
    for job in published_jobs:
        # Проверяем что ролик опубликован
        pub = (
            db.query(VideoPublishJob)
            .filter(VideoPublishJob.render_job_id == job.render_job_id)
            .first()
        )
        
        if pub and pub.status == "published" and pub.published_at:
            age = now - pub.published_at
            if age > timedelta(days=_KEEP_FINAL_DAYS):
                freed = _delete_final_artifacts(job, dry_run)
                stats["deleted_finals"] += 1
                stats["freed_mb"] += freed
    
    # 2. Удаляем артефакты failed jobs старше 7 дней
    failed_jobs = (
        db.query(ClipsJob)
        .filter(
            ClipsJob.status == "failed",
            ClipsJob.created_at < now - timedelta(days=_KEEP_FAILED_DAYS),
        )
        .all()
    )
    
    for job in failed_jobs:
        freed = _delete_all_artifacts(job, dry_run)
        stats["deleted_failed"] += 1
        stats["freed_mb"] += freed
    
    # 3. Удаляем неопубликованные done jobs старше 14 дней
    stale_jobs = (
        db.query(ClipsJob)
        .filter(
            ClipsJob.status == "done",
            ClipsJob.render_job_id.isnot(None),
            ClipsJob.created_at < now - timedelta(days=_KEEP_UNPUBLISHED_DAYS),
        )
        .all()
    )
    
    for job in stale_jobs:
        # Проверяем что НЕ опубликован
        pub = (
            db.query(VideoPublishJob)
            .filter(VideoPublishJob.render_job_id == job.render_job_id)
            .first()
        )
        if not pub or pub.status != "published":
            freed = _delete_final_artifacts(job, dry_run)
            stats["deleted_finals"] += 1
            stats["freed_mb"] += freed
    
    logger.info(
        "Cleanup completed: deleted %d finals, %d failed (%.1f MB freed) [dry_run=%s]",
        stats["deleted_finals"], stats["deleted_failed"], stats["freed_mb"], dry_run
    )
    
    return stats

def _delete_final_artifacts(job: ClipsJob, dry_run: bool) -> float:
    """Удаляет финальный ролик и thumbnail. Возвращает освобождённые MB."""
    freed_bytes = 0
    
    if job.output_path:
        p = Path(job.output_path)
        if p.exists():
            freed_bytes += p.stat().st_size
            if not dry_run:
                p.unlink()
                logger.debug("Deleted final: %s", p)
    
    if job.thumbnail_path:
        p = Path(job.thumbnail_path)
        if p.exists():
            freed_bytes += p.stat().st_size
            if not dry_run:
                p.unlink()
                logger.debug("Deleted thumbnail: %s", p)
    
    return freed_bytes / (1024 * 1024)

def _delete_all_artifacts(job: ClipsJob, dry_run: bool) -> float:
    """Удаляет все артефакты job (raw, state, final). Возвращает MB."""
    freed_bytes = 0
    
    # Raw
    if job.raw_path:
        p = Path(job.raw_path)
        if p.exists():
            freed_bytes += p.stat().st_size
            if not dry_run:
                p.unlink()
    
    # State
    state_dir = _STATE_DIR / str(job.id)
    if state_dir.exists():
        freed_bytes += sum(f.stat().st_size for f in state_dir.rglob('*') if f.is_file())
        if not dry_run:
            shutil.rmtree(state_dir)
    
    # Final
    freed_bytes += _delete_final_artifacts(job, dry_run) * (1024 * 1024)
    
    return freed_bytes / (1024 * 1024)
