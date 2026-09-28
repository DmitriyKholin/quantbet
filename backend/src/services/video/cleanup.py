"""
Очистка диска видео-фабрики. Чистые функции + CLI (dry-run по умолчанию).

ТРИ НЕЗАВИСИМЫЕ ЗАДАЧИ (намеренно не смешаны):

1) prune_bg_cache — общий кэш стоковых фонов uploads/videos/_bg_cache/.
   ПОЧЕМУ LRU ПО РАЗМЕРУ, А НЕ TTL: кэш переиспользуется МЕЖДУ джобами
   (имя = md5(kind|query|orientation)). Популярный запрос ("football stadium")
   должен жить, пока есть место. TTL выбросил бы его вместе с мусором.
   Порядок удаления — по mtime (старые первыми), пока размер > лимита.

2) prune_failed_job_temp — временные клипы jobs/{id}/render/ у ПРОВАЛИВШИХСЯ
   джобов. Свежие оставляем для разбора (job 3 нам сегодня и пригодился),
   старше N дней — мусор. Успешные джобы render/ уже чистят сами
   (render_job_service: shutil.rmtree в finally).

3) cleanup_job_files — выборочное удаление артефактов ОДНОГО джоба.
   Заготовка под Фазу 8.5 (после подтверждения публикации в IG И YT).
   ВАЖНО: НЕ rmtree(jobs/{id}) — thumb.jpg лежит внутри и должен выжить.
   ВАЖНО: НЕ трогает _bg_cache — фон может переиспользовать другой джоб.

БЕЗОПАСНОСТЬ: все пути проверяются на принадлежность uploads/videos/ через
_is_inside(). Защита от того, что кривой путь в БД снесёт что-то снаружи.
"""
from __future__ import annotations

import logging
import os
import shutil
import time

from sqlalchemy import case
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

_VIDEO_ROOT_REL = os.path.join("uploads", "videos")
_BG_CACHE_REL = os.path.join(_VIDEO_ROOT_REL, "_bg_cache")
_JOBS_REL = os.path.join(_VIDEO_ROOT_REL, "jobs")

# Лимит кэша. Замер 20260822: jpg ~1MB, mp4 ~26MB.
# 2GB => ~15 роликов на видео-фонах или сотни на фото.
BG_CACHE_MAX_GB = float(os.getenv("BG_CACHE_MAX_GB", "2.0"))
FAILED_TEMP_TTL_DAYS = int(os.getenv("FAILED_TEMP_TTL_DAYS", "3"))


def _abspath(rel: str) -> str:
    """
    Относительные пути резолвим от CWD — та же конвенция, что в compose.py.
    В контейнере cwd=/app, код лежит в /app/src/..., БЕЗ backend/ в пути,
    поэтому подъём по __file__ давал / и модуль не видел uploads/.
    """
    return rel if os.path.isabs(rel) else os.path.abspath(rel)


def _is_inside(path: str, parent_rel: str) -> bool:
    """Защита: path обязан лежать внутри parent_rel. Иначе не удаляем."""
    p = os.path.realpath(_abspath(path))
    par = os.path.realpath(_abspath(parent_rel))
    return p == par or p.startswith(par + os.sep)


@dataclass
class PruneResult:
    removed: int = 0
    freed_bytes: int = 0
    kept: int = 0
    dry_run: bool = False
    details: list = field(default_factory=list)

    @property
    def freed_mb(self) -> float:
        return round(self.freed_bytes / 1024 / 1024, 1)

    def __str__(self) -> str:
        mode = "DRY-RUN" if self.dry_run else "APPLIED"
        return (f"[{mode}] removed={self.removed} kept={self.kept} "
                f"freed={self.freed_mb}MB")


# =====================================================================
# 1. LRU кэша фонов
# =====================================================================
def prune_bg_cache(max_gb: float = None, dry_run: bool = False) -> PruneResult:
    """
    Держит _bg_cache в пределах max_gb. Удаляет по mtime (старые первыми).
    Пустой/отсутствующий кэш -> no-op.
    """
    limit = int((max_gb if max_gb is not None else BG_CACHE_MAX_GB) * 1024**3)
    res = PruneResult(dry_run=dry_run)
    cache = _abspath(_BG_CACHE_REL)
    if not os.path.isdir(cache):
        return res

    entries = []
    total = 0
    for name in os.listdir(cache):
        fp = os.path.join(cache, name)
        if not os.path.isfile(fp):
            continue
        try:
            st = os.stat(fp)
        except OSError:
            continue
        entries.append((st.st_mtime, st.st_size, fp))
        total += st.st_size

    if total <= limit:
        res.kept = len(entries)
        logger.info("prune_bg_cache: %.1fMB <= лимит %.1fMB -> нечего чистить",
                    total / 1024**2, limit / 1024**2)
        return res

    entries.sort()  # по mtime: самые старые первыми
    for mtime, size, fp in entries:
        if total <= limit:
            res.kept += 1
            continue
        if not _is_inside(fp, _BG_CACHE_REL):   # paranoia
            res.kept += 1
            continue
        res.details.append(os.path.basename(fp))
        if not dry_run:
            try:
                os.remove(fp)
            except OSError as e:
                logger.warning("prune_bg_cache: не удалён %s: %s", fp, e)
                res.kept += 1
                continue
        total -= size
        res.removed += 1
        res.freed_bytes += size

    logger.info("prune_bg_cache: %s", res)
    return res


