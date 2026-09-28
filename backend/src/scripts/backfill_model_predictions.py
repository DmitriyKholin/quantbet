from __future__ import annotations

import argparse
import json
import math
from datetime import timedelta
from typing import Any

import numpy as np
from catboost import CatBoostClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import TimeSeriesSplit
from sqlalchemy import text

from src.analysis.ml_model import build_features_dataframe
from src.db.database import SessionLocal
from src.utils.logger import logger
from src.utils.time_utils import ensure_utc


RANDOM_SEED = 42

TARGET_TO_OUTCOME = {
    0: "AWAY_WIN",
    1: "DRAW",
    2: "HOME_WIN",
}


def _safe_json_value(value: Any):
    if value is None:
        return None

    try:
        if hasattr(value, "item"):
            value = value.item()
    except Exception:
        pass

    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return value

    if isinstance(value, (int, str, bool)):
        return value

    try:
        if math.isnan(value):
            return None
    except Exception:
        pass

    return str(value)


def _prob_for_class(classes: list[int], proba_row: np.ndarray, klass: int) -> float:
    try:
        idx = classes.index(int(klass))
        return float(proba_row[idx])
    except ValueError:
        return 0.0


def _normalize_probs(p_home: float, p_draw: float, p_away: float) -> tuple[float, float, float]:
    total = p_home + p_draw + p_away
    if total <= 0:
        return 1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0

    return p_home / total, p_draw / total, p_away / total


def backfill_model_predictions(
    source: str = "timeseries_backtest",
    n_splits: int = 5,
    hours_before: int = 12,
    delete_existing: bool = False,
    min_samples: int = 300,
) -> dict:
    logger.info(
        f"🚀 Backfill model_predictions started | "
        f"source={source}, n_splits={n_splits}, hours_before={hours_before}, "
        f"delete_existing={delete_existing}"
    )

    with SessionLocal() as db:
        if delete_existing:
            deleted = db.execute(
                text("DELETE FROM model_predictions WHERE source = :source"),
                {"source": source},
            ).rowcount
            db.commit()
            logger.info(f"🧹 Deleted existing predictions for source={source}: {deleted}")

        df_final, _ = build_features_dataframe(db)

        if df_final is None or len(df_final) < min_samples:
            n = 0 if df_final is None else len(df_final)
            raise RuntimeError(f"Not enough samples for backfill: {n} < {min_samples}")

        df_final = df_final.sort_values("date").reset_index(drop=True)

        drop_cols = ["match_id", "date", "target", "league_id", "external_match_id", "source"]
        X = df_final.drop(columns=drop_cols, errors="ignore")
        y = df_final["target"].astype(int)

        feature_names = list(X.columns)
        tscv = TimeSeriesSplit(n_splits=n_splits)

        total_inserted = 0
        fold_reports = []

        for fold_idx, (train_index, test_index) in enumerate(tscv.split(X), start=1):
            X_train = X.iloc[train_index]
            X_test = X.iloc[test_index]
            y_train = y.iloc[train_index]

            test_meta = df_final.iloc[test_index].copy()

            logger.info(
                f"🧠 Fold {fold_idx}: train={len(train_index)}, test={len(test_index)}"
            )

            base_model = CatBoostClassifier(
                iterations=300,
                learning_rate=0.03,
                depth=6,
                loss_function="MultiClass",
                random_seed=RANDOM_SEED,
                verbose=False,
                allow_writing_files=False,
            )

            model = CalibratedClassifierCV(estimator=base_model, method="sigmoid", cv=3)
            model.fit(X_train, y_train)

            proba = model.predict_proba(X_test)
            classes = [int(c) for c in model.classes_]

            batch = []

            for i, (_, meta_row) in enumerate(test_meta.iterrows()):
                match_id = int(meta_row["match_id"])
                kickoff = ensure_utc(meta_row["date"])
                created_at = kickoff - timedelta(hours=hours_before)

                p_away = _prob_for_class(classes, proba[i], 0)
                p_draw = _prob_for_class(classes, proba[i], 1)
                p_home = _prob_for_class(classes, proba[i], 2)
                p_home, p_draw, p_away = _normalize_probs(p_home, p_draw, p_away)

                probs_map = {
                    "HOME_WIN": p_home,
                    "DRAW": p_draw,
                    "AWAY_WIN": p_away,
                }

                predicted_outcome = max(probs_map, key=probs_map.get)
                confidence = float(probs_map[predicted_outcome])

                feature_payload = {
                    name: _safe_json_value(X_test.iloc[i][name])
                    for name in feature_names
                }

                meta_payload = {
                    "fold": fold_idx,
                    "train_size": int(len(train_index)),
                    "test_size": int(len(test_index)),
                    "hours_before": int(hours_before),
                    "target": int(meta_row["target"]),
                    "target_outcome": TARGET_TO_OUTCOME.get(int(meta_row["target"])),
                    "classes": classes,
                    "method": "TimeSeriesSplit",
                    "note": "historical out-of-sample prediction generated by backfill",
                }

                batch.append({
                    "match_id": match_id,
                    "home_win_prob": float(p_home),
                    "draw_prob": float(p_draw),
                    "away_win_prob": float(p_away),
                    "predicted_outcome": predicted_outcome,
                    "confidence": confidence,
                    "model_name": "catboost_calibrated_timeseries",
                    "model_version": f"timeseries_backtest_f{fold_idx}_seed{RANDOM_SEED}",
                    "source": source,
                    "features": json.dumps(feature_payload, ensure_ascii=False),
                    "meta_data": json.dumps(meta_payload, ensure_ascii=False),
                    "created_at": created_at,
                })

            if batch:
                db.execute(
                    text("""
                        INSERT INTO model_predictions (
                            match_id,
                            home_win_prob,
                            draw_prob,
                            away_win_prob,
                            predicted_outcome,
                            confidence,
                            model_name,
                            model_version,
                            source,
                            features,
                            meta_data,
                            created_at
                        )
                        VALUES (
                            :match_id,
                            :home_win_prob,
                            :draw_prob,
                            :away_win_prob,
                            :predicted_outcome,
                            :confidence,
                            :model_name,
                            :model_version,
                            :source,
                            CAST(:features AS jsonb),
                            CAST(:meta_data AS jsonb),
                            :created_at
                        )
                    """),
                    batch,
                )
                db.commit()

            total_inserted += len(batch)
            fold_reports.append({
                "fold": fold_idx,
                "train_size": int(len(train_index)),
                "test_size": int(len(test_index)),
                "inserted": int(len(batch)),
            })

            logger.info(f"✅ Fold {fold_idx}: inserted={len(batch)}")

        result = {
            "ok": True,
            "source": source,
            "n_splits": n_splits,
            "hours_before": hours_before,
            "total_inserted": total_inserted,
            "folds": fold_reports,
        }

        logger.info(f"✅ Backfill completed: {result}")
        return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="timeseries_backtest")
    parser.add_argument("--n-splits", type=int, default=5)
    parser.add_argument("--hours-before", type=int, default=12)
    parser.add_argument("--delete-existing", action="store_true")
    args = parser.parse_args()

    result = backfill_model_predictions(
        source=args.source,
        n_splits=args.n_splits,
        hours_before=args.hours_before,
        delete_existing=args.delete_existing,
    )

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
