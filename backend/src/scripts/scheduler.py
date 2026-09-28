import json
import time
import subprocess
from datetime import timedelta
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from src.analysis.clv_tracker import update_clv
from src.analysis.ml_model import cache_ml_predictions
from src.db.database import SessionLocal
from src.db.models import Match, League
from src.ingestion.fetch_matches import TARGET_LEAGUES, fetch_matches_for_league
from src.ingestion.fetch_odds import LEAGUES_MAPPING, fetch_odds_for_league
from src.main import run_prediction_pipeline
from src.scripts.retrain_and_report import main as retrain_and_report_main
from src.scripts.train_market_calibration import train_and_save_market_calibration
from src.scripts.generate_breakdowns import run_pre as gen_pre, run_post as gen_post, cleanup as gen_cleanup
from src.services.analytics_cache_service import update_performance_cache
from src.services.seo_generation_service import generate_seo_cache
from src.services.video.orchestrator import orchestrate_job
from src.services.video.clips.pipeline_v2 import process_clips_job_v2 as process_clips_job
from src.services.video.clips.cleanup import cleanup_old_clips
from src.services.video.clips.disk_monitor import log_disk_stats
from src.services.video.clips.cleanup_clips import run_clips_cleanup
from src.services.video.token_health import check_token_health
from src.services.video.publish_job_service import (
    enqueue_publish_jobs,
    run_publish_job,
)
from src.utils.logger import logger
from src.utils.time_utils import utc_now

# Daily full refresh держим компактным, чтобы не съедать весь дневной лимит утром.
# При ODDS_DAILY_BUDGET=12 полный обход 10+ турниров оставил бы слишком мало quota
# для closing/value refresh в течение дня.
DAILY_PRIORITY_LEAGUES = {"PL", "PD", "SA", "BL1", "FL1", "CL"}

# Hot refresh включает все целевые турниры: 10 лиг + ЛЧ + ЧМ.
# Запросы делаются только если в БД есть матч в HOT_WINDOW_MINUTES.
POPULAR_LEAGUES_FOR_HOT_ODDS = {
    "PL",   # Premier League
    "PD",   # La Liga
    "SA",   # Serie A
    "BL1",  # Bundesliga
    "FL1",  # Ligue 1
    "ELC",  # Championship
    "DED",  # Eredivisie
    "BSA",  # Brasileirão Série A
    "PPL",  # Primeira Liga
    "CL",   # UEFA Champions League
    "WC",   # FIFA World Cup
}

FREE_API_PRIORITY_LEAGUES = DAILY_PRIORITY_LEAGUES
HOT_WINDOW_MINUTES = 720  # free API mode: окно 12 часов


def job_compute_elo():
    logger.info("🕒 [JOB] Старт пересчёта Elo (compute_elo)...")
    try:
        result = subprocess.run(
            ["python", "-m", "src.scripts.compute_elo"],
            check=True, capture_output=True, text=True, timeout=1800,
        )
        tail = (result.stdout or "").strip().splitlines()[-1:] or [""]
        logger.info(f"✅ [JOB] Elo пересчитан успешно. {tail[0]}")
    except subprocess.CalledProcessError as e:
        logger.error(
            f"❌ [JOB] compute_elo упал: rc={e.returncode} | "
            f"stderr={(e.stderr or '')[-500:]}"
        )
    except Exception as e:
        logger.error(f"❌ [JOB] compute_elo ошибка: {e}")


def job_fetch_matches():
    logger.info("🕒 [JOB] Старт обновления расписания матчей...")
    try:
        for code in TARGET_LEAGUES:
            fetch_matches_for_league(code)
            time.sleep(5)
        logger.info("✅ [JOB] Обновление матчей завершено.")
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка при скачивании матчей: {e}")


def _get_hot_leagues() -> list[str]:
    now = utc_now()
    hot_until = now + timedelta(minutes=HOT_WINDOW_MINUTES)

    with SessionLocal() as db:
        leagues = db.query(League).all()
        league_id_to_code = {league.id: league.code for league in leagues}

        upcoming_matches = db.query(Match).filter(
            Match.status.in_(["SCHEDULED", "TIMED"]),
            Match.date >= now,
            Match.date <= hot_until
        ).all()

        hot_codes = set()
        for match in upcoming_matches:
            league_code = league_id_to_code.get(match.league_id)
            if league_code in POPULAR_LEAGUES_FOR_HOT_ODDS:
                hot_codes.add(league_code)

        return sorted(hot_codes)


