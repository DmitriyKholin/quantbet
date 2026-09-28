import json
import time
from pathlib import Path
import redis
from src.config import settings
from src.utils.logger import logger
from src.analysis.backtest_engine import run_historical_backtest
CACHE_DIR = Path("models")
CACHE_FILE = CACHE_DIR / "latest_performance.json"
redis_client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
def update_performance_cache(bankroll: float = 100000.0, kelly_f: float = 0.2, use_mock: bool = False):
    """Фоновый расчет бэктеста и сохранение результата в кэш"""
    logger.info("📊 Начат фоновый расчет бэктеста для кэширования...")
    start_time = time.time()
    try:
        hist_df = run_historical_backtest(bankroll, fraction=kelly_f, allow_mock=use_mock)
        if hist_df is None or hist_df.empty:
            data = {
                "roi": 0.0, "total_profit": 0.0, "history": [],
                "win_rate": 0.0, "total_bets": 0, "avg_stake": 0.0,
                "equity_curve": [], "drawdown_curve": []
            }
        else:
            roi = (hist_df['profit'].sum() / hist_df['stake'].sum()) * 100
            total_profit = hist_df['profit'].sum()
            # Новые метрики
            total_bets = len(hist_df)
            wins = int(hist_df['win'].sum())
            win_rate = (wins / total_bets) * 100 if total_bets > 0 else 0.0
            avg_stake = float(hist_df['stake'].mean())
            # Кривые для графиков
            equity_curve = []
            drawdown_curve = []
            peak = bankroll
            for _, row in hist_df.iterrows():
                bank = float(row['bank'])
                date_str = str(row['date'])[:10]  # Оставляем только YYYY-MM-DD
                if bank > peak:
                    peak = bank
                dd = ((bank - peak) / peak) * 100 if peak > 0 else 0.0
                equity_curve.append({"date": date_str, "value": round(bank, 2)})
                drawdown_curve.append({"date": date_str, "value": round(dd, 2)})
            history_records = hist_df.tail(20).to_dict(orient="records")
            for record in history_records:
                record['date'] = str(record['date'])
            data = {
                "roi": round(roi, 2),
                "total_profit": round(total_profit, 2),
                "win_rate": round(win_rate, 2),
                "total_bets": total_bets,
                "avg_stake": round(avg_stake, 2),
                "equity_curve": equity_curve,
                "drawdown_curve": drawdown_curve,
                "history": history_records
            }
            # 1. Сохраняем в Redis (TTL = 12 часов)
        try:
            redis_client.set("analytics_performance", json.dumps(data), ex=43200)
        except Exception as e:
            logger.error(f"❌ Ошибка записи кэша аналитики в Redis: {e}")
            # 2. Фолбэк-кэш: JSON файл
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        exec_time = time.time() - start_time
        logger.info(f"✅ Кэш аналитики успешно обновлен за {exec_time:.2f} сек.")
    except Exception as e:
        logger.error(f"❌ Ошибка фонового обновления бэктеста: {e}")
def get_cached_performance() -> dict | None:
    """Получение предрассчитанных данных бэктеста из кэша"""
    try:
        cached = redis_client.get("analytics_performance")
        if cached:
            return json.loads(cached)
    except Exception as e:
        logger.error(f"❌ Ошибка чтения аналитики из Redis: {e}")
    if CACHE_FILE.exists():
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"❌ Ошибка чтения JSON-кэша аналитики: {e}")
    return None
