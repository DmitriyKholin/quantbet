import json
import joblib
from datetime import datetime, timezone
from catboost import CatBoostClassifier
from sklearn.calibration import CalibratedClassifierCV
from src.db.database import SessionLocal
from src.analysis.ml_model import build_features_dataframe, MODELS_DIR
from src.utils.logger import logger
# Фиксируем seed для 100% воспроизводимости результатов
RANDOM_SEED = 42
def train_and_save_model():
    logger.info("🚀 Запуск пайплайна обучения ML-модели...")
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        df_final, _ = build_features_dataframe(db)
    if df_final is None or len(df_final) < 100:
        logger.error(f"❌ Недостаточно данных для обучения (найдено {len(df_final) if df_final is not None else 0}).")
        return
    logger.info(f"Подготовка к обучению на {len(df_final)} матчах...")
    drop_cols = ['match_id', 'date', 'target', 'league_id', 'external_match_id', 'source']
    X = df_final.drop(columns=drop_cols, errors='ignore')
    y = df_final['target']
    feature_names = list(X.columns)
    logger.info(f"Используемые признаки ({len(feature_names)}): {feature_names}")
    base_model = CatBoostClassifier(
        iterations=500,
        learning_rate=0.03,
        depth=6,
        loss_function='MultiClass',
        random_seed=RANDOM_SEED,
        verbose=False,
        allow_writing_files=False
    )
    logger.info("Запуск калибровки (Sigmoid CV=3)...")
    calibrated_model = CalibratedClassifierCV(estimator=base_model, method='sigmoid', cv=3)
    calibrated_model.fit(X, y)

    calibrator_path = MODELS_DIR / "calibrator.pkl"
    joblib.dump(calibrated_model, calibrator_path)
    metadata = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "model_type": "CatBoost + CalibratedClassifierCV(sigmoid)",
        "n_samples": len(X),
        "features": feature_names,
        "target_mapping": {"0": "Away Win", "1": "Draw", "2": "Home Win"},
        "random_seed": RANDOM_SEED,
        "cv_folds": 3
    }
    meta_path = MODELS_DIR / "calibrator_meta.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=4, ensure_ascii=False)
    logger.info(f"✅ Модель сохранена: {calibrator_path}")
    logger.info(f"✅ Метаданные сохранены: {meta_path}")
if __name__ == "__main__":
    train_and_save_model()
