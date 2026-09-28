"""
Клипы: политика хранения (Step 10).

  raw/      → удалять старше 24ч (файл не нужен после detect)
  rendered/ → удалять, когда ВСЕ публикации done и прошло > 7 дней
              (иначе можно потерять файл до подтверждения обеих платформ)
  state/    → навсегда (чекпоинты)

Файл удаляем ТОЛЬКО после подтверждения ОБЕИХ платформ + grace-период.
Никогда не трогаем output_path, пока хоть одна публикация не done.
"""
from __future__ import annotations

import logging
import os
import time
from datetime import timedelta
from pathlib import Path

from src.config import settings
from src.utils.time_utils import utc_now

logger = logging.getLogger(__name__)

_CLIPS_ROOT = os.path.join(settings.VIDEO_OUTPUT_DIR, "clips")
RAW_DIR = os.path.join(_CLIPS_ROOT, "raw")
RENDERED_DIR = os.path.join(_CLIPS_ROOT, "rendered")
STATE_DIR = os.path.join(_CLIPS_ROOT, "state")

_RAW_TTL_SEC = 24 * 3600
_RENDER_TTL_DAYS = 7


def clips_root() -> str:
    return _CLIPS_ROOT


def ensure_dirs() -> None:
    for d in (RAW_DIR, RENDERED_DIR, STATE_DIR):
        Path(d).mkdir(parents=True, exist_ok=True)


def run_clips_cleanup(dry_run: bool = True) -> dict:
    """Возвращает счётчики удалений. Никогда не бросает исключений наружу."""
    from src.db.database import SessionLocal
    from src.db.models import ClipsJob, VideoPublishJob

    res = {
        "raw_removed": 0, "raw_freed_mb": 0.0,
        "rendered_removed": 0, "rendered_freed_mb": 0.0,
        "kept": 0,
    }

    # --- 1. raw: старше суток ---
    raw = Path(RAW_DIR)
    if raw.exists():
        cutoff = time.time() - _RAW_TTL_SEC
        for f in raw.glob("*.mp4"):
            try:
                if f.stat().st_mtime < cutoff:
                    mb = f.stat().st_size / 1048576
                    if not dry_run:
                        f.unlink(missing_ok=True)
                    res["raw_removed"] += 1
                    res["raw_freed_mb"] += mb
            except FileNotFoundError:
                continue

    # --- 2. rendered: done + все публикации done + grace 7 дней ---
    with SessionLocal() as db:
        jobs = db.query(ClipsJob).filter(ClipsJob.status == "done").all()
        for j in jobs:
            if not j.render_job_id or not j.output_path:
                res["kept"] += 1
                continue
            pubs = db.query(VideoPublishJob).filter(
                VideoPublishJob.video_render_job_id == j.render_job_id
            ).all()
            if not pubs:
                res["kept"] += 1
                continue
            # Удаляем только когда обе платформы подтвердили заливку.
            if not all(p.status == "done" for p in pubs):
                res["kept"] += 1
                continue
            oldest = min((p.published_at or utc_now()) for p in pubs)
            if (utc_now() - oldest) < timedelta(days=_RENDER_TTL_DAYS):
                res["kept"] += 1
                continue

            p = Path(j.output_path)
            if p.exists():
                mb = p.stat().st_size / 1048576
                if not dry_run:
                    p.unlink(missing_ok=True)
                    j.files_cleaned_at = utc_now()
                res["rendered_removed"] += 1
                res["rendered_freed_mb"] += mb

    logger.info(
        "clips_cleanup: raw=%d(%.1fMB) rendered=%d(%.1fMB) kept=%d dry=%s",
        res["raw_removed"], res["raw_freed_mb"],
        res["rendered_removed"], res["rendered_freed_mb"],
        res["kept"], dry_run,
    )
    return res
