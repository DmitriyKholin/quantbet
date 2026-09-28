import math
from datetime import timedelta

import pandas as pd
from catboost import CatBoostClassifier
from sklearn.calibration import CalibratedClassifierCV

from src.analysis.ml_model import build_features_dataframe
from src.db.database import SessionLocal
from src.db.models import BetDecision, League, OddsSnapshot
from src.services.decision_service import get_value_bets
from src.services.prediction_service import get_match_probabilities
from src.utils.logger import logger
from src.utils.time_utils import ensure_utc


def _safe_float(value, default: float = 0.0) -> float:
    try:
        result = float(value)
        if not math.isfinite(result):
            return default
        return result
    except Exception:
        return default


def get_pit_odds(db, match_id, kickoff_time, hours_before=12, allow_mock=False):
    """
    Point-in-time odds.
    Берём только снапшоты, которые существовали не позднее cutoff.
    Если таких нет — пропускаем матч, чтобы не было lookahead bias.
    """
    kickoff_utc = ensure_utc(kickoff_time)
    cutoff = kickoff_utc - timedelta(hours=hours_before)

    query = db.query(OddsSnapshot).filter(OddsSnapshot.match_id == int(match_id))
    if not allow_mock:
        query = query.filter(OddsSnapshot.is_mock == False)

    snaps = query.all()
    if not snaps:
        return None

    valid_snaps = [
        s for s in snaps
        if ensure_utc(s.created_at) and ensure_utc(s.created_at) <= cutoff
    ]

    if not valid_snaps:
        return None

    valid_snaps.sort(key=lambda s: ensure_utc(s.created_at), reverse=True)
    return valid_snaps[0].odds_data


def _is_bet_won(bet_type: str, home_score: int, away_score: int) -> bool:
    total_goals = int(home_score) + int(away_score)

    if bet_type == "П1":
        return home_score > away_score
    if bet_type == "X":
        return home_score == away_score
    if bet_type == "П2":
        return home_score < away_score
    if bet_type == "1X":
        return home_score >= away_score
    if bet_type == "X2":
        return home_score <= away_score
    if bet_type == "12":
        return home_score != away_score
    if bet_type == "ТБ 2.5":
        return total_goals > 2.5
    if bet_type == "ТМ 2.5":
        return total_goals < 2.5

    return False


def _quality_confidence_score(bet: dict, uncertainty_score: float | None = None) -> float:
    """
    Не путать с вероятностью исхода.
    Это технический score для bucket-аналитики:
    edge + дистанция от рынка + штраф за высокий odd + uncertainty.
    """
    edge = _safe_float(bet.get("edge"), 0.0)
    final_prob = _safe_float(bet.get("final_prob"), 0.0)
    market_prob = _safe_float(bet.get("market_prob"), 0.0)
    odd = _safe_float(bet.get("available_odd"), 0.0)
    uncertainty = 0.5 if uncertainty_score is None else _safe_float(uncertainty_score, 0.5)

    edge_component = min(max(edge / 0.12, 0.0), 1.0) * 0.45
    divergence_component = min(max((final_prob - market_prob) / 0.12, 0.0), 1.0) * 0.25
    uncertainty_component = max(0.0, min(1.0, 1.0 - uncertainty)) * 0.20
    odd_penalty = min(max((odd - 3.5) / 4.0, 0.0), 1.0) * 0.15

    score = 0.15 + edge_component + divergence_component + uncertainty_component - odd_penalty
    return round(max(0.0, min(1.0, score)), 4)


