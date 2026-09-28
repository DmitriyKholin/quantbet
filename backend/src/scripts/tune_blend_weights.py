"""
ФАЗА 2 — Диагностика весов блендинга ML/Poisson per-league. READ-ONLY.
Зеркалит гейт: TimeSeriesSplit(5), CatBoost(300,5,MultiClass)+Calib(sigmoid,cv3),
Brier=mean 3 one-hot, market=remove_margin. Классы: 0=away,1=draw,2=home.
"""
import sys
import json
import os
import numpy as np
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import brier_score_loss
from catboost import CatBoostClassifier

from src.db.database import SessionLocal
from src.db.models import League, OddsSnapshot
from src.analysis.ml_model import build_features_dataframe
from src.analysis.poisson_calc import calculate_point_in_time_poisson
from src.analysis.quant_math import remove_margin
from src.utils.logger import logger

RANDOM_SEED = 42
N_SPLITS = 5
DROP_COLS = ['match_id', 'date', 'target', 'league_id', 'external_match_id', 'source']
W_GRID = [round(x, 2) for x in np.arange(0.50, 1.001, 0.05)]
MIN_MATCHES = 40


def _brier3(df, c0, c1, c2):
    sub = df.dropna(subset=[c0, c1, c2])
    if len(sub) == 0:
        return None, 0
    y0 = (sub['y_true'] == 0).astype(int)
    y1 = (sub['y_true'] == 1).astype(int)
    y2 = (sub['y_true'] == 2).astype(int)
    b0 = brier_score_loss(y0, sub[c0])
    b1 = brier_score_loss(y1, sub[c1])
    b2 = brier_score_loss(y2, sub[c2])
    return float(np.mean([b0, b1, b2])), len(sub)


def blend_cols(df, w):
    d = df.copy()
    b0 = d['ml_0'] * w + d['po_0'] * (1 - w)
    b1 = d['ml_1'] * w + d['po_1'] * (1 - w)
    b2 = d['ml_2'] * w + d['po_2'] * (1 - w)
    nan_mask = d[['po_0', 'po_1', 'po_2']].isna().any(axis=1)
    b0 = b0.where(~nan_mask, d['ml_0'])
    b1 = b1.where(~nan_mask, d['ml_1'])
    b2 = b2.where(~nan_mask, d['ml_2'])
    tot = b0 + b1 + b2
    d['bl_0'] = b0 / tot
    d['bl_1'] = b1 / tot
    d['bl_2'] = b2 / tot
    return d


