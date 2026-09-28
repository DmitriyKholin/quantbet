from __future__ import annotations

import math
from typing import Any

import numpy as np
from catboost import CatBoostClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import accuracy_score, log_loss
from sklearn.model_selection import TimeSeriesSplit

from src.analysis.ml_model import build_features_dataframe
from src.db.database import SessionLocal
from src.utils.logger import logger


RANDOM_SEED = 42


def _multiclass_brier(y_true: np.ndarray, proba: np.ndarray, classes: list[int]) -> float:
    class_to_idx = {int(c): i for i, c in enumerate(classes)}
    y_onehot = np.zeros_like(proba, dtype=float)

    for row_idx, y in enumerate(y_true):
        idx = class_to_idx.get(int(y))
        if idx is not None:
            y_onehot[row_idx, idx] = 1.0

    return float(np.mean(np.sum((proba - y_onehot) ** 2, axis=1)))


def _confidence_ece(y_true: np.ndarray, proba: np.ndarray, classes: list[int], n_bins: int = 10) -> float:
    """
    Multiclass confidence ECE:
    сравниваем confidence выбранного класса с фактической accuracy в bucket.
    """
    if len(y_true) == 0:
        return float("nan")

    classes_arr = np.array([int(c) for c in classes])
    pred_idx = np.argmax(proba, axis=1)
    pred_classes = classes_arr[pred_idx]
    confidences = np.max(proba, axis=1)
    correct = (pred_classes == y_true.astype(int)).astype(float)

    ece = 0.0
    bin_edges = np.linspace(0.0, 1.0, n_bins + 1)

    for i in range(n_bins):
        left = bin_edges[i]
        right = bin_edges[i + 1]

        if i == n_bins - 1:
            mask = (confidences >= left) & (confidences <= right)
        else:
            mask = (confidences >= left) & (confidences < right)

        if not np.any(mask):
            continue

        bucket_weight = float(np.mean(mask))
        bucket_acc = float(np.mean(correct[mask]))
        bucket_conf = float(np.mean(confidences[mask]))
        ece += bucket_weight * abs(bucket_acc - bucket_conf)

    return float(ece)


def _safe_float(value: Any):
    try:
        value = float(value)
        if not math.isfinite(value):
            return None
        return value
    except Exception:
        return None


def validate_model_report(
    n_splits: int = 5,
    min_samples: int = 300,
) -> dict:
    logger.info("🧪 Запуск time-series validation ML-модели...")

    with SessionLocal() as db:
        df_final, _ = build_features_dataframe(db)

    if df_final is None or len(df_final) < min_samples:
        n = 0 if df_final is None else len(df_final)
        return {
            "ok": False,
            "skipped": True,
            "reason": f"not enough samples: {n} < {min_samples}",
            "n_samples": n,
        }

    df_final = df_final.sort_values("date").reset_index(drop=True)

    drop_cols = ["match_id", "date", "target", "league_id", "external_match_id", "source"]
    X = df_final.drop(columns=drop_cols, errors="ignore")
    y = df_final["target"].astype(int)

    if len(X) < min_samples:
        return {
            "ok": False,
            "skipped": True,
            "reason": f"not enough usable samples: {len(X)} < {min_samples}",
            "n_samples": len(X),
        }

    feature_names = list(X.columns)
    tscv = TimeSeriesSplit(n_splits=n_splits)

    folds = []
    all_y_true = []
    all_proba = []
    all_pred = []

    for fold_idx, (train_index, test_index) in enumerate(tscv.split(X), start=1):
        X_train = X.iloc[train_index]
        X_test = X.iloc[test_index]
        y_train = y.iloc[train_index]
        y_test = y.iloc[test_index]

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
        pred = np.array(classes)[np.argmax(proba, axis=1)]

        y_true_np = y_test.to_numpy(dtype=int)

        fold_accuracy = float(accuracy_score(y_true_np, pred))
        fold_logloss = float(log_loss(y_true_np, proba, labels=classes))
        fold_brier = _multiclass_brier(y_true_np, proba, classes)
        fold_ece = _confidence_ece(y_true_np, proba, classes)

        folds.append({
            "fold": fold_idx,
            "train_size": int(len(train_index)),
            "test_size": int(len(test_index)),
            "accuracy": fold_accuracy,
            "log_loss": fold_logloss,
            "brier": fold_brier,
            "ece": fold_ece,
        })

        all_y_true.append(y_true_np)
        all_proba.append(proba)
        all_pred.append(pred)

        logger.info(
            f"FOLD {fold_idx} | "
            f"train={len(train_index)} test={len(test_index)} "
            f"acc={fold_accuracy:.4f} logloss={fold_logloss:.4f} "
            f"brier={fold_brier:.4f} ece={fold_ece:.4f}"
        )

    y_true_all = np.concatenate(all_y_true)
    proba_all = np.concatenate(all_proba)
    pred_all = np.concatenate(all_pred)

    classes = [0, 1, 2]

    accuracy = float(accuracy_score(y_true_all, pred_all))
    ll = float(log_loss(y_true_all, proba_all, labels=classes))
    brier = _multiclass_brier(y_true_all, proba_all, classes)
    ece = _confidence_ece(y_true_all, proba_all, classes)

    validation = {
        "accuracy": accuracy,
        "log_loss": ll,
        "brier": brier,
        "ece_avg": ece,

        # Пока market comparison не считаем здесь.
        # Ключ оставляем, чтобы quality_gate не падал.
        "brier_edge_vs_market": None,
    }

    report = {
        "ok": True,
        "skipped": False,
        "n_samples": int(len(df_final)),
        "n_validated_samples": int(len(y_true_all)),
        "n_splits": int(n_splits),
        "features": feature_names,
        "validation": validation,
        "folds": folds,
    }

    logger.info(
        f"✅ Validation done | "
        f"n={len(y_true_all)} acc={accuracy:.4f} "
        f"logloss={ll:.4f} brier={brier:.4f} ece={ece:.4f}"
    )

    return report
