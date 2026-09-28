"""
ФАЗА 2 — ЧЕСТНЫЙ подбор весов бленда ML/Poisson per-league. READ-ONLY.
Подбор w на фолдах 1-4 (train), проверка на фолде 5 (holdout).
Приём ТОЛЬКО если улучшает train И holdout(>адапт.порог) И bootstrap>=70%.
Классы: 0=away,1=draw,2=home. НЕ пишет json.
"""
import sys, json, os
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
W_GRID = [round(x, 2) for x in np.arange(0.45, 0.901, 0.05)]
MIN_TRAIN = 40
MIN_HOLDOUT = 15
BASE_THRESH = 0.0004
N_REF = 70
BOOT_N = 200
BOOT_AGREE = 0.70
DAMP = 0.5
W_MIN, W_MAX = 0.45, 0.90
np.random.seed(RANDOM_SEED)


def _brier3(df, c0, c1, c2):
    sub = df.dropna(subset=[c0, c1, c2])
    if len(sub) == 0:
        return None
    y0 = (sub['y_true'] == 0).astype(int)
    y1 = (sub['y_true'] == 1).astype(int)
    y2 = (sub['y_true'] == 2).astype(int)
    b0 = brier_score_loss(y0, sub[c0])
    b1 = brier_score_loss(y1, sub[c1])
    b2 = brier_score_loss(y2, sub[c2])
    return float(np.mean([b0, b1, b2]))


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


def _grid_pick(df):
    best_w, best_b = None, 1e9
    for w in W_GRID:
        b = _brier3(blend_cols(df, w), 'bl_0', 'bl_1', 'bl_2')
        if b is not None and b < best_b:
            best_b, best_w = b, w
    return best_w, best_b


def _adaptive_thresh(n_holdout):
    if n_holdout <= 0:
        return 1e9
    return BASE_THRESH * np.sqrt(N_REF / n_holdout)


def _bootstrap_win(df_hold, w_new, w_prod):
    sub = df_hold.dropna(subset=['ml_0', 'ml_1', 'ml_2']).reset_index(drop=True)
    n = len(sub)
    if n < MIN_HOLDOUT:
        return 0.0
    wins = 0
    idx = np.arange(n)
    for _ in range(BOOT_N):
        samp = sub.iloc[np.random.choice(idx, n, replace=True)]
        b_new = _brier3(blend_cols(samp, w_new), 'bl_0', 'bl_1', 'bl_2')
        b_old = _brier3(blend_cols(samp, w_prod), 'bl_0', 'bl_1', 'bl_2')
        if b_new is not None and b_old is not None and b_new < b_old:
            wins += 1
    return wins / BOOT_N


def _damp(w_best, w_prod):
    w = DAMP * w_best + (1 - DAMP) * w_prod
    w = min(W_MAX, max(W_MIN, w))
    return round(w * 20) / 20


def main():
    logger.info("=" * 70)
    logger.info("ФАЗА 2 — ЧЕСТНЫЙ ПОДБОР ВЕСОВ (train 1-4 / holdout 5) READ-ONLY")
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
        for sn in snaps:
            market_odds[sn.match_id] = sn.odds_data

    if df_raw is None or df_raw.empty:
        logger.error("df_raw пуст. Стоп.")
        sys.exit(1)
    df_raw = df_raw.copy()
    df_raw['date'] = pd.to_datetime(df_raw['date'])
    raw_map = df_raw.set_index('match_id')[['home_team_id', 'away_team_id']].to_dict('index')

    cfg_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
        "config", "blend_weights.json"
    )
    try:
        with open(cfg_path) as f:
            prod_w = json.load(f)
    except Exception:
        prod_w = {"default": {"ML": 0.80, "POISSON": 0.20}}
    logger.info(f"Прод-веса загружены: {len(prod_w)} записей из {cfg_path}")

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
                    logger.warning(f"Poisson fail {match_id}: {e}")

            m0 = m1 = m2 = np.nan
            bk = market_odds.get(match_id)
            if bk:
                cp = remove_margin(bk)
                if cp:
                    m2, m1, m0 = cp['market_prob_h'], cp['market_prob_x'], cp['market_prob_a']

            rows.append({
                'match_id': match_id, 'fold': fold_no,
                'league': id2name.get(league_id, 'Unknown'), 'code': code,
                'y_true': true_y,
                'ml_0': ml_away, 'ml_1': ml_draw, 'ml_2': ml_home,
                'po_0': pois_away, 'po_1': pois_draw, 'po_2': pois_home,
                'mk_0': m0, 'mk_1': m1, 'mk_2': m2,
            })

    res = pd.DataFrame(rows)
    logger.info(f"Собрано {len(res)} предсказаний, {res['league'].nunique()} лиг.")

    train_res = res[res['fold'] < N_SPLITS].copy()
    hold_res = res[res['fold'] == N_SPLITS].copy()
    logger.info(f"TRAIN={len(train_res)} (фолды 1-{N_SPLITS-1}) | HOLDOUT={len(hold_res)} (фолд {N_SPLITS})")
    logger.info("=" * 70)
    logger.info("PER-LEAGUE ПОДБОР (двойной гейт + bootstrap + демпфер):")
    logger.info(f"{'LEAGUE':<15}{'Ntr':>4}{'Nho':>4} {'wprod':>6}{'wbest':>6}{'wnew':>6} "
                f"{'dHoRaw':>8}{'thr':>7}{'boot':>6}  VERDICT")

    candidate = dict(prod_w)
    accepted = []
    for code, grp_tr in sorted(train_res.groupby('code'), key=lambda kv: -len(kv[1])):
        grp_ho = hold_res[hold_res['code'] == code]
        n_tr, n_ho = len(grp_tr), len(grp_ho)
        name = grp_tr['league'].iloc[0][:14]
        w_prod = float(prod_w.get(code, prod_w.get("default", {"ML": 0.80}))["ML"])

        if n_tr < MIN_TRAIN or n_ho < MIN_HOLDOUT:
            logger.info(f"{name:<15}{n_tr:>4}{n_ho:>4} {w_prod:>6.2f}{'--':>6}{w_prod:>6.2f} "
                        f"{'--':>8}{'--':>7}{'--':>6}  SKIP(мало N)->prod")
            continue

        w_best, _ = _grid_pick(grp_tr)
        b_tr_prod = _brier3(blend_cols(grp_tr, w_prod), 'bl_0', 'bl_1', 'bl_2')
        b_tr_best = _brier3(blend_cols(grp_tr, w_best), 'bl_0', 'bl_1', 'bl_2')
        train_ok = (b_tr_best is not None and b_tr_prod is not None and b_tr_best < b_tr_prod)

        w_new = _damp(w_best, w_prod)
        b_ho_prod = _brier3(blend_cols(grp_ho, w_prod), 'bl_0', 'bl_1', 'bl_2')
        b_ho_new = _brier3(blend_cols(grp_ho, w_new), 'bl_0', 'bl_1', 'bl_2')
        d_ho = (b_ho_prod - b_ho_new) if (b_ho_prod is not None and b_ho_new is not None) else -1
        thr = _adaptive_thresh(n_ho)
        hold_ok = d_ho >= thr
        boot = _bootstrap_win(grp_ho, w_new, w_prod)
        boot_ok = boot >= BOOT_AGREE

        if train_ok and hold_ok and boot_ok and abs(w_new - w_prod) > 1e-9:
            verdict = "ACCEPT"
            candidate[code] = {"ML": w_new, "POISSON": round(1 - w_new, 2)}
            accepted.append((name, w_prod, w_new, d_ho))
        else:
            verdict = f"reject(tr={int(train_ok)},ho={int(hold_ok)},bt={int(boot_ok)})->prod"

        logger.info(f"{name:<15}{n_tr:>4}{n_ho:>4} {w_prod:>6.2f}{w_best:>6.2f}{w_new:>6.2f} "
                    f"{d_ho:>+8.4f}{thr:>7.4f}{boot:>6.2f}  {verdict}")

    def _ece3(df, c0, c1, c2, bins=10):
        sub = df.dropna(subset=[c0, c1, c2])
        if len(sub) == 0:
            return None
        probs = np.vstack([sub[c0], sub[c1], sub[c2]]).T.reshape(-1)
        yt = sub['y_true'].values
        oh = np.zeros((len(sub), 3))
        oh[np.arange(len(sub)), yt] = 1
        oh = oh.reshape(-1)
        edges = np.linspace(0, 1, bins + 1)
        ece, tot = 0.0, len(probs)
        for b in range(bins):
            m = (probs >= edges[b]) & (probs < edges[b + 1])
            if m.sum() == 0:
                continue
            ece += (m.sum() / tot) * abs(probs[m].mean() - oh[m].mean())
        return float(ece)

    def _prod_blend(df, wmap):
        parts = []
        for code, grp in df.groupby('code'):
            w = float(wmap.get(code, wmap.get("default", {"ML": 0.80}))["ML"])
            parts.append(blend_cols(grp, w))
        return pd.concat(parts) if parts else df

    logger.info("=" * 70)
    logger.info("ИТОГ НА HOLDOUT (фолд 5) — честная проверка всего набора:")

    ml_ho = _brier3(hold_res, 'ml_0', 'ml_1', 'ml_2')
    prod_ho = _brier3(_prod_blend(hold_res, prod_w), 'bl_0', 'bl_1', 'bl_2')
    cand_ho = _brier3(_prod_blend(hold_res, candidate), 'bl_0', 'bl_1', 'bl_2')
    mkt_ho = _brier3(hold_res, 'mk_0', 'mk_1', 'mk_2')

    ece_prod = _ece3(_prod_blend(hold_res, prod_w), 'bl_0', 'bl_1', 'bl_2')
    ece_cand = _ece3(_prod_blend(hold_res, candidate), 'bl_0', 'bl_1', 'bl_2')

    logger.info(f"  Чистый ML         : {ml_ho:.4f}")
    logger.info(f"  Прод-бленд (тек.) : {prod_ho:.4f}")
    logger.info(f"  КАНДИДАТ          : {cand_ho:.4f}")
    if prod_ho is not None and cand_ho is not None:
        logger.info(f"  Дельта (prod-cand): {prod_ho - cand_ho:+.4f}  "
                    f"({'ЛУЧШЕ' if cand_ho < prod_ho else 'ХУЖЕ/РАВНО'})")
    logger.info(f"  РЫНОК             : {mkt_ho}")
    logger.info(f"  ECE прод / кандидат: {ece_prod:.4f} / {ece_cand:.4f}")

    logger.info("=" * 70)
    if accepted:
        logger.info(f"ПРИНЯТО изменений: {len(accepted)} лиг")
        for name, wp, wn, dho in accepted:
            logger.info(f"  {name:<15} {wp:.2f} -> {wn:.2f}  (holdout dBrier {dho:+.4f})")
    else:
        logger.info("Ни одна лига не прошла все гейты — веса остаются как в проде.")

    overall_ok = (cand_ho is not None and prod_ho is not None and cand_ho <= prod_ho)
    ece_ok = (ece_cand is not None and ece_prod is not None and ece_cand <= ece_prod + 0.003)
    logger.info("=" * 70)
    if accepted and overall_ok and ece_ok:
        logger.info("КАНДИДАТ blend_weights.json (overall holdout не хуже, ECE ок):")
        logger.info(json.dumps(candidate, ensure_ascii=False, indent=2))
        logger.info(">>> Веса-кандидат готовы. Скрипт НИЧЕГО не записал.")
    else:
        logger.info(f"НЕ ПРЕДЛАГАЮ смену (overall_ok={overall_ok}, ece_ok={ece_ok}, "
                    f"accepted={len(accepted)}). Оставить прод как есть.")
    logger.info("blend_weights.json НЕ изменён (READ-ONLY).")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