def job_fetch_odds(leagues_filter: list[str] | None = None, mode: str = "full"):
    if leagues_filter:
        allowed_codes = set(leagues_filter)
        mapping_items = [
            (sport_key, db_code)
            for sport_key, db_code in LEAGUES_MAPPING.items()
            if db_code in allowed_codes
        ]
        logger.info(f"🕒 [JOB] Старт парсинга коэффициентов ({mode}) только для лиг: {sorted(allowed_codes)}")
    else:
        allowed_codes = set(FREE_API_PRIORITY_LEAGUES)
        mapping_items = [
            (sport_key, db_code)
            for sport_key, db_code in LEAGUES_MAPPING.items()
            if db_code in allowed_codes
        ]
        logger.info(
            f"🕒 [JOB] Старт парсинга коэффициентов ({mode}) по priority-лигам free API: "
            f"{sorted(allowed_codes)}"
        )

    if not mapping_items:
        logger.info(f"ℹ️ [JOB] Нет подходящих лиг для парсинга коэффициентов ({mode}).")
        return

    try:
        for sport_key, db_code in mapping_items:
            fetch_odds_for_league(sport_key, db_code)
            time.sleep(2)
        logger.info(f"✅ [JOB] Линия успешно обновлена ({mode}).")
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка при парсинге коэффициентов ({mode}): {e}")


def job_fetch_odds_hot():
    try:
        hot_leagues = _get_hot_leagues()
        if not hot_leagues:
            logger.info(f"ℹ️ [JOB] Горячих популярных матчей в ближайшие {HOT_WINDOW_MINUTES} минут нет. Пропускаем hot-refresh линии.")
            return
        job_fetch_odds(leagues_filter=hot_leagues, mode="hot_15m")
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка hot-refresh коэффициентов: {e}")


def job_predict():
    logger.info("🕒 [JOB] Старт инференса предиктора...")
    try:
        logger.info("🔄 Обновление кэша предиктов для WEB API...")
        cache_ml_predictions()
        logger.info("🤖 Запуск оркестратора валуев (Paper Trading)...")
        run_prediction_pipeline()

        try:
            logger.info("🔎 Обновление programmatic SEO cache после инференса...")
            generate_seo_cache()
        except Exception as seo_error:
            logger.error(f"❌ [JOB] Ошибка SEO cache после инференса: {seo_error}")

        logger.info("✅ [JOB] Инференс завершен.")
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка при расчете прогнозов: {e}")


def job_clv_tracker():
    logger.info("🕒 [JOB] Старт обновления CLV...")
    try:
        update_clv()
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка CLV Tracker: {e}")


def job_update_analytics():
    logger.info("🕒 [JOB] Старт фонового обновления кэша аналитики (бэктест)...")
    try:
        update_performance_cache()
        logger.info("✅ [JOB] Кэш аналитики успешно обновлен.")
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка обновления аналитики: {e}")


def job_train_market_calibration():
    logger.info("🕒 [JOB] Старт обучения market calibration...")
    try:
        train_and_save_market_calibration()
        logger.info("✅ [JOB] Обучение market calibration завершено.")
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка обучения market calibration: {e}")


def job_retrain_and_report():
    logger.info("🕒 [JOB] Старт scheduled retrain and report...")
    try:
        report_path = retrain_and_report_main()

        quality_gate_status = None
        try:
            report_data = json.loads(Path(report_path).read_text(encoding="utf-8"))
            quality_gate_status = (report_data.get("quality_gate") or {}).get("status")
        except Exception as parse_error:
            logger.warning(f"⚠️ [JOB] Не удалось прочитать quality_gate из отчёта: {parse_error}")

        if quality_gate_status:
            logger.info(
                f"✅ [JOB] Retrain and report завершен: {report_path} | quality_gate={quality_gate_status}"
            )
        else:
            logger.info(f"✅ [JOB] Retrain and report завершен: {report_path}")
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка retrain and report: {e}")


def job_generate_seo_cache():
    logger.info("🕒 [JOB] Старт генерации programmatic SEO cache...")
    try:
        result = generate_seo_cache()
        logger.info(f"✅ [JOB] Programmatic SEO cache обновлен: {result}")
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка генерации programmatic SEO cache: {e}")




