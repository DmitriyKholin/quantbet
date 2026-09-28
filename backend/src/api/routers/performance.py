import math
import time
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from src.api.deps import require_pro_plan
from src.analysis.backtest_engine import run_historical_backtest
from src.services.analytics_cache_service import get_cached_performance
from src.schemas.api_schemas import PerformanceResponse
from src.utils.logger import logger

router = APIRouter(prefix="/performance", tags=["Analytics"])


def _safe_number(value: float) -> float:
    """
    JSON в Starlette/FastAPI не может сериализовать NaN/Infinity.
    Для UI лучше вернуть 0.0, чем ронять весь endpoint и получать Failed to fetch.
    """
    return value if math.isfinite(value) else 0.0


def _json_safe(value: Any) -> Any:
    """
    Рекурсивно приводит ответ performance к JSON-safe виду:
    - NaN / +Infinity / -Infinity -> 0.0
    - numpy/pandas scalar -> native python type
    - datetime/date -> ISO string
    - Decimal -> float
    - dict/list/tuple/set -> рекурсивная очистка

    Это особенно важно для cached performance, потому что cache может содержать
    NaN в history/confidence_score/uncertainty_score или расчетных кривых.
    """
    if value is None or isinstance(value, (str, bool)):
        return value

    if isinstance(value, int) and not isinstance(value, bool):
        return value

    if isinstance(value, float):
        return _safe_number(value)

    if isinstance(value, Decimal):
        return _safe_number(float(value))

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}

    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]

    # numpy scalar / pandas scalar часто имеют .item()
    item_method = getattr(value, "item", None)
    if callable(item_method):
        try:
            return _json_safe(item_method())
        except Exception:
            pass

    # pandas Timestamp и похожие объекты
    isoformat_method = getattr(value, "isoformat", None)
    if callable(isoformat_method):
        try:
            return isoformat_method()
        except Exception:
            pass

    return value


@router.get("/backtest", response_model=PerformanceResponse)
def run_backtest(
        bankroll: float = 100000.0,
        kelly_f: float = 0.2,
        use_mock: bool = False,
        current_user=Depends(require_pro_plan)
):
    start_time = time.time()
    try:
        if bankroll == 100000.0 and kelly_f == 0.2 and not use_mock:
            cached_data = get_cached_performance()
            if cached_data is not None:
                exec_time = time.time() - start_time
                logger.info(f"⚡ [CACHE HIT] /performance/backtest выполнен за {exec_time:.4f} сек.")
                return _json_safe(cached_data)

        hist_df = run_historical_backtest(bankroll, fraction=kelly_f, allow_mock=use_mock)

        if hist_df is None or hist_df.empty:
            result = {
                "roi": 0.0,
                "total_profit": 0.0,
                "history": [],
                "win_rate": 0.0,
                "total_bets": 0,
                "avg_stake": 0.0,
                "equity_curve": [],
                "drawdown_curve": [],
            }
        else:
            total_stake = float(hist_df["stake"].sum())
            total_profit = float(hist_df["profit"].sum())
            total_bets = int(len(hist_df))
            wins = int(hist_df["win"].sum())

            roi = (total_profit / total_stake) * 100 if total_stake > 0 else 0.0
            win_rate = (wins / total_bets) * 100 if total_bets > 0 else 0.0
            avg_stake = float(hist_df["stake"].mean()) if total_bets > 0 else 0.0

            equity_curve = []
            drawdown_curve = []
            peak = float(bankroll)

            for _, row in hist_df.iterrows():
                bank = float(row["bank"])
                date_str = str(row["date"])[:10]

                if math.isfinite(bank) and bank > peak:
                    peak = bank

                dd = ((bank - peak) / peak) * 100 if peak > 0 else 0.0

                equity_curve.append({
                    "date": date_str,
                    "value": round(_safe_number(bank), 2),
                })
                drawdown_curve.append({
                    "date": date_str,
                    "value": round(_safe_number(dd), 2),
                })

            history_records = hist_df.tail(200).to_dict(orient="records")
            for record in history_records:
                record["date"] = str(record.get("date", ""))

            result = {
                "roi": round(_safe_number(roi), 2),
                "total_profit": round(_safe_number(total_profit), 2),
                "win_rate": round(_safe_number(win_rate), 2),
                "total_bets": total_bets,
                "avg_stake": round(_safe_number(avg_stake), 2),
                "equity_curve": equity_curve,
                "drawdown_curve": drawdown_curve,
                "history": history_records,
            }

        exec_time = time.time() - start_time
        logger.info(f"⏳ [CALCULATED] /performance/backtest выполнен за {exec_time:.4f} сек.")
        return _json_safe(result)

    except Exception as e:
        logger.error(f"❌ Ошибка при симуляции бэктеста: {e}")
        raise HTTPException(status_code=500, detail="Ошибка при симуляции бэктеста.")


@router.get("/public-track-record")
def public_track_record():
    """
    Публичный (без авторизации) агрегат виртуального трек-рекорда ИИ.
    Безопасно: только обезличенные агрегаты, никаких пользовательских данных.
    Ошибки не роняют главную — фронт при любой проблеме просто не покажет блок.
    """
    from src.db.database import SessionLocal
    from src.db.models import BetDecision

    try:
        with SessionLocal() as db:
            total = db.query(BetDecision).count()
            placed = db.query(BetDecision).filter(BetDecision.status == "placed").count()
            settled_bets = db.query(BetDecision).filter(BetDecision.status == "settled").all()

            settled = len(settled_bets)

            total_pnl = 0.0
            total_staked = 0.0
            wins = 0
            clv_values = []

            for b in settled_bets:
                if b.pnl is not None:
                    total_pnl += float(b.pnl)
                if b.stake_amount:
                    total_staked += float(b.stake_amount)
                if b.result_hit == 1:
                    wins += 1
                if b.clv_pct is not None:
                    clv_values.append(float(b.clv_pct))

            roi_pct = (total_pnl / total_staked * 100.0) if total_staked > 0 else 0.0
            win_rate = (wins / settled * 100.0) if settled > 0 else 0.0
            avg_clv_pct = (sum(clv_values) / len(clv_values)) if clv_values else 0.0

            result = {
                "generated": total,
                "placed": placed,
                "settled": settled,
                "pnl": round(_safe_number(total_pnl), 0),
                "roi_pct": round(_safe_number(roi_pct), 1),
                "win_rate_pct": round(_safe_number(win_rate), 1),
                "avg_clv_pct": round(_safe_number(avg_clv_pct), 2),
                "clv_sample": len(clv_values),
            }
        return _json_safe(result)

    except Exception as e:
        logger.error(f"❌ public-track-record error: {e}")
        # Возвращаем безопасный пустой ответ, чтобы фронт скрыл блок, а не падал.
        return {"generated": 0, "placed": 0, "settled": 0, "pnl": 0,
                "roi_pct": 0, "win_rate_pct": 0, "avg_clv_pct": 0, "clv_sample": 0}