# =====================================================================
# 2. Временные клипы провалившихся джобов
# =====================================================================
def prune_failed_job_temp(session, older_than_days: int = None,
                          dry_run: bool = False) -> PruneResult:
    """
    Удаляет jobs/{id}/render/ у джобов status='failed', обновлённых раньше
    чем older_than_days назад. Свежие провалы не трогает — нужны для разбора.
    """
    from src.db.models import VideoRenderJob

    days = older_than_days if older_than_days is not None else FAILED_TEMP_TTL_DAYS
    cutoff = time.time() - days * 86400
    res = PruneResult(dry_run=dry_run)

    jobs = session.query(VideoRenderJob).filter(
        VideoRenderJob.status == "failed"
    ).all()

    for j in jobs:
        rd_rel = os.path.join(_JOBS_REL, str(j.id), "render")
        rd = _abspath(rd_rel)
        if not os.path.isdir(rd):
            continue

        ts = j.updated_at.timestamp() if j.updated_at else 0
        if ts > cutoff:
            res.kept += 1
            continue
        if not _is_inside(rd_rel, _JOBS_REL):   # paranoia
            res.kept += 1
            continue

        size = sum(
            os.path.getsize(os.path.join(dp, f))
            for dp, _, fs in os.walk(rd) for f in fs
            if os.path.isfile(os.path.join(dp, f))
        )
        res.details.append(f"job {j.id}: render/ ({round(size/1024**2,1)}MB)")
        if not dry_run:
            shutil.rmtree(rd, ignore_errors=True)
        res.removed += 1
        res.freed_bytes += size

    logger.info("prune_failed_job_temp(>%dd): %s", days, res)
    return res


# =====================================================================
# 3. Артефакты одного джоба — под Фазу 8.5
# =====================================================================
def cleanup_job_files(job_id: int, keep_thumbnail: bool = True,
                      dry_run: bool = False) -> PruneResult:
    """
    Удаляет тяжёлые артефакты джоба: output.mp4, voiceover/*, subs/*, render/.
    keep_thumbnail=True -> thumb.jpg остаётся (превью в истории админки).

    ВЫЗЫВАТЬ ТОЛЬКО после подтверждения публикации ОБЕИМИ платформами
    (Фаза 8.5). Пока IG или YT не вернул post_url — файл нужен для ретрая.

    НЕ трогает _bg_cache: фоны переиспользуются другими джобами.
    """
    res = PruneResult(dry_run=dry_run)
    job_rel = os.path.join(_JOBS_REL, str(job_id))
    job_dir = _abspath(job_rel)
    if not os.path.isdir(job_dir):
        return res
    if not _is_inside(job_rel, _JOBS_REL):
        logger.error("cleanup_job_files: путь вне jobs/ -> отказ: %s", job_rel)
        return res

    keep = {"thumb.jpg"} if keep_thumbnail else set()

    for name in os.listdir(job_dir):
        if name in keep:
            res.kept += 1
            continue
        target = os.path.join(job_dir, name)
        try:
            if os.path.isdir(target):
                size = sum(
                    os.path.getsize(os.path.join(dp, f))
                    for dp, _, fs in os.walk(target) for f in fs
                    if os.path.isfile(os.path.join(dp, f))
                )
                if not dry_run:
                    shutil.rmtree(target, ignore_errors=True)
            else:
                size = os.path.getsize(target)
                if not dry_run:
                    os.remove(target)
        except OSError as e:
            logger.warning("cleanup_job_files: %s: %s", target, e)
            res.kept += 1
            continue
        res.details.append(f"{name} ({round(size/1024**2,1)}MB)")
        res.removed += 1
        res.freed_bytes += size

    logger.info("cleanup_job_files(job=%d, keep_thumb=%s): %s",
                job_id, keep_thumbnail, res)
    return res


