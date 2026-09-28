import json
from datetime import timedelta
import pandas as pd
import numpy as np
import joblib
import redis
from sqlalchemy import text
from pathlib import Path
from src.db.database import SessionLocal
from src.db.models import Match, Team, League
from src.utils.time_utils import to_naive, utc_now
from src.services.prediction_service import get_match_probabilities
from src.services.odds_service import get_latest_market_odds
from src.config import settings
from src.utils.logger import logger

MODELS_DIR = Path(__file__).resolve().parents[2] / "models"
CALIBRATOR_PATH = MODELS_DIR / "calibrator.pkl"
PREDICTIONS_CACHE_FILE = MODELS_DIR / "latest_predictions.json"
redis_client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)

ALLOWED_LEAGUES = ["WC", "PL", "PD", "SA", "BL1", "FL1", "CL", "ELC", "DED", "BSA", "PPL", "EC"]
PREDICTION_HORIZON_DAYS = 14

def get_advanced_team_stats(matches_df, team_id, cutoff_date):
    cutoff_date = to_naive(cutoff_date)
    if matches_df is None or matches_df.empty:
        return 0, 0, 0, 0, 0, 7, float('nan'), float('nan')
    past = matches_df[
        ((matches_df['home_team_id'] == team_id) | (matches_df['away_team_id'] == team_id)) &
        (matches_df['date'] < cutoff_date)
        ].sort_values('date', ascending=False)

    if len(past) < 5:
        return 0, 0, 0, 0, 0, 7, float('nan'), float('nan')
    last_match_date = past.iloc[0]['date']
    rest_days = (cutoff_date - last_match_date).days
    rest_days = min(rest_days, 14)
    recent = past.head(10)
    scored, conceded, total_pts = 0, 0, 0
    xg_for_sum = xg_against_sum = xg_for_w = xg_against_w = 0.0
    weights = np.linspace(1.0, 0.5, len(recent))
    match_points = []
    for idx, m in enumerate(recent.itertuples()):
        is_home = m.home_team_id == team_id
        s = m.home_score if is_home else m.away_score
        c = m.away_score if is_home else m.home_score
        sx = getattr(m, 'home_xg', None) if is_home else getattr(m, 'away_xg', None)
        cx = getattr(m, 'away_xg', None) if is_home else getattr(m, 'home_xg', None)
        w = weights[idx]
        scored += s * w
        conceded += c * w
        if sx is not None and sx == sx:   # not NaN
            xg_for_sum += sx * w; xg_for_w += w
        if cx is not None and cx == cx:
            xg_against_sum += cx * w; xg_against_w += w
        pts_match = 3 if s > c else (1 if s == c else 0)
        total_pts += pts_match * w
        match_points.append(pts_match)
    total_weight = float(sum(weights)) if len(weights) > 0 else 1.0
    strength = (scored - conceded) / total_weight if total_weight > 0 else 0.0
    consistency = float(np.std(match_points)) if match_points else 0.0
    xg_for = (xg_for_sum / xg_for_w) if xg_for_w > 0 else float('nan')
    xg_against = (xg_against_sum / xg_against_w) if xg_against_w > 0 else float('nan')
    return total_pts, scored, conceded, strength, consistency, rest_days, xg_for, xg_against

