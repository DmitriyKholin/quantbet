"""
CLI для клипов-хайлайтов (Step 9). Аналог ручного запуска рендера в админке.

  python -m src.scripts.render_clip --match-id 3794 --dry-run
  python -m src.scripts.render_clip --match-id 3794
  python -m src.scripts.render_clip --match-id 3794 --mode historical
  python -m src.scripts.render_clip --match-id 3794 --from-step compose
  python -m src.scripts.render_clip --match-id 3794 --publish
"""
from __future__ import annotations

import argparse
import logging
import sys

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

from src.db.database import SessionLocal
from src.services.video.clips.pipeline import (
    STEPS, create_clips_job, process_clips_job,
)


def main() -> int:
    ap = argparse.ArgumentParser(description="Рендер ролика-хайлайта из матча")
    ap.add_argument("--match-id", type=int, required=True)
    ap.add_argument("--mode", choices=["recent", "historical"], default="recent")
    ap.add_argument("--from-step", default=None,
                    help=f"стартовать с шага (opts: {', '.join(STEPS)}, alias 'overlay'->compose)")
    ap.add_argument("--dry-run", action="store_true",
                    help="показать план и выйти")
    ap.add_argument("--publish", action="store_true",
                    help="после сборки поставить в очередь публикации")
    ap.add_argument("--auto-approve", action="store_true",
                    help="одобрить автоматически (иначе pending_review)")
    args = ap.parse_args()

    if args.dry_run:
        print(f"План для match_id={args.match_id} mode={args.mode}:")
        for s in STEPS:
            print(f"  . {s}")
        print(f"  [через] мост -> VideoRenderJob(format='clips', status='done') -> publish_job_service")
        if args.publish:
            print("  . publish -> enqueue_publish_jobs(platforms)")
        return 0

    with SessionLocal() as db:
        job = create_clips_job(
            db, args.match_id, mode=args.mode,
            auto_approve=args.auto_approve,
            platforms=["instagram", "youtube"],
        )
        logger.info("Создан ClipsJob #%s (match=%s) from_step=%s",
                    job.id, args.match_id, args.from_step)
        res = process_clips_job(job.id, db=db, from_step=args.from_step)

        if res["final_status"] != "done":
            logger.error("❌ Клип не собран: %s", res.get("error"))
            return 1

        logger.info("✅ Клип #%s собран, render_job=%s", job.id, res.get("render_job_id"))

        if args.publish:
            from src.services.video.publish_job_service import enqueue_publish_jobs
            out = enqueue_publish_jobs(
                res["render_job_id"], db=db,
                platforms=job.target_platforms or ["instagram", "youtube"],
                publish_now=True,
            )
            logger.info("Публикация: ok=%s created=%s", out.get("ok"), out.get("created"))

    return 0


if __name__ == "__main__":
    sys.exit(main())
