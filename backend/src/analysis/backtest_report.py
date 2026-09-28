from __future__ import annotations

from src.analysis.backtest_engine import run_historical_backtest
from src.utils.logger import logger


def build_backtest_report(
    bankroll: float = 100000,
    fraction: float = 0.2,
    hours_before: int = 12,
    allow_mock: bool = True,
    policy_mode: str = "raw_pricing",
) -> dict:
    logger.info("📊 Запуск backtest report...")

    df = run_historical_backtest(
        bankroll=bankroll,
        fraction=fraction,
        hours_before=hours_before,
        allow_mock=allow_mock,
        policy_mode=policy_mode,
    )

    if df is None:
        return {
            "ok": False,
            "skipped": True,
            "reason": "run_historical_backtest returned None",
            "bet_count": 0,
            "roi_pct": None,
        }

    if df.empty:
        return {
            "ok": True,
            "skipped": False,
            "reason": "no bets found; likely not enough point-in-time odds or filters too strict",
            "bankroll": bankroll,
            "fraction": fraction,
            "hours_before": hours_before,
            "allow_mock": allow_mock,
            "policy_mode": policy_mode,
            "bet_count": 0,
            "total_staked": 0.0,
            "total_profit": 0.0,
            "roi_pct": None,
        }

    total_staked = float(df["stake"].sum()) if "stake" in df.columns else 0.0
    total_profit = float(df["profit"].sum()) if "profit" in df.columns else 0.0
    roi_pct = (total_profit / total_staked * 100.0) if total_staked > 0 else None
    bet_count = int(len(df))
    win_rate = float(df["win"].mean() * 100.0) if "win" in df.columns and bet_count > 0 else None

    by_bet = {}
    if "bet" in df.columns:
        for bet_name, g in df.groupby("bet"):
            staked = float(g["stake"].sum()) if "stake" in g.columns else 0.0
            profit = float(g["profit"].sum()) if "profit" in g.columns else 0.0
            by_bet[str(bet_name)] = {
                "count": int(len(g)),
                "staked": staked,
                "profit": profit,
                "roi_pct": (profit / staked * 100.0) if staked > 0 else None,
                "win_rate_pct": float(g["win"].mean() * 100.0) if "win" in g.columns else None,
            }

    report = {
        "ok": True,
        "skipped": False,
        "bankroll": bankroll,
        "fraction": fraction,
        "hours_before": hours_before,
        "allow_mock": allow_mock,
        "policy_mode": policy_mode,
        "bet_count": bet_count,
        "total_staked": total_staked,
        "total_profit": total_profit,
        "roi_pct": roi_pct,
        "win_rate_pct": win_rate,
        "by_bet": by_bet,
    }

    logger.info(
        f"✅ Backtest report done | bets={bet_count} "
        f"profit={total_profit:.2f} roi={roi_pct}"
    )

    return report