# seo_dynamic_widgets_from_matches_job_v1
def update_seo_dynamic_widgets_from_matches_job():
    """
    Обновляет динамические SEO-виджеты из таблицы matches.
    Сейчас обновляет champions-league:table, далее сюда можно добавить ЧМ-2026 groups.
    """
    try:
        from src.scripts.update_seo_widgets_from_matches import main as update_widgets_main

        update_widgets_main()
        logger.info("✅ SEO dynamic widgets updated from matches")
    except Exception:
        logger.exception("❌ Failed to update SEO dynamic widgets from matches")


def job_generate_breakdowns_pre():
    try:
        # порциями в течение дня, не пачкой; daily hard-cap внутри generate_breakdowns
        created = gen_pre(limit=4, dry_run=False)
        logger.info(f"✅ [JOB] Pre-match breakdowns created: {created}")
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка генерации pre-match статей: {e}")

def job_generate_breakdowns_post():
    try:
        # реже и меньше; без fake-post дублей; daily/TG caps внутри generate_breakdowns
        created = gen_post(limit=2, dry_run=False)
        logger.info(f"✅ [JOB] Post-match breakdowns created: {created}")
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка генерации post-match статей: {e}")

def job_cleanup_breakdowns():
    try:
        deleted = gen_cleanup(dry_run=False)
        logger.info(f"✅ [JOB] Cleanup non-SEO breakdowns: removed={deleted}")
    except Exception as e:
        logger.error(f"❌ [JOB] Ошибка cleanup breakdowns: {e}")


def job_video_cleanup():
    """
    Ночная очистка диска видео-фабрики (Фаза 8):
      - LRU кэша стоковых фонов _bg_cache (лимит BG_CACHE_MAX_GB, по умолч. 2GB)
      - временные клипы render/ у джобов status='failed' старше 3 дней
    Файлы успешных джобов НЕ трогает — их удаляет Фаза 8.5 после подтверждения
    публикации обеими платформами (cleanup_job_files).
    """
    from src.services.video.cleanup import run_video_cleanup

    logger.info("🧹 [VIDEO] Старт очистки диска видео-фабрики...")
    try:
        res = run_video_cleanup(dry_run=False)
        bg, tmp = res["bg_cache"], res["failed_temp"]
        logger.info(
            "🧹 [VIDEO] Очистка завершена: кэш removed=%d freed=%.1fMB kept=%d | "
            "failed-temp removed=%d freed=%.1fMB",
            bg["removed"], bg["freed_mb"], bg["kept"],
            tmp["removed"], tmp["freed_mb"],
        )
    except Exception as e:  # noqa: BLE001 — очистка не должна ронять scheduler
        logger.error("❌ [VIDEO] Очистка упала: %s", e, exc_info=True)


def job_poll_video_queue():
    """
    Поллер очереди видео-рендера: забрать первый pending job
    ('pending' = поставлен в очередь через API; 'queued' занят tts_job_service), прогнать через оркестратор.
    Вызывается каждую минуту (Фаза 7.3). Обрабатывает по одному job за раз
    (рендер жжёт CPU, параллелить нельзя — душим соседей).
    """
    from src.db.database import SessionLocal
    from src.db.models import VideoRenderJob

    try:
        with SessionLocal() as db:
            job = db.query(VideoRenderJob).filter(
                VideoRenderJob.status == "pending"
            ).order_by(VideoRenderJob.id).first()

            if not job:
                # очередь пустая — молча выходим (ноль логов в простое)
                return

            logger.info("🎬 [VIDEO] Поллер подхватил job=%s format=%s", job.id, job.format)
            result = orchestrate_job(job.id, db=db)
            logger.info(
                "🎬 [VIDEO] Оркестратор завершён job=%s final_status=%s steps=%s",
                job.id, result["final_status"], result["steps_executed"],
            )

            # --- Автопилот: одобрение и публикация без участия человека ---
            # Делаем здесь же, одной сессией: если отдать это фазе A поллера
            # публикации, она поставит ролик в ближайшее окно PUBLISH_SLOTS,
            # а нам нужен ТОЧНЫЙ слот автопилота (job.publish_at).
            db.refresh(job)
            if (result["final_status"] == "done" and job.auto_approve
                    and job.review_status != "approved"):
                job.review_status = "approved"
                job.reviewed_at = utc_now()
                db.commit()
                platforms = list(job.target_platforms or ["instagram", "youtube"])
                res = enqueue_publish_jobs(
                    job.id, db=db, platforms=platforms, at=job.publish_at,
                )
                if res["ok"]:
                    logger.info(
                        "🤖 [AUTOPILOT] job=%s одобрен автоматически -> %s на %s",
                        job.id, platforms, job.publish_at,
                    )
                else:
                    logger.warning(
                        "🤖 [AUTOPILOT] job=%s не поставлен в публикацию: %s",
                        job.id, res["error"],
                    )
    except Exception as e:
        logger.error("❌ [VIDEO] Ошибка поллера: %s", e)


