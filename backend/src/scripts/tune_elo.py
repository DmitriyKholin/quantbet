"""
Тюнинг Elo: перебор (K, K_cup, HOME_ADV) по сетке.
Зеркало гейта (model_validation): TimeSeriesSplit(5) + CatBoost(300,5,seed42) + CalibratedCV(sigmoid,cv3).
НЕ трогает прод calibrator.pkl. В конце ВОССТАНАВЛИВАЕТ match_elo под прод-конфиг.

Запуск:
  docker compose exec -T api python -m src.scripts.tune_elo
"""
import numpy as np
from sqlalchemy import text
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import brier_score_loss
from catboost import CatBoostClassifier
from sklearn.calibration import CalibratedClassifierCV

from src.db.database import SessionLocal
from src.analysis.ml_model import build_features_dataframe
from src.utils.logger import logger

CUP_CODES = {"WC", "CL", "EC"}
START_RATING = 1500.0
RANDOM_SEED = 42
DROP_COLS = ['match_id', 'date', 'target', 'league_id', 'external_match_id', 'source']

# Прод-конфиг (восстановим в конце)
PROD_K, PROD_KCUP, PROD_HADV = 20.0, 30.0, 70.0

# Сетка перебора
GRID_K = [16, 20, 24, 30]
GRID_HADV = [50, 70, 90, 110]
GRID_KCUP = [30, 40]


def _load_matches(db):
    return db.execute(text("""
        SELECT m.id, m.home_team_id, m.away_team_id,
               m.home_score, m.away_score, l.code
        FROM matches m
        JOIN leagues l ON l.id = m.league_id
        WHERE m.status = 'FINISHED'
          AND m.home_score IS NOT NULL
          AND m.away_score IS NOT NULL
        ORDER BY m.date ASC, m.id ASC
    """)).fetchall()


def _compute_elo_rows(matches, k_base, k_cup, home_adv):
    """Возвращает список (match_id, home_before, away_before) — point-in-time."""
    ratings = {}
    rows = []
    for r in matches:
        mid, home_id, away_id, hs, as_, code = r
        r_home = ratings.get(home_id, START_RATING)
        r_away = ratings.get(away_id, START_RATING)
        rows.append((mid, r_home, r_away))  # before, без утечки
        k = k_cup if code in CUP_CODES else k_base
        exp_home = 1.0 / (1.0 + 10 ** ((r_away - (r_home + home_adv)) / 400.0))
        actual = 1.0 if hs > as_ else (0.0 if hs < as_ else 0.5)
        delta = k * (actual - exp_home)
        ratings[home_id] = r_home + delta
        ratings[away_id] = r_away - delta
    return rows


def _write_match_elo(db, rows):
    db.execute(text("TRUNCATE TABLE match_elo"))
    db.execute(
        text("INSERT INTO match_elo (match_id, home_elo_before, away_elo_before) "
             "VALUES (:mid, :h, :a)"),
        [{"mid": m, "h": h, "a": a} for (m, h, a) in rows]
    )
    db.commit()


def _walk_forward_brier():
    """Точное зеркало model_validation: строит фичи, TimeSeriesSplit(5), avg Brier по 3 классам."""
    with SessionLocal() as db:
        df_final, _ = build_features_dataframe(db)
    if df_final is None or len(df_final) < 200:
        return None
    df_final = df_final.sort_values('date').reset_index(drop=True)
    X = df_final.drop(columns=DROP_COLS, errors='ignore')
    y = df_final['target']

    tscv = TimeSeriesSplit(n_splits=5)
    all_p0, all_p1, all_p2, all_y = [], [], [], []
    for tr, te in tscv.split(X):
        base = CatBoostClassifier(iterations=300, depth=5, loss_function='MultiClass',
                                  random_seed=RANDOM_SEED, verbose=False, allow_writing_files=False)
        cal = CalibratedClassifierCV(estimator=base, method='sigmoid', cv=3)
        cal.fit(X.iloc[tr], y.iloc[tr])
        p = cal.predict_proba(X.iloc[te])
        all_p0.extend(p[:, 0]); all_p1.extend(p[:, 1]); all_p2.extend(p[:, 2])
        all_y.extend(y.iloc[te].tolist())

    ay = np.array(all_y)
    b0 = brier_score_loss((ay == 0).astype(int), all_p0)
    b1 = brier_score_loss((ay == 1).astype(int), all_p1)
    b2 = brier_score_loss((ay == 2).astype(int), all_p2)
    return float(np.mean([b0, b1, b2]))


def main():
    with SessionLocal() as db:
        matches = _load_matches(db)
    logger.info(f"tune_elo: {len(matches)} матчей | сетка K={GRID_K} HADV={GRID_HADV} KCUP={GRID_KCUP}")

    results = []
    total = len(GRID_K) * len(GRID_HADV) * len(GRID_KCUP)
    n = 0
    for kcup in GRID_KCUP:
        for k in GRID_K:
            for hadv in GRID_HADV:
                n += 1
                rows = _compute_elo_rows(matches, k, kcup, hadv)
                with SessionLocal() as db:
                    _write_match_elo(db, rows)
                brier = _walk_forward_brier()
                results.append((k, kcup, hadv, brier))
                logger.info(f"[{n}/{total}] K={k} Kcup={kcup} HADV={hadv} -> Brier={brier:.4f}")

    results.sort(key=lambda x: (x[3] if x[3] is not None else 9.9))
    logger.info("=" * 50)
    logger.info("TOP-10 конфигов (лучший Brier сверху):")
    for k, kcup, hadv, brier in results[:10]:
        mark = "  <== ПРОД" if (k == PROD_K and kcup == PROD_KCUP and hadv == PROD_HADV) else ""
        logger.info(f"   K={k:>3} Kcup={kcup:>3} HADV={hadv:>3} -> {brier:.4f}{mark}")
    logger.info("=" * 50)

    # Восстанавливаем прод-конфиг в match_elo (чтобы прод не остался на случайном)
    logger.info(f"Восстанавливаю match_elo под прод-конфиг K={PROD_K} Kcup={PROD_KCUP} HADV={PROD_HADV}...")
    rows = _compute_elo_rows(matches, PROD_K, PROD_KCUP, PROD_HADV)
    with SessionLocal() as db:
        _write_match_elo(db, rows)
    logger.info("✅ match_elo восстановлен под прод-конфиг.")

    best = results[0]
    logger.info(f"🏆 ЛУЧШИЙ: K={best[0]} Kcup={best[1]} HADV={best[2]} -> Brier={best[3]:.4f}")
    logger.info(f"   (текущий прод-baseline: 0.2098)")


if __name__ == "__main__":
    main()
