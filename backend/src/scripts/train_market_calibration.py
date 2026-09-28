from __future__ import annotations

import json
import pickle
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sklearn.isotonic import IsotonicRegression

from src.db.database import SessionLocal
from src.db.models import BetDecision, Match, League
from src.utils.logger import logger

MODELS_DIR = Path(__file__).resolve().parents[2] / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

CALIBRATORS_PATH = MODELS_DIR / "market_calibrators.pkl"
META_PATH = MODELS_DIR / "market_calibrators_meta.json"

MIN_SAMPLES_PER_GROUP = 25
MIN_POSITIVES_PER_GROUP = 3
MIN_NEGATIVES_PER_GROUP = 3


def _norm(value: str | None) -> str:
    if value is None:
        return ""
    return str(value).strip().lower()


def _fit_isotonic(df: pd.DataFrame, key: str) -> IsotonicRegression | None:
    n = len(df)
    positives = int(df["result_hit"].sum())
    negatives = int(n - positives)

    if n < MIN_SAMPLES_PER_GROUP:
        logger.info(f"ℹ️ Skip {key}: мало данных ({n} < {MIN_SAMPLES_PER_GROUP})")
        return None

    if positives < MIN_POSITIVES_PER_GROUP:
        logger.info(f"ℹ️ Skip {key}: мало positive outcomes ({positives} < {MIN_POSITIVES_PER_GROUP})")
        return None

    if negatives < MIN_NEGATIVES_PER_GROUP:
        logger.info(f"ℹ️ Skip {key}: мало negative outcomes ({negatives} < {MIN_NEGATIVES_PER_GROUP})")
        return None

    try:
        iso = IsotonicRegression(out_of_bounds="clip")
        iso.fit(df["raw_model_prob"].astype(float), df["result_hit"].astype(float))
        logger.info(
            f"✅ Fit {key}: samples={n}, positives={positives}, negatives={negatives}"
        )
        return iso
    except Exception as e:
        logger.warning(f"⚠️ Не удалось обучить {key}: {e}")
        return None


def _load_training_df() -> pd.DataFrame:
    with SessionLocal() as db:
        rows = (
            db.query(
                BetDecision.id,
                BetDecision.raw_model_prob,
                BetDecision.result_hit,
                BetDecision.market_type,
                BetDecision.selection_name,
                League.code.label("league_code"),
            )
            .join(Match, Match.id == BetDecision.match_id)
            .join(League, League.id == Match.league_id)
            .filter(BetDecision.status == "settled")
            .filter(BetDecision.raw_model_prob.isnot(None))
            .filter(BetDecision.result_hit.isnot(None))
            .all()
        )

    data = [
        {
            "id": r.id,
            "raw_model_prob": float(r.raw_model_prob),
            "result_hit": int(r.result_hit),
            "market_type": r.market_type,
            "selection_name": r.selection_name,
            "league_code": r.league_code,
        }
        for r in rows
    ]

    return pd.DataFrame(data)


def train_market_calibration() -> None:
    logger.info("🚀 Запуск обучения market calibration...")

    df = _load_training_df()

    if df.empty:
        logger.warning("⚠️ Нет settled-истории для обучения market calibration.")
        return

    df["market_type_norm"] = df["market_type"].map(_norm)
    df["selection_name_norm"] = df["selection_name"].map(_norm)
    df["league_code_norm"] = df["league_code"].map(_norm)

    calibrators: dict[str, IsotonicRegression] = {}
    stats: dict[str, dict] = {}

    # 1) league::market::selection::league
    grouped_league = df[
        (df["market_type_norm"] != "") &
        (df["selection_name_norm"] != "") &
        (df["league_code_norm"] != "")
    ].groupby(["market_type_norm", "selection_name_norm", "league_code_norm"])

    for (market_type, selection_name, league_code), g in grouped_league:
        key = f"league::{market_type}::{selection_name}::{league_code}"
        model = _fit_isotonic(g, key)
        if model is not None:
            calibrators[key] = model
            stats[key] = {
                "level": "league",
                "market_type": market_type,
                "selection_name": selection_name,
                "league_code": league_code,
                "samples": int(len(g)),
                "positives": int(g["result_hit"].sum()),
                "negatives": int(len(g) - g["result_hit"].sum()),
            }

    # 2) global_selection::market::selection
    grouped_selection = df[
        (df["market_type_norm"] != "") &
        (df["selection_name_norm"] != "")
    ].groupby(["market_type_norm", "selection_name_norm"])

    for (market_type, selection_name), g in grouped_selection:
        key = f"global_selection::{market_type}::{selection_name}"
        model = _fit_isotonic(g, key)
        if model is not None:
            calibrators[key] = model
            stats[key] = {
                "level": "global_selection",
                "market_type": market_type,
                "selection_name": selection_name,
                "samples": int(len(g)),
                "positives": int(g["result_hit"].sum()),
                "negatives": int(len(g) - g["result_hit"].sum()),
            }

    # 3) global_market::market
    grouped_market = df[
        (df["market_type_norm"] != "")
    ].groupby(["market_type_norm"])

    for market_type, g in grouped_market:
        market_value = market_type[0] if isinstance(market_type, tuple) else market_type
        key = f"global_market::{market_value}"
        model = _fit_isotonic(g, key)
        if model is not None:
            calibrators[key] = model
            stats[key] = {
                "level": "global_market",
                "market_type": market_value,
                "samples": int(len(g)),
                "positives": int(g["result_hit"].sum()),
                "negatives": int(len(g) - g["result_hit"].sum()),
            }

    # 4) global
    global_model = _fit_isotonic(df, "global")
    if global_model is not None:
        calibrators["global"] = global_model
        stats["global"] = {
            "level": "global",
            "samples": int(len(df)),
            "positives": int(df["result_hit"].sum()),
            "negatives": int(len(df) - df["result_hit"].sum()),
        }

    if not calibrators:
        logger.warning("⚠️ Не удалось обучить ни одного market calibrator.")
        return

    with open(CALIBRATORS_PATH, "wb") as f:
        pickle.dump(calibrators, f)

    meta = {
        "version": datetime.now(timezone.utc).isoformat(),
        "min_samples_per_group": MIN_SAMPLES_PER_GROUP,
        "min_positives_per_group": MIN_POSITIVES_PER_GROUP,
        "min_negatives_per_group": MIN_NEGATIVES_PER_GROUP,
        "calibrator_count": len(calibrators),
        "keys": sorted(calibrators.keys()),
        "stats": stats,
    }

    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    logger.info(
        f"✅ Обучение завершено. Сохранено calibrators: {len(calibrators)} "
        f"-> {CALIBRATORS_PATH}"
    )

def train_and_save_market_calibration() -> None:
    train_market_calibration()


if __name__ == "__main__":
    train_market_calibration()
