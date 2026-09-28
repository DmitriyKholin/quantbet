import json
import os
import time
import pandas as pd

from src.analysis.poisson_calc import calculate_point_in_time_poisson
from src.utils.logger import logger


CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "config",
    "blend_weights.json"
)


def load_league_weights():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"⚠️ Не удалось загрузить blend_weights.json, используем дефолтные: {e}")
        return {
            "default": {"ML": 0.70, "POISSON": 0.30},
            "PL": {"ML": 0.60, "POISSON": 0.40},
            "CL": {"ML": 0.90, "POISSON": 0.10}
        }


LEAGUE_WEIGHTS = load_league_weights()
LAST_LOAD_TIME = time.time()


def get_match_probabilities(
    match_info: dict,
    features_df: pd.DataFrame,
    df_raw: pd.DataFrame,
    ml_model
) -> dict:
    global LEAGUE_WEIGHTS, LAST_LOAD_TIME

    if time.time() - LAST_LOAD_TIME > 300:
        LEAGUE_WEIGHTS = load_league_weights()
        LAST_LOAD_TIME = time.time()

    league_code = match_info.get("league_code", "default")
    weights = LEAGUE_WEIGHTS.get(league_code, LEAGUE_WEIGHTS["default"])

    weight_ml = weights["ML"]
    weight_poisson = weights["POISSON"]

    ml_probs = ml_model.predict_proba(features_df)[0]

    # 0 = П2, 1 = X, 2 = П1
    ml_p2, ml_px, ml_p1 = ml_probs[0], ml_probs[1], ml_probs[2]

    pois_p1, pois_px, pois_p2, h_g_exp, a_g_exp, score_matrix = calculate_point_in_time_poisson(
        df_raw,
        league_code,
        match_info["home_team_id"],
        match_info["away_team_id"],
        match_info["date"]
    )

    final_p1 = (ml_p1 * weight_ml) + (pois_p1 * weight_poisson)
    final_px = (ml_px * weight_ml) + (pois_px * weight_poisson)
    final_p2 = (ml_p2 * weight_ml) + (pois_p2 * weight_poisson)

    total = final_p1 + final_px + final_p2
    if total > 0:
        final_p1 /= total
        final_px /= total
        final_p2 /= total

    btts_yes = sum(score_matrix[i][j] for i in range(1, 6) for j in range(1, 6))
    over_25 = sum(score_matrix[i][j] for i in range(6) for j in range(6) if i + j > 2)

    return {
        "prob_1": final_p1 * 100,
        "prob_x": final_px * 100,
        "prob_2": final_p2 * 100,
        "home_xg": h_g_exp,
        "away_xg": a_g_exp,
        "score_matrix": score_matrix,
        "btts_yes": btts_yes * 100,
        "over_25": over_25 * 100,
        "blend_weights": weights
    }