# =====================================================================
# 4. Файлы опубликованных джобов — Фаза 8.5
# =====================================================================
def cleanup_published_jobs(session, grace_min: int = None,
                           dry_run: bool = False) -> PruneResult:
    """
    Удаляет артефакты джобов, ПОДТВЕРЖДЁННО опубликованных на ВСЕХ платформах.

    Файл — единственный способ повторить публикацию. Поэтому удаляем только
    при полной уверенности; любое сомнение -> файл остаётся. Дешевле держать
    16МБ лишний день, чем потерять ролик, который YT не принял.

    DRY-RUN-ПУБЛИКАЦИИ ИГНОРИРУЕМ: в dry-run строки тоже получают
    status='done', но никуда ничего не залито. Удалить файл = потерять ролик.
    """
    from datetime import timedelta

    from sqlalchemy import func

    from src.config import settings
    from src.db.models import VideoPublishJob, VideoRenderJob
    from src.utils.time_utils import utc_now

    res = PruneResult(dry_run=dry_run)
    grace = settings.PUBLISH_CLEANUP_GRACE_MIN if grace_min is None else grace_min
    cutoff = utc_now() - timedelta(minutes=grace)

    # Агрегат по джобу: сколько строк, сколько done, есть ли dry-run,
    # когда последняя публикация.
    agg = (
        session.query(
            VideoPublishJob.video_render_job_id.label("job_id"),
            func.count(VideoPublishJob.id).label("total"),
            func.sum(
                case((VideoPublishJob.status == "done", 1), else_=0)
            ).label("done_cnt"),
            func.sum(
                case((VideoPublishJob.dry_run.is_(True), 1), else_=0)
            ).label("dry_cnt"),
            func.max(VideoPublishJob.published_at).label("last_pub"),
        )
        .group_by(VideoPublishJob.video_render_job_id)
        .all()
    )

    for row in agg:
        if row.total < 2:
            continue                               # не все платформы заведены
        if (row.done_cnt or 0) != row.total:
            continue                               # кто-то не опубликован
        if (row.dry_cnt or 0) > 0:
            continue                               # dry-run: файл НЕ трогаем
        if row.last_pub is None or row.last_pub > cutoff:
            continue                               # grace ещё не вышел

        # второй рубеж: синтетический URL = фиктивная публикация
        fake = (
            session.query(VideoPublishJob.id)
            .filter(VideoPublishJob.video_render_job_id == row.job_id,
                    VideoPublishJob.external_url.like("dryrun://%"))
            .first()
        )
        if fake:
            logger.warning("cleanup_published: job=%s имеет dryrun-URL -> пропуск",
                           row.job_id)
            continue

        job = session.get(VideoRenderJob, row.job_id)
        if job is None or job.files_cleaned_at is not None:
            continue                               # уже чистили

        sub = cleanup_job_files(row.job_id, keep_thumbnail=True, dry_run=dry_run)
        if sub.removed == 0:
            continue

        res.removed += sub.removed
        res.freed_bytes += sub.freed_bytes
        res.kept += sub.kept
        res.details.append(f"job {row.job_id}: {sub.removed} шт, {sub.freed_mb}MB")

        if not dry_run:
            job.files_cleaned_at = utc_now()
            job.output_path = None      # файла больше нет: путь врал бы админке
            session.commit()

    logger.info("cleanup_published_jobs(grace=%dm): %s", grace, res)
    return res


# =====================================================================
# Точка входа для scheduler
# =====================================================================
def run_video_cleanup(dry_run: bool = False) -> dict:
    """Ночная очистка: LRU кэша + временные клипы старых провалов."""
    from src.db.database import SessionLocal

    bg = prune_bg_cache(dry_run=dry_run)
    session = SessionLocal()
    try:
        tmp = prune_failed_job_temp(session, dry_run=dry_run)
        pub = cleanup_published_jobs(session, dry_run=dry_run)
    finally:
        session.close()

    return {
        "bg_cache": {"removed": bg.removed, "freed_mb": bg.freed_mb,
                     "kept": bg.kept, "details": bg.details},
        "failed_temp": {"removed": tmp.removed, "freed_mb": tmp.freed_mb,
                        "kept": tmp.kept, "details": tmp.details},
        "published": {"removed": pub.removed, "freed_mb": pub.freed_mb,
                      "kept": pub.kept, "details": pub.details},
        "dry_run": dry_run,
    }


if __name__ == "__main__":
    import json
    import sys
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    apply = "--apply" in sys.argv
    print(json.dumps(run_video_cleanup(dry_run=not apply),
                     ensure_ascii=False, indent=2))