def run_historical_backtest(
    bankroll=100000,
    fraction=0.2,
    hours_before=12,
    allow_mock=False,
    policy_mode: str = "capped_pricing",
):
    valid_modes = ["capped_pricing", "raw_pricing"]
    if policy_mode not in valid_modes:
        raise ValueError(f"Unknown policy_mode: '{policy_mode}'. Supported modes: {valid_modes}")

    logger.info(
        f"🚀 ЗАПУСК БЭКТЕСТА "
        f"(Cutoff: {hours_before}ч, Mock: {allow_mock}, Mode: {policy_mode})..."
    )

    with SessionLocal() as db:
        leagues_code_dict = {l.id: l.code for l in db.query(League).all()}

        df_final, df_raw = build_features_dataframe(db)
        if df_final is None or len(df_final) < 150:
            logger.error("❌ Недостаточно данных для обучения.")
            return None

        settled_meta_rows = db.query(
            BetDecision.match_id,
            BetDecision.bet_type,
            BetDecision.llm_uncertainty,
            BetDecision.clv_pct,
        ).filter(BetDecision.status == "settled").all()

        settled_meta_map = {
            (int(row.match_id), str(row.bet_type)): {
                "uncertainty_score": float(row.llm_uncertainty) if row.llm_uncertainty is not None else None,
                "clv_pct": float(row.clv_pct) * 100 if row.clv_pct is not None else None,
            }
            for row in settled_meta_rows
        }

        df_final = df_final.sort_values("date").reset_index(drop=True)
        history = []
        current_bank = float(bankroll)

        train_idx = int(len(df_final) * 0.6)
        train_df = df_final.iloc[:train_idx]
        test_df = df_final.iloc[train_idx:]

        drop_cols = ["match_id", "date", "target", "league_id", "external_match_id", "source"]
        X_train = train_df.drop(columns=drop_cols, errors="ignore")
        y_train = train_df["target"]

        logger.info("🧠 Обучение модели на исторических данных...")
        model = CatBoostClassifier(
            iterations=300,
            depth=5,
            learning_rate=0.04,
            loss_function="MultiClass",
            verbose=False,
            allow_writing_files=False,
            random_seed=42,
        )
        calibrated = CalibratedClassifierCV(estimator=model, method="sigmoid", cv=3)
        calibrated.fit(X_train, y_train)

        logger.info("⏳ Симуляция ставок...")

        skipped_no_pit_odds = 0
        simulated_matches = 0

        for _, row in test_df.iterrows():
            kickoff_time = ensure_utc(row["date"])
            decision_time = kickoff_time - timedelta(hours=hours_before)

            bk_odds = get_pit_odds(
                db,
                row["match_id"],
                kickoff_time,
                hours_before=hours_before,
                allow_mock=allow_mock,
            )

            if not bk_odds:
                skipped_no_pit_odds += 1
                continue

            X_test = row.drop(labels=drop_cols, errors="ignore").to_frame().T
            raw_rows = df_raw[df_raw["match_id"] == row["match_id"]]
            if raw_rows.empty:
                continue

            raw_match = raw_rows.iloc[0]
            home_score = int(raw_match["home_score"])
            away_score = int(raw_match["away_score"])

            match_info = {
                "league_id": raw_match["league_id"],
                "league_code": leagues_code_dict.get(raw_match["league_id"], "default"),
                "home_team_id": raw_match["home_team_id"],
                "away_team_id": raw_match["away_team_id"],
                "date": raw_match["date"],
            }

            pred_data = get_match_probabilities(match_info, X_test, df_raw, calibrated)

            match_data = {
                "match_id": int(row["match_id"]),
                "match_name": f"Match {row['match_id']} (Backtest)",
                "match_date": kickoff_time,
                "league_code": match_info["league_code"],
                "prob_1": pred_data["prob_1"],
                "prob_x": pred_data["prob_x"],
                "prob_2": pred_data["prob_2"],
                "home_xg": pred_data.get("home_xg"),
                "away_xg": pred_data.get("away_xg"),
                "btts_yes": pred_data.get("btts_yes"),
                "over_25": pred_data.get("over_25"),
                "blend_weights": pred_data.get("blend_weights"),
                "bk_odds": bk_odds,
            }

            found_bets = get_value_bets(match_data, decision_time, min_edge_pct=2.0)
            simulated_matches += 1

            for bet in found_bets:
                raw_stake_pct = _safe_float(bet["base_kelly_stake"]) * float(fraction)

                if policy_mode == "capped_pricing":
                    max_stake_per_bet_pct = 0.05
                    stake_pct = min(raw_stake_pct, max_stake_per_bet_pct)
                else:
                    stake_pct = raw_stake_pct

                stake_money = current_bank * stake_pct
                if stake_money < 50:
                    continue

                win = _is_bet_won(bet["bet_type"], home_score, away_score)
                profit = (stake_money * (_safe_float(bet["available_odd"]) - 1.0)) if win else -stake_money
                current_bank += profit

                meta = settled_meta_map.get((int(row["match_id"]), str(bet["bet_type"])), {})
                uncertainty = meta.get("uncertainty_score")

                history.append({
                    "date": kickoff_time,
                    "bet": bet["bet_type"],
                    "odd": round(_safe_float(bet["available_odd"]), 3),
                    "prob": round(_safe_float(bet["final_prob"]) * 100, 1),
                    "edge": round(_safe_float(bet["edge"]) * 100, 2),
                    "stake": round(stake_money, 2),
                    "profit": round(profit, 2),
                    "bank": round(current_bank, 2),
                    "win": bool(win),
                    "confidence_score": _quality_confidence_score(bet, uncertainty),
                    "uncertainty_score": uncertainty,
                    "clv_pct": meta.get("clv_pct"),
                })

        logger.info(
            f"ℹ️ Backtest coverage: simulated_matches={simulated_matches}, "
            f"skipped_no_pit_odds={skipped_no_pit_odds}, bets={len(history)}"
        )

    res_df = pd.DataFrame(history)
    if res_df.empty:
        logger.warning("📉 Бэктест не нашел ставок. Возможно, нет point-in-time odds.")
        return res_df

    total_staked = res_df["stake"].sum()
    total_profit = res_df["profit"].sum()
    roi = (total_profit / total_staked * 100) if total_staked > 0 else 0

    logger.info(
        f"✅ Бэктест: Ставок {len(history)} | "
        f"ROI: {roi:.2f}% | Прибыль: {total_profit:.0f} RUB"
    )

    return res_df