def build_features_dataframe(db):
    matches = (
        db.query(Match)
        .join(League, Match.league_id == League.id)
        .filter(
            Match.status == "FINISHED",
            Match.source == "football-data.org",
            League.code.in_(ALLOWED_LEAGUES)
        )
        .order_by(Match.date)
        .all()
    )
    if not matches:
        return None, None
    # карта xG из match_xg: {match_id: (home_xg, away_xg)}
    xg_rows = db.execute(text(
        "SELECT match_id, home_xg, away_xg FROM match_xg"
    )).fetchall()
    xg_map = {r[0]: (r[1], r[2]) for r in xg_rows}
    elo_rows = db.execute(text(
        "SELECT match_id, home_elo_before, away_elo_before FROM match_elo"
    )).fetchall()
    elo_map = {r[0]: (r[1], r[2]) for r in elo_rows}
    raw_data = []
    for m in matches:
        hxg, axg = xg_map.get(m.id, (None, None))
        h_elo_b, a_elo_b = elo_map.get(m.id, (None, None))
        raw_data.append({
            'match_id': m.id,
            'league_id': m.league_id,
            'date': to_naive(m.date),
            'home_team_id': m.home_team_id,
            'away_team_id': m.away_team_id,
            'home_score': m.home_score,
            'away_score': m.away_score,
            'home_xg': hxg,
            'away_xg': axg,
            'home_elo': h_elo_b,
            'away_elo': a_elo_b
        })
    df_raw = pd.DataFrame(raw_data)
    final_rows = []
    for _, row in df_raw.iterrows():
        h_pts, h_gs, h_gc, h_str, h_cons, h_rest, h_xg, h_xga = get_advanced_team_stats(df_raw, row['home_team_id'], row['date'])
        a_pts, a_gs, a_gc, a_str, a_cons, a_rest, a_xg, a_xga = get_advanced_team_stats(df_raw, row['away_team_id'], row['date'])
        if h_str == 0 and a_str == 0 and len(final_rows) < 50:
            continue
        target = 1
        if row['home_score'] > row['away_score']:
            target = 2
        elif row['home_score'] < row['away_score']:
            target = 0
        final_rows.append({
            'match_id': row['match_id'],
            'date': row['date'],
            'target': target,
            'league_id': row['league_id'],
            'h_pts': h_pts,
            'h_str': h_str,
            'h_cons': h_cons,
            'h_rest': h_rest,
            'a_pts': a_pts,
            'a_str': a_str,
            'a_cons': a_cons,
            'a_rest': a_rest,
            'h_gs': h_gs,
            'h_gc': h_gc,
            'a_gs': a_gs,
            'a_gc': a_gc,
            'gs_diff': h_gs - a_gs,
            'gc_diff': h_gc - a_gc,
            'str_diff': h_str - a_str,
            'cons_diff': h_cons - a_cons,
            'rest_diff': h_rest - a_rest,
            'h_xg': h_xg,
            'a_xg': a_xg,
            'h_xga': h_xga,
            'a_xga': a_xga,
            'xg_diff': h_xg - a_xg,
            'xga_diff': h_xga - a_xga,
            'h_elo': row['home_elo'],
            'a_elo': row['away_elo'],
            'elo_diff': (row['home_elo'] - row['away_elo'])
                        if (row['home_elo'] is not None and row['away_elo'] is not None)
                        else float('nan')
        })
    return pd.DataFrame(final_rows), df_raw