# Сколько публикаций исполняем за один тик. Очередь, выпущенная залпом,
# читается платформами как спам — растягиваем во времени.
_PUBLISH_PER_TICK = 2


def job_poll_publish_queue():
    """
    Поллер публикации (Фаза 8.3). Каждые 5 минут, две независимые фазы:

      A. approved-рендеры без строк публикации -> ставим в очередь
      B. pending-публикации, чей срок наступил -> исполняем

    Публикуются ТОЛЬКО ролики с review_status == 'approved' (полуавтомат:
    человек нажал «Одобрить» в админке). При settings.PUBLISH_DRY_RUN=True
    реальные API платформ не вызываются вообще.
    """
    from sqlalchemy import or_
    from src.config import settings
    from src.db.database import SessionLocal
    from src.db.models import VideoPublishJob, VideoRenderJob

    try:
        with SessionLocal() as db:
            # --- Фаза A: постановка в очередь ---
            try:
                published_ids = db.query(VideoPublishJob.video_render_job_id).distinct()
                ready = (
                    db.query(VideoRenderJob)
                    .filter(
                        VideoRenderJob.status == "done",
                        VideoRenderJob.review_status == "approved",
                        VideoRenderJob.output_path.isnot(None),
                        ~VideoRenderJob.id.in_(published_ids),
                    )
                    .order_by(VideoRenderJob.id)
                    .limit(_PUBLISH_PER_TICK)
                    .all()
                )
                for job in ready:
                    # target_platforms задаёт админка/автопилот. Без него
                    # ролик уехал бы на ОБЕ платформы независимо от выбора.
                    res = enqueue_publish_jobs(
                        job.id, db=db,
                        platforms=list(job.target_platforms) if job.target_platforms else None,
                    )
                    if res["ok"]:
                        logger.info(
                            "📤 [PUBLISH] В очередь job=%s created=%s",
                            job.id, [c["platform"] for c in res["created"]],
                        )
                    else:
                        logger.warning(
                            "📤 [PUBLISH] Не поставлен job=%s: %s", job.id, res["error"]
                        )
            except Exception as e:
                logger.error("❌ [PUBLISH] Фаза A (очередь): %s", e)

            # --- Фаза B: исполнение ---
            try:
                now = utc_now()
                pending = (
                    db.query(VideoPublishJob)
                    .filter(
                        VideoPublishJob.status == "pending",
                        VideoPublishJob.attempts < settings.PUBLISH_MAX_ATTEMPTS,
                        or_(
                            VideoPublishJob.scheduled_at.is_(None),
                            VideoPublishJob.scheduled_at <= now,
                        ),
                    )
                    .order_by(VideoPublishJob.id)
                    .limit(_PUBLISH_PER_TICK)
                    .all()
                )
                if not pending:
                    return  # очередь пуста — молча выходим (ноль логов в простое)

                for pj in pending:
                    out = run_publish_job(pj.id, db=db)
                    if out["ok"]:
                        logger.info(
                            "📤 [PUBLISH] OK pj=%s platform=%s dry_run=%s url=%s",
                            pj.id, out["platform"], out["dry_run"], out["external_url"],
                        )
                    else:
                        logger.warning(
                            "📤 [PUBLISH] FAIL pj=%s platform=%s: %s",
                            pj.id, out["platform"], out["error"],
                        )
            except Exception as e:
                logger.error("❌ [PUBLISH] Фаза B (исполнение): %s", e)

    except Exception as e:
        logger.error("❌ [PUBLISH] Ошибка поллера публикации: %s", e)


def job_token_health():
    """Health-check токенов YT/IG (Фаза 9, приоритет 3). Раз в 6 часов.

    Не публикует ничего — только проверяет живость/срок токенов и пишет
    алерты в админку (system_alerts): истечение заранее, отзыв/смерть по факту.
    Токен снова жив -> активный алерт гасится автоматически. 0 units квоты YT.
    """
    try:
        res = check_token_health()
        logger.info("job_token_health: %s", res)
    except Exception:
        logger.exception("job_token_health: непойманный сбой health-check токенов")


def start_scheduler():
    scheduler = BackgroundScheduler()

    # Ежедневные SEO-разборы: 10:15, 14:15, 18:15 и 22:15
    scheduler.add_job(
        job_generate_breakdowns_pre,
        trigger=CronTrigger(hour="10,14", minute=15),
        id="generate_breakdowns_pre_morning",
        max_instances=1,
        replace_existing=True,
        coalesce=True,
    )
    scheduler.add_job(
        job_generate_breakdowns_pre,
        trigger=CronTrigger(hour="18,22", minute=15),
        id="generate_breakdowns_pre_evening",
        max_instances=1,
        replace_existing=True,
        coalesce=True,
    )

    # Post-match раз в 2 часа, мелкими порциями (без fake-клонов pre→post)
    scheduler.add_job(
        job_generate_breakdowns_post,
        trigger=IntervalTrigger(hours=2),
        id="generate_breakdowns_post_hourly",
        max_instances=1,
        replace_existing=True,
        coalesce=True,
    )

    # Ночной cleanup
    scheduler.add_job(
        job_cleanup_breakdowns,
        trigger=CronTrigger(hour=2, minute=45),
        id="cleanup_breakdowns_daily",
        max_instances=1,
        replace_existing=True,
        coalesce=True,
    )

    # Ежедневный пересчёт Elo ПОСЛЕ подтяжки результатов (2:00),
    # но ДО market_calibration (4:10) и retrain (4:40),
    # чтобы модель обучалась на свежем Elo.
    scheduler.add_job(
        job_compute_elo,
        trigger=CronTrigger(hour=2, minute=30),
        id="compute_elo_daily",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
        replace_existing=True,
    )

    scheduler.add_job(
        job_fetch_matches,
        trigger=CronTrigger(hour=2, minute=0),
        id="fetch_matches_daily",
        max_instances=1
    )

    # Intraday results/status refresh.
    # Needed so FINISHED matches appear in quality reports without waiting for the next day.
    scheduler.add_job(
        job_fetch_matches,
        trigger=IntervalTrigger(hours=2),
        id="fetch_matches_intraday_interval",
        max_instances=1,
        coalesce=True,
        replace_existing=True
    )

    # FREE API MODE:
    # Полный обход всех лиг раз в день. Частый полный обход быстро съедает quota.
    scheduler.add_job(
        job_fetch_odds,
        trigger=CronTrigger(hour=3, minute=10),
        kwargs={"mode": "full_daily_free_api"},
        id="fetch_odds_daily",
        max_instances=1,
        replace_existing=True
    )

    # FREE API MODE:
    # Горячие лиги обновляем раз в 3 часа, а не каждые 15 минут.
    # Для настоящего CLV лучше платный odds feed, но так мы не убиваем бесплатный лимит.
    scheduler.add_job(
        job_fetch_odds_hot,
        trigger=IntervalTrigger(hours=3),
        id="fetch_odds_hot_interval",
        max_instances=1,
        replace_existing=True
    )

    scheduler.add_job(
        job_predict,
        trigger=IntervalTrigger(hours=1),
        id="predict_interval",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        next_run_time=utc_now() + timedelta(minutes=1)
    )

    scheduler.add_job(
        job_clv_tracker,
        trigger=IntervalTrigger(minutes=15),
        id="clv_tracker_interval",
        max_instances=1
    )

    scheduler.add_job(
        job_update_analytics,
        trigger=IntervalTrigger(hours=6),
        id="analytics_cache_interval",
        max_instances=1
    )

    scheduler.add_job(
        job_generate_seo_cache,
        trigger=IntervalTrigger(minutes=30),
        id="seo_cache_interval",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        next_run_time=utc_now() + timedelta(minutes=3)
    )


    scheduler.add_job(
        job_train_market_calibration,
        trigger=CronTrigger(hour=4, minute=10),
        id="market_calibration_daily",
        max_instances=1
    )

    scheduler.add_job(
        job_retrain_and_report,
        trigger=CronTrigger(hour=4, minute=40),
        id="retrain_and_report_daily",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
        replace_existing=True
    )

    # Очистка диска видео-фабрики: 03:25 UTC = 06:25 МСК.
    # ВНИМАНИЕ: BackgroundScheduler() без timezone -> часы тут UTC.
    # Окно выбрано между compute_elo (02:30) и market_calibration (04:10),
    # не вплотную к джобу на 03:10 — чтобы не толкаться по CPU и диску.
    scheduler.add_job(
        job_video_cleanup,
        trigger=CronTrigger(hour=3, minute=25),
        id="video_cleanup_daily",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )

    scheduler.add_job(
        job_poll_video_queue,
        trigger=IntervalTrigger(minutes=1),
        id="video_queue_poller",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        next_run_time=utc_now() + timedelta(seconds=15),
    )

    # Поллер публикации (Фаза 8.3). Интервал 5 мин — публикация не срочная,
    # лишние тики = лишние запросы к API платформ. next_run_time +45с,
    # чтобы не стартовать одновременно с video_queue_poller и seo-джобом.
    scheduler.add_job(
        job_poll_publish_queue,
        trigger=IntervalTrigger(minutes=5),
        id="video_publish_poller",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        next_run_time=utc_now() + timedelta(seconds=45),
    )

    scheduler.add_job(
        update_seo_dynamic_widgets_from_matches_job,
        IntervalTrigger(minutes=5),
        id="seo_dynamic_widgets_from_matches_interval_v1",
        name="SEO dynamic widgets from matches",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        next_run_time=utc_now() + timedelta(seconds=30),
    )

    # Health-check токенов публикации: раз в 6ч, первый прогон через минуту
    # после старта (чтобы сразу увидеть протухшие токены в админке).
    scheduler.add_job(
        job_token_health,
        IntervalTrigger(hours=6),
        id="token_health_v1",
        name="Health-check токенов YT/IG (алерты в админку)",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        next_run_time=utc_now() + timedelta(seconds=60),
    )


    scheduler.add_job(
        job_poll_clips_queue,
        trigger=IntervalTrigger(minutes=2),
        id="clips_queue_poller",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
        next_run_time=utc_now() + timedelta(seconds=20),
    )

    # Очистка диска клипов: ежедневно 06:30 UTC. НЕ вплотную к video_cleanup
    # (03:25) — чтобы не толкаться по CPU/диску.
    scheduler.add_job(
        job_clips_cleanup,
        trigger=CronTrigger(hour=6, minute=30),
        id="clips_disk_cleanup",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )

    # Автопилот видео-фабрики (каждые 30 мин проверяет cron-правила)
    scheduler.add_job(
        job_video_autopilot,
        IntervalTrigger(minutes=5),
        id="video_autopilot_v1",
        name="Автопилот: генерация видео по расписанию",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        next_run_time=utc_now() + timedelta(minutes=2),
    )

    scheduler.start()
    logger.info("🚀 APScheduler успешно запущен! Нажмите Ctrl+C для выхода.")

    try:
        while True:
            time.sleep(2)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        logger.info("🛑 Планировщик остановлен.")




