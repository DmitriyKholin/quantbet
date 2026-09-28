import pandas as pd
import numpy as np
from catboost import CatBoostClassifier
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import accuracy_score, log_loss
from src.db.database import SessionLocal
from src.analysis.ml_model import build_features_dataframe

def run_walk_forward_backtest():
    print("⏳ Загрузка данных из БД...")
    with SessionLocal() as db:
        df_final, df_raw = build_features_dataframe(db)

    if df_final is None or len(df_final) < 200:
        print(f"❌ Слишком мало данных для теста (найдено {len(df_final) if df_final is not None else 0}). Нужно > 200.")
        return

    print(f"📈 Всего матчей для анализа: {len(df_final)}")

    drop_cols = ['match_id', 'date', 'target', 'league_id']
    X = df_final.drop(columns=drop_cols, errors='ignore')
    y = df_final['target']

    tscv = TimeSeriesSplit(n_splits=5)
    fold = 1
    accuracies = []
    log_losses = []

    for train_index, test_index in tscv.split(X):
        X_train, X_test = X.iloc[train_index], X.iloc[test_index]
        y_train, y_test = y.iloc[train_index], y.iloc[test_index]

        model = CatBoostClassifier(
            iterations=300,
            learning_rate=0.03,
            depth=6,
            loss_function='MultiClass',
            verbose=False,
            allow_writing_files=False
        )
        model.fit(X_train, y_train)

        preds = model.predict(X_test)
        probs = model.predict_proba(X_test)

        acc = accuracy_score(y_test, preds)
        ll = log_loss(y_test, probs)
        accuracies.append(acc)
        log_losses.append(ll)

        print(f"FOLD {fold} | Accuracy: {acc*100:.2f}% | Log Loss: {ll:.4f}")
        fold += 1

    print("-" * 30)
    print(f"ИТОГ | Средняя точность: {np.mean(accuracies)*100:.2f}% | Средний Log Loss: {np.mean(log_losses):.4f}")

if __name__ == "__main__":
    run_walk_forward_backtest()