def get_ml_predictions():
    if not CALIBRATOR_PATH.exists():
        logger.warning("calibrator.pkl not found. ML predictions unavailable.")
        return []
    try:
        model = joblib.load(CALIBRATOR_PATH)
    except Exception as e:
        logger.error(f"Failed to load calibrator.pkl: {e}")
        return []
    with SessionLocal() as db:
        upcoming = (
            db.query(Match)
            .join(League, Match.league_id == League.id)
            .filter(
                Match.status.in_(["SCHEDULED", "TIMED"]),
                Match.source == "football-data.org",
                League.code.in_(ALLOWED_LEAGUES),
                Match.date >= utc_now(),
                Match.date <= utc_now() + timedelta(days=PREDICTION_HORIZON_DAYS)
            )
            .order_by(Match.date.asc())
            .all()
        )
        if not upcoming:
            logger.info("No upcoming matches with status SCHEDULED/TIMED found.")
            return []

        _, df_raw = build_features_dataframe(db)
        if df_raw is None:
            df_raw = pd.DataFrame(columns=[
                'match_id', 'league_id', 'date', 'home_team_id', 'away_team_id', 'home_score', 'away_score'
            ])
        teams_dict = {t.id: t.name for t in db.query(Team).all()}
        leagues_dict = {l.id: l.name for l in db.query(League).all()}
        leagues_code_dict = {l.id: l.code for l in db.query(League).all()}
        elo_dict = {r[0]: r[1] for r in db.execute(text(
            "SELECT team_id, rating FROM elo_ratings"
        )).fetchall()}
        preds = []
        for m in upcoming:
            try:
                h_pts, h_gs, h_gc, h_str, h_cons, h_rest, h_xg, h_xga = get_advanced_team_stats(df_raw, m.home_team_id, m.date)
                a_pts, a_gs, a_gc, a_str, a_cons, a_rest, a_xg, a_xga = get_advanced_team_stats(df_raw, m.away_team_id, m.date)
                h_elo_cur = elo_dict.get(m.home_team_id, float('nan'))
                a_elo_cur = elo_dict.get(m.away_team_id, float('nan'))
                elo_diff_cur = (h_elo_cur - a_elo_cur) \
                    if (h_elo_cur == h_elo_cur and a_elo_cur == a_elo_cur) else float('nan')
                features = pd.DataFrame([{
                    'h_pts': h_pts,
                    'h_str': h_str,
                    'h_cons': h_cons,
                    'h_rest': h_rest,
                    'a_pts': a_pts,
                    'a_str': a_str,
                    'a_cons': a_cons,
                    'a_rest': a_rest,
                    'h_gs': h_gs,
                    'h_gc': h_gc,
                    'a_gs': a_gs,
                    'a_gc': a_gc,
                    'gs_diff': h_gs - a_gs,
                    'gc_diff': h_gc - a_gc,
                    'str_diff': h_str - a_str,
                    'cons_diff': h_cons - a_cons,
                    'rest_diff': h_rest - a_rest,
                    'h_xg': h_xg,
                    'a_xg': a_xg,
                    'h_xga': h_xga,
                    'a_xga': a_xga,
                    'xg_diff': h_xg - a_xg,
                    'xga_diff': h_xga - a_xga,
                    'h_elo': h_elo_cur,
                    'a_elo': a_elo_cur,
                    'elo_diff': elo_diff_cur
                }])
                # страховка: точный порядок/набор фич, как ждёт модель
                if hasattr(model, 'feature_names_in_'):
                    features = features.reindex(columns=list(model.feature_names_in_))
                match_info = {
                    'league_id': m.league_id,
                    'league_code': leagues_code_dict.get(m.league_id, "default"),
                    'home_team_id': m.home_team_id,
                    'away_team_id': m.away_team_id,
                    'date': m.date
                }
                pred_data = get_match_probabilities(match_info, features, df_raw, model)
                bk_odds = get_latest_market_odds(db, m.id, prefer_sharp=True)
                preds.append({
                    "match_id": m.id,
                    "match_name": f"{teams_dict.get(m.home_team_id)} vs {teams_dict.get(m.away_team_id)}",
                    "match_date": m.date,
                    "league_name": leagues_dict.get(m.league_id, "Unknown"),
                    "league_code": leagues_code_dict.get(m.league_id, "default"),
                    "prob_1": round(pred_data["prob_1"], 1),
                    "prob_x": round(pred_data["prob_x"], 1),
                    "prob_2": round(pred_data["prob_2"], 1),
                    "home_xg": round(pred_data["home_xg"], 2),
                    "away_xg": round(pred_data["away_xg"], 2),
                    "score_matrix": pred_data["score_matrix"],
                    "btts_yes": round(pred_data["btts_yes"], 1),
                    "over_25": round(pred_data["over_25"], 1),
                    "bk_odds": bk_odds,
                    "h_str": round(h_str, 2),
                    "a_str": round(a_str, 2),
                    "blend_weights": pred_data.get("blend_weights"),
                    "source_note": "ML + Poisson + market blend"
                })
            except Exception as e:
                logger.error(f"Prediction error for match ID={m.id}: {e}")
                continue
    return preds


def _prob_to_fraction(value):
    try:
        if value is None:
            return None
        v = float(value)
        if v > 1.5:
            v = v / 100.0
        return max(0.000001, min(0.999999, v))
    except Exception:
        return None


def _prediction_label_and_confidence(home_prob, draw_prob, away_prob):
    probs = [home_prob, draw_prob, away_prob]
    labels = ["home", "draw", "away"]
    idx = int(max(range(3), key=lambda i: probs[i]))
    return labels[idx], probs[idx]