# =====================================================================
# Фаза 11: автопилот видео-фабрики на СЛОТАХ (без cron/croniter)
# =====================================================================

def job_video_autopilot():
    """Слот-автопилот: заранее готовит ролик к публикации в заданное время.

    ПОЧЕМУ НЕ CRON: пакет croniter в образе scheduler отсутствует, и прежняя
    реализация молча выходила на первой строке — автопилот не отработал ни
    разу. Здесь время слота хранится как 'HH:MM' + таймзона и разбирается
    штатным zoneinfo: нет зависимости, и переход на зимнее время учитывается.

    LEAD-TIME: сборка 1080x1920 на CPU занимает минуты. Стартовать рендер в
    момент публикации = гарантированно опоздать, поэтому джоб создаётся за
    lead_time_min до слота, а публикация ставится ровно на время слота.

    РАЗНООБРАЗИЕ: в пределах суток тематика и стиль не повторяются —
    одинаковые ролики подряд платформы читают как спам.
    """
    import random
    from datetime import timedelta
    from zoneinfo import ZoneInfo

    from src.db.models import VideoAutopilotSlot, VideoRenderJob, GeneratedScript
    from src.services.video import topic_router, script_gen
    from src.services.video.styles import list_styles

    try:
        with SessionLocal() as db:
            slots = (db.query(VideoAutopilotSlot)
                     .filter(VideoAutopilotSlot.enabled.is_(True))
                     .order_by(VideoAutopilotSlot.slot_time).all())
            if not slots:
                return  # автопилот выключен — молча выходим (ноль логов в простое)

            now_utc = utc_now()

            for slot in slots:
                try:
                    tz = ZoneInfo(slot.tz)
                    now_local = now_utc.astimezone(tz)
                    today = now_local.strftime("%Y-%m-%d")

                    # Слот уже отработал сегодня (защита от двойного тика).
                    if slot.last_launched_date == today:
                        continue

                    hh, mm = slot.slot_time.split(":")
                    publish_local = now_local.replace(
                        hour=int(hh), minute=int(mm), second=0, microsecond=0)
                    start_local = publish_local - timedelta(minutes=slot.lead_time_min)

                    if now_local < start_local:
                        continue  # рано, ждём окна рендера

                    # Слот просрочен больше чем на час (сервис лежал/перезапуск):
                    # не догоняем — пост не в своё время хуже пропуска.
                    if now_local > publish_local + timedelta(hours=1):
                        logger.warning(
                            "🤖 [AUTOPILOT] слот #%s (%s %s) просрочен, пропускаю сутки",
                            slot.id, slot.slot_time, slot.tz)
                        slot.last_launched_date = today
                        db.commit()
                        continue

                    # --- Антиповтор в пределах суток (по локальной дате слота) ---
                    day_start_utc = now_local.replace(
                        hour=0, minute=0, second=0, microsecond=0).astimezone(
                        ZoneInfo("UTC"))
                    todays = (db.query(VideoRenderJob)
                              .filter(VideoRenderJob.source_ref.like("autopilot:%"),
                                      VideoRenderJob.created_at >= day_start_utc)
                              .all())
                    used_formats = {j.format for j in todays if j.format}
                    used_styles = {j.style for j in todays if j.style}

                    # --- Тематика с реально существующими данными ---
                    fmt_key, topic, reasons = topic_router.pick_format_with_topic(
                        db, exclude=used_formats)
                    if fmt_key is None:
                        detail = "; ".join(f"{k}: {v}" for k, v in reasons.items())
                        logger.error("🤖 [AUTOPILOT] слот #%s: нет тем. %s",
                                     slot.id, detail)
                        _create_alert(
                            db, category="render_fail", severity="warning",
                            title=f"Автопилот {slot.slot_time}: нет данных для ролика",
                            message=detail, meta={"slot_id": slot.id},
                        )
                        slot.last_launched_date = today  # не долбим LLM каждые 5 мин
                        db.commit()
                        continue

                    # --- Стиль, не использованный сегодня ---
                    style_pool = [s for s in list_styles() if s not in used_styles]
                    style_key = random.choice(style_pool or list_styles())

                    # --- Скрипт ---
                    script_result = script_gen.generate_script(
                        format_key=fmt_key, topic=topic, db=db, temperature=0.8)
                    if script_result.get("status") != "ready":
                        err = script_result.get("error_message")
                        logger.error("🤖 [AUTOPILOT] слот #%s: скрипт не собран: %s",
                                     slot.id, err)
                        _create_alert(
                            db, category="render_fail", severity="warning",
                            title=f"Автопилот {slot.slot_time}: LLM не дал скрипт",
                            message=err, meta={"slot_id": slot.id, "format": fmt_key},
                        )
                        slot.last_launched_date = today
                        db.commit()
                        continue

                    gs = db.get(GeneratedScript, script_result["id"])
                    variety = (gs.variety or {}) if gs else {}
                    if gs is not None:
                        # Скрипт и рендер обязаны знать ОДИН стиль.
                        gs.style = style_key
                        gs.variety = {**(gs.variety or {}), "style": style_key}

                    job = VideoRenderJob(
                        status="pending", progress=0,
                        format=fmt_key,
                        topic=script_result.get("title") or fmt_key,
                        style=style_key,
                        voice=variety.get("voice_id"),
                        music_on=True,
                        generated_script_id=script_result["id"],
                        source_ref=f"autopilot:{slot.id}",
                        auto_approve=True,
                        target_platforms=list(slot.platforms or ["instagram", "youtube"]),
                        publish_at=publish_local.astimezone(ZoneInfo("UTC")),
                    )
                    db.add(job)
                    slot.last_launched_date = today
                    db.commit()
                    db.refresh(job)

                    logger.info(
                        "🤖 [AUTOPILOT] слот %s %s -> job=%s (%s / %s), публикация %s",
                        slot.slot_time, slot.tz, job.id, fmt_key, style_key,
                        job.publish_at,
                    )

                except Exception:
                    logger.exception("🤖 [AUTOPILOT] сбой слота #%s", slot.id)
                    db.rollback()

    except Exception:
        logger.exception("🤖 [AUTOPILOT] критический сбой")


