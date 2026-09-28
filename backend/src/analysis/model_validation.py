import pandas as pd
import numpy as np
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import accuracy_score, log_loss, brier_score_loss
from catboost import CatBoostClassifier
from sklearn.calibration import CalibratedClassifierCV
from src.db.database import SessionLocal
from src.db.models import League, OddsSnapshot
from src.analysis.ml_model import build_features_dataframe
from src.analysis.quant_math import remove_margin
from src.utils.logger import logger

RANDOM_SEED = 42

def calculate_ece(y_true, y_prob, n_bins=10):
    bins = np.linspace(0., 1., n_bins + 1)
    binids = np.digitize(y_prob, bins) - 1
    ece = 0.0
    for i in range(n_bins):
        bin_mask = (binids == i)
        if bin_mask.sum() > 0:
            bin_acc = y_true[bin_mask].mean()
            bin_conf = y_prob[bin_mask].mean()
            ece += (np.abs(bin_acc - bin_conf) * bin_mask.sum())
    return ece / len(y_prob)

def validate_model():
    logger.info("📊 ЗАПУСК ВАЛИДАЦИИ МОДЕЛИ (FULL REPORT VS MARKET)...")
    with SessionLocal() as db:
        df_final, _ = build_features_dataframe(db)
        leagues_dict = {l.id: l.name for l in db.query(League).all()}

        # Подтягиваем сырые кэфы для маркет-бейзлайна
        all_match_ids = df_final['match_id'].tolist() if df_final is not None else []
        market_odds = {}
        if all_match_ids:
            snaps = db.query(OddsSnapshot).filter(
                OddsSnapshot.match_id.in_(all_match_ids),
                OddsSnapshot.is_mock == False
            ).all()
            for s in snaps:
                # Оставляем последние доступные (простой бейзлайн)
                market_odds[s.match_id] = s.odds_data

    if df_final is None or len(df_final) < 200:
        logger.error("❌ Слишком мало данных для кросс-валидации (нужно минимум 200 матчей).")
        return

    df_final = df_final.sort_values('date').reset_index(drop=True)
    drop_cols = ['match_id', 'date', 'target', 'league_id', 'external_match_id', 'source']
    X = df_final.drop(columns=drop_cols, errors='ignore')
    y = df_final['target']

    tscv = TimeSeriesSplit(n_splits=5)

    all_results = []

    for train_index, test_index in tscv.split(X):
        X_train, X_test = X.iloc[train_index], X.iloc[test_index]
        y_train, y_test = y.iloc[train_index], y.iloc[test_index]

        base_model = CatBoostClassifier(
            iterations=300, depth=5, loss_function='MultiClass',
            random_seed=RANDOM_SEED, verbose=False, allow_writing_files=False
        )
        calibrated = CalibratedClassifierCV(estimator=base_model, method='sigmoid', cv=3)
        calibrated.fit(X_train, y_train)

        probs = calibrated.predict_proba(X_test)

        for i, idx in enumerate(test_index):
            match_id = df_final.loc[idx, 'match_id']
            league_id = df_final.loc[idx, 'league_id']
            true_y = y_test.iloc[i]

            # Поиск маркет-проб для бейзлайна
            m_prob_0, m_prob_1, m_prob_2 = None, None, None
            bk_odds = market_odds.get(match_id)
            if bk_odds:
                clean_probs = remove_margin(bk_odds)
                if clean_probs:
                    m_prob_2 = clean_probs['market_prob_h']
                    m_prob_1 = clean_probs['market_prob_x']
                    m_prob_0 = clean_probs['market_prob_a']

            all_results.append({
                'match_id': match_id,
                'league': leagues_dict.get(league_id, 'Unknown'),
                'y_true': true_y,
                'model_0': probs[i, 0], 'model_1': probs[i, 1], 'model_2': probs[i, 2],
                'market_0': m_prob_0, 'market_1': m_prob_1, 'market_2': m_prob_2
            })

    res_df = pd.DataFrame(all_results)

    y_test_0 = (res_df['y_true'] == 0).astype(int)
    y_test_1 = (res_df['y_true'] == 1).astype(int)
    y_test_2 = (res_df['y_true'] == 2).astype(int)

    # Метрики Модели
    brier_0 = brier_score_loss(y_test_0, res_df['model_0'])
    brier_1 = brier_score_loss(y_test_1, res_df['model_1'])
    brier_2 = brier_score_loss(y_test_2, res_df['model_2'])
    avg_model_brier = np.mean([brier_0, brier_1, brier_2])

    ece_0 = calculate_ece(y_test_0, res_df['model_0'])
    ece_1 = calculate_ece(y_test_1, res_df['model_1'])
    ece_2 = calculate_ece(y_test_2, res_df['model_2'])
    avg_model_ece = np.mean([ece_0, ece_1, ece_2])

    # Метрики Рынка (Бейзлайн)
    m_df = res_df.dropna(subset=['market_0', 'market_1', 'market_2'])
    if not m_df.empty:
        my_0 = (m_df['y_true'] == 0).astype(int)
        my_1 = (m_df['y_true'] == 1).astype(int)
        my_2 = (m_df['y_true'] == 2).astype(int)

        m_brier_0 = brier_score_loss(my_0, m_df['market_0'])
        m_brier_1 = brier_score_loss(my_1, m_df['market_1'])
        m_brier_2 = brier_score_loss(my_2, m_df['market_2'])
        avg_market_brier = np.mean([m_brier_0, m_brier_1, m_brier_2])
    else:
        avg_market_brier = "N/A"

    logger.info("-" * 40)
    logger.info("📈 ОТЧЕТ О КАЛИБРОВКЕ (Модель vs Рынок):")
    logger.info("-" * 40)
    logger.info(f"📏 BRIER SCORE (Идеально 0.0):")
    logger.info(f"   🤖 Модель: {avg_model_brier:.4f}")
    if avg_market_brier != "N/A":
        logger.info(f"   🏦 Рынок (Implied): {avg_market_brier:.4f}")
        edge_brier = avg_market_brier - avg_model_brier
        if edge_brier > 0:
            logger.info(f"   🔥 ВЫ БЬЕТЕ РЫНОК! Преимущество: +{edge_brier:.4f}")
        else:
            logger.info(f"   ⚠️ Рынок точнее на: {abs(edge_brier):.4f}")

    logger.info("📐 EXPECTED CALIBRATION ERROR (ECE):")
    logger.info(f"   П2: {ece_0:.4f} | Х: {ece_1:.4f} | П1: {ece_2:.4f}")
    logger.info(f"   Средний ECE: {avg_model_ece:.4f} ({(avg_model_ece*100):.2f}%)")

    logger.info("-" * 40)
    logger.info("🏆 МЕТРИКИ ПО ЛИГАМ:")
    for league, grp in res_df.groupby('league'):
        if len(grp) < 10: continue
        gy_0 = (grp['y_true'] == 0).astype(int)
        gy_1 = (grp['y_true'] == 1).astype(int)
        gy_2 = (grp['y_true'] == 2).astype(int)

        l_ece = np.mean([
            calculate_ece(gy_0, grp['model_0']),
            calculate_ece(gy_1, grp['model_1']),
            calculate_ece(gy_2, grp['model_2'])
        ])
        logger.info(f"   {league} -> ECE: {l_ece:.4f} (Матчей: {len(grp)})")
    logger.info("-" * 40)

if __name__ == "__main__":
    validate_model()