def save_model_predictions_to_db(predictions):
    """
    Сохраняет runtime ML-прогнозы в Postgres для последующей оценки качества.

    Важно:
    - Redis остаётся быстрым cache для UI.
    - Postgres становится историей прогнозов для quality report/backtest.
    """
    if not predictions:
        return

    saved = 0

    try:
        with SessionLocal() as db:
            for p in predictions:
                try:
                    match_id = p.get("match_id")
                    if not match_id:
                        continue

                    home_prob = _prob_to_fraction(p.get("prob_1"))
                    draw_prob = _prob_to_fraction(p.get("prob_x"))
                    away_prob = _prob_to_fraction(p.get("prob_2"))

                    if home_prob is None or draw_prob is None or away_prob is None:
                        continue

                    total = home_prob + draw_prob + away_prob
                    if total <= 0:
                        continue

                    home_prob = home_prob / total
                    draw_prob = draw_prob / total
                    away_prob = away_prob / total

                    predicted_outcome, confidence = _prediction_label_and_confidence(
                        home_prob,
                        draw_prob,
                        away_prob,
                    )

                    features = {
                        "home_xg": p.get("home_xg"),
                        "away_xg": p.get("away_xg"),
                        "btts_yes": p.get("btts_yes"),
                        "over_25": p.get("over_25"),
                        "h_str": p.get("h_str"),
                        "a_str": p.get("a_str"),
                        "blend_weights": p.get("blend_weights"),
                        "bk_odds": p.get("bk_odds"),
                    }

                    meta_data = {
                        "match_name": p.get("match_name"),
                        "match_date": p.get("match_date"),
                        "league_name": p.get("league_name"),
                        "league_code": p.get("league_code"),
                        "source_note": p.get("source_note"),
                    }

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
                                meta_data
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
                                CAST(:features AS JSONB),
                                CAST(:meta_data AS JSONB)
                            )
                        """),
                        {
                            "match_id": int(match_id),
                            "home_win_prob": float(home_prob),
                            "draw_prob": float(draw_prob),
                            "away_win_prob": float(away_prob),
                            "predicted_outcome": predicted_outcome,
                            "confidence": float(confidence),
                            "model_name": "calibrator_poisson_market_blend",
                            "model_version": "runtime",
                            "source": "cache_ml_predictions",
                            "features": json.dumps(features, ensure_ascii=False),
                            "meta_data": json.dumps(meta_data, ensure_ascii=False),
                        },
                    )
                    saved += 1

                except Exception as e:
                    logger.error(f"Failed to save prediction for match_id={p.get('match_id')}: {e}")
                    continue

            db.commit()

        logger.info(f"Saved {saved} predictions to Postgres model_predictions.")

    except Exception as e:
        logger.error(f"Postgres model_predictions write error: {e}")

def cache_ml_predictions():
    logger.info("ML prediction cache refresh started...")
    preds = get_ml_predictions()
    serialized_preds = []
    for p in preds:
        item = dict(p)
        if 'match_date' in item and item['match_date']:
            item['match_date'] = item['match_date'].isoformat()
        serialized_preds.append(item)
    try:
        redis_client.set("ml_predictions", json.dumps(serialized_preds), ex=3600)
        logger.info(f"Saved {len(serialized_preds)} predictions to Redis.")
    except Exception as e:
        logger.error(f"Redis write error: {e}")

    save_model_predictions_to_db(serialized_preds)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    with open(PREDICTIONS_CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(serialized_preds, f, ensure_ascii=False)

def get_cached_predictions() -> list:
    try:
        cached = redis_client.get("ml_predictions")
        if cached:
            data = json.loads(cached)
            if isinstance(data, list) and len(data) > 0:
                return data
            logger.warning("Empty predictions cache in Redis. Trying file/live fallback.")
    except Exception as e:
        logger.error(f"Redis read error: {e}")
    if PREDICTIONS_CACHE_FILE.exists():
        try:
            with open(PREDICTIONS_CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    return data
                logger.warning("Empty JSON predictions cache. Trying live fallback.")
        except Exception as e:
            logger.error(f"JSON cache read error: {e}")
    logger.warning("No predictions cache found. Running live recalculation...")
    live_preds = get_ml_predictions()
    if not live_preds:
        logger.warning("Live recalculation returned empty list.")
        return []
    serialized_live_preds = []
    for p in live_preds:
        item = dict(p)
        if 'match_date' in item and item['match_date']:
            item['match_date'] = item['match_date'].isoformat()
        serialized_live_preds.append(item)
    try:
        redis_client.set("ml_predictions", json.dumps(serialized_live_preds), ex=3600)
    except Exception as e:
        logger.error(f"Redis live fallback write error: {e}")
    try:
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        with open(PREDICTIONS_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(serialized_live_preds, f, ensure_ascii=False)
    except Exception as e:
        logger.error(f"JSON live fallback write error: {e}")
    return serialized_live_preds