def _create_alert(session, category, severity, title, message=None,
                  meta=None, related_job_id=None, related_publish_id=None):
    """SystemAlert с дедупликацией активных однотипных сигналов."""
    from src.db.models import SystemAlert

    dedup_key = None
    if category in ("token_expiring", "token_dead", "quota_hit"):
        platform = meta.get("platform") if meta else None
        if platform:
            dedup_key = f"{category}:{platform}"

    if dedup_key:
        existing = (session.query(SystemAlert)
                    .filter(SystemAlert.dedup_key == dedup_key,
                            SystemAlert.is_resolved.is_(False))
                    .first())
        if existing:
            existing.message = message
            existing.meta = meta
            existing.updated_at = utc_now()
            return existing

    alert = SystemAlert(
        severity=severity, category=category, title=title, message=message,
        meta=meta, dedup_key=dedup_key,
        related_job_id=related_job_id, related_publish_id=related_publish_id,
    )
    session.add(alert)
    return alert



# =====================================================================
# Фаза Clips: поллер очереди клипов + очистка диска
# =====================================================================

# =====================================================================
# Фаза Clips: поллер очереди клипов + очистка диска
# =====================================================================

def job_poll_clips_queue():
    """Поллер очереди клипов: один pending clips_job за тик (каждые 2 мин).
    Рендер жжёт CPU, поэтому по одному — не душим соседние проекты."""
    from src.db.database import SessionLocal
    from src.db.models import ClipsJob

    try:
        with SessionLocal() as db:
            job = (
                db.query(ClipsJob)
                .filter(ClipsJob.status == "pending")
                .order_by(ClipsJob.id)
                .first()
            )
            if not job:
                return  # очередь пуста — молча выходим (ноль логов в простое)

            logger.info("🎬 [CLIPS] Поллер подхватил clips_job=%s mode=%s", job.id, job.mode)
            res = process_clips_job(job.id, db=db)
            logger.info("🎬 [CLIPS] job=%s -> %s", job.id, res.get("final_status"))
    except Exception:
        logger.exception("❌ [CLIPS] Ошибка поллера клипов")


def job_clips_cleanup():
    """Ежедневная очистка диска клипов: 06:30 UTC."""
    from src.db.database import SessionLocal
    
    try:
        with SessionLocal() as db:
            stats = cleanup_old_clips(db, dry_run=False)
            logger.info(
                "🧹 [CLIPS] Очистка: finals=%d failed=%d freed=%.1fMB",
                stats["deleted_finals"], stats["deleted_failed"], stats["freed_mb"]
            )
    except Exception:
        logger.exception("❌ [CLIPS] Очистка клипов упала")



def task_cleanup_old_clips():
    """Очистка старых клипов и артефактов (daily 03:00)."""
    from src.db.database import get_db
    db = next(get_db())
    try:
        stats = cleanup_old_clips(db, dry_run=False)
        logger.info(
            "Cleanup clips: deleted %d finals, %d failed, freed %.1f MB",
            stats["deleted_finals"], stats["deleted_failed"], stats["freed_mb"]
        )
    except Exception as exc:
        logger.exception("Cleanup clips failed: %s", exc)
    finally:
        db.close()




# ── Clips v2 Queue Poller ────────────────────────────────────────────────────



# ══════════════════════════════════════════════════════════════════════════════
# Entry Point
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    start_scheduler()