def main():
    logger.info("=" * 70)
    logger.info("ФАЗА 2 — ДИАГНОСТИКА БЛЕНДА ML/Poisson (READ-ONLY)")
    logger.info("=" * 70)

    with SessionLocal() as db:
        df_final, df_raw = build_features_dataframe(db)
        leagues = db.query(League).all()
        id2name = {l.id: l.name for l in leagues}
        id2code = {l.id: (l.code or "default") for l in leagues}

        if df_final is None or len(df_final) < 200:
            logger.error("Мало данных (<200). Стоп.")
            sys.exit(1)

        all_ids = df_final['match_id'].tolist()
        market_odds = {}
        snaps = db.query(OddsSnapshot).filter(
            OddsSnapshot.match_id.in_(all_ids),
            OddsSnapshot.is_mock == False
        ).all()
        for s in snaps:
            market_odds[s.match_id] = s.odds_data

    if df_raw is None or df_raw.empty:
        logger.error("df_raw пуст — Poisson невозможен. Стоп.")
        sys.exit(1)
    df_raw = df_raw.copy()
    df_raw['date'] = pd.to_datetime(df_raw['date'])
    # ФИКС v2: team_id берём из df_raw (в df_final их НЕТ)
    raw_map = df_raw.set_index('match_id')[['home_team_id', 'away_team_id']].to_dict('index')

    df_final = df_final.sort_values('date').reset_index(drop=True)
    X = df_final.drop(columns=DROP_COLS, errors='ignore')
    y = df_final['target']

    tscv = TimeSeriesSplit(n_splits=N_SPLITS)
    rows = []
    fold_no = 0
    for train_idx, test_idx in tscv.split(X):
        fold_no += 1
        logger.info(f"  Фолд {fold_no}/{N_SPLITS}: train={len(train_idx)} test={len(test_idx)}")
        X_tr, X_te = X.iloc[train_idx], X.iloc[test_idx]
        y_tr = y.iloc[train_idx]

        base = CatBoostClassifier(
            iterations=300, depth=5, loss_function='MultiClass',
            random_seed=RANDOM_SEED, verbose=False, allow_writing_files=False
        )
        calib = CalibratedClassifierCV(estimator=base, method='sigmoid', cv=3)
        calib.fit(X_tr, y_tr)
        ml_probs = calib.predict_proba(X_te)

        for i, idx in enumerate(test_idx):
            match_id = df_final.loc[idx, 'match_id']
            league_id = df_final.loc[idx, 'league_id']
            code = id2code.get(league_id, "default")
            true_y = int(y.iloc[idx])
            cutoff = df_final.loc[idx, 'date']

            info = raw_map.get(match_id)
            home_id = info['home_team_id'] if info else None
            away_id = info['away_team_id'] if info else None

            ml_away, ml_draw, ml_home = ml_probs[i, 0], ml_probs[i, 1], ml_probs[i, 2]

            pois_home = pois_draw = pois_away = np.nan
            if home_id is not None and away_id is not None:
                try:
                    p1, px, p2, *_ = calculate_point_in_time_poisson(
                        df_raw, code, home_id, away_id, cutoff
                    )
                    pois_home, pois_draw, pois_away = p1, px, p2
                except Exception as e:
                    logger.warning(f"Poisson fail match {match_id}: {e}")

            m0 = m1 = m2 = np.nan
            bk = market_odds.get(match_id)
            if bk:
                cp = remove_margin(bk)
                if cp:
                    m2 = cp['market_prob_h']
                    m1 = cp['market_prob_x']
                    m0 = cp['market_prob_a']

            rows.append({
                'match_id': match_id,
                'league': id2name.get(league_id, 'Unknown'),
                'code': code,
                'y_true': true_y,
                'ml_0': ml_away, 'ml_1': ml_draw, 'ml_2': ml_home,
                'po_0': pois_away, 'po_1': pois_draw, 'po_2': pois_home,
                'mk_0': m0, 'mk_1': m1, 'mk_2': m2,
            })

    res = pd.DataFrame(rows)
    logger.info(f"Собрано {len(res)} тест-предсказаний по {res['league'].nunique()} лигам.")
    pois_ok = res[['po_0', 'po_1', 'po_2']].notna().all(axis=1).sum()
    logger.info(f"Poisson посчитан для {pois_ok}/{len(res)} матчей (остальные fallback на ML).")

    logger.info("=" * 70)
    logger.info("OVERALL:")
    ml_b, n = _brier3(res, 'ml_0', 'ml_1', 'ml_2')
    logger.info(f"  Чистый ML            : {ml_b:.4f}  (N={n})")

    cfg_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
        "config", "blend_weights.json"
    )
    try:
        with open(cfg_path) as f:
            prod_w = json.load(f)
    except Exception:
        prod_w = {"default": {"ML": 0.80, "POISSON": 0.20}}

    def prod_blend_brier(df):
        parts = []
        for code, grp in df.groupby('code'):
            w = prod_w.get(code, prod_w.get("default", {"ML": 0.80}))["ML"]
            parts.append(blend_cols(grp, w))
        allb = pd.concat(parts)
        return _brier3(allb, 'bl_0', 'bl_1', 'bl_2')

    pb, pn = prod_blend_brier(res)
    logger.info(f"  Прод-бленд (тек.веса): {pb:.4f}  (N={pn})")

    for w in [1.0, 0.8, 0.6, 0.5]:
        bb, bn = _brier3(blend_cols(res, w), 'bl_0', 'bl_1', 'bl_2')
        logger.info(f"  Бленд фикс w_ml={w:.2f} : {bb:.4f}  (N={bn})")

    mk_b, mk_n = _brier3(res, 'mk_0', 'mk_1', 'mk_2')
    logger.info(f"  РЫНОК                : {mk_b:.4f}  (N={mk_n})")

    logger.info("=" * 70)
    logger.info("PER-LEAGUE (диагностика, best_w = IN-SAMPLE, только ориентир):")
    logger.info(f"{'LEAGUE':<16}{'N':>5}  {'ML':>7} {'PROD':>7} {'BEST':>7} {'w*':>6} {'MKT':>8}")
    for code, grp in sorted(res.groupby('code'), key=lambda kv: -len(kv[1])):
        n_l = len(grp)
        name = grp['league'].iloc[0]
        ml_l, _ = _brier3(grp, 'ml_0', 'ml_1', 'ml_2')
        cur_w = prod_w.get(code, prod_w.get("default", {"ML": 0.80}))["ML"]
        prod_l, _ = _brier3(blend_cols(grp, cur_w), 'bl_0', 'bl_1', 'bl_2')
        mk_l, _ = _brier3(grp, 'mk_0', 'mk_1', 'mk_2')

        best_w, best_b = None, 1e9
        for w in W_GRID:
            bb, _ = _brier3(blend_cols(grp, w), 'bl_0', 'bl_1', 'bl_2')
            if bb is not None and bb < best_b:
                best_b, best_w = bb, w

        mk_s = f"{mk_l:.4f}" if mk_l is not None else "  N/A  "
        bw_s = f"{best_w:.2f}" if best_w is not None else " -- "
        logger.info(
            f"{name[:15]:<16}{n_l:>5}  "
            f"{(ml_l or 0):.4f} {(prod_l or 0):.4f} {best_b:.4f} {bw_s:>6} {mk_s:>8}"
        )

    logger.info("=" * 70)
    logger.info("best_w подобран IN-SAMPLE (overfit). Это ДИАГНОСТИКА, не финал.")
    logger.info("Ничего не записано. blend_weights.json НЕ изменён.")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
