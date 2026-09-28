import argparse
import json
import math
import os
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text


OUTCOME_NAMES = ["home", "draw", "away"]


def get_session():
    from src.db.database import SessionLocal
    return SessionLocal()


def now_str():
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def safe_float(x):
    try:
        if x is None:
            return None
        return float(x)
    except Exception:
        return None


def safe_int(x):
    try:
        if x is None:
            return None
        return int(x)
    except Exception:
        return None


def median(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    return statistics.median(values)


def median_or_none(values):
    return median(values)


def mean(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    return sum(values) / len(values)


def parse_csv_set(value):
    if value is None:
        return set()
    value = str(value).strip()
    if not value:
        return set()
    return {x.strip() for x in value.split(",") if x.strip()}


def filter_matches_by_league(matches, include_leagues=None, exclude_leagues=None):
    include_leagues = include_leagues or set()
    exclude_leagues = exclude_leagues or set()

    filtered = []
    for m in matches:
        league = str(m.get("league"))
        if include_leagues and league not in include_leagues:
            continue
        if exclude_leagues and league in exclude_leagues:
            continue
        filtered.append(m)

    return filtered


def pct(x):
    if x is None:
        return "n/a"
    return f"{x * 100:.2f}%"


def fmt(x, digits=4):
    if x is None:
        return "n/a"
    if isinstance(x, int):
        return str(x)
    try:
        return f"{float(x):.{digits}f}"
    except Exception:
        return str(x)


def bucket_value(x, buckets):
    if x is None:
        return "unknown"
    for label, lo, hi in buckets:
        if x >= lo and x < hi:
            return label
    return buckets[-1][0] if buckets else "unknown"


def kickoff_group_key(kickoff_at):
    if kickoff_at is None:
        return "unknown"
    try:
        return kickoff_at.date().isoformat()
    except Exception:
        return str(kickoff_at)[:10]


def md_table(headers, rows):
    out = []
    out.append("| " + " | ".join(headers) + " |")
    out.append("| " + " | ".join(["---"] * len(headers)) + " |")
    for row in rows:
        out.append("| " + " | ".join(str(x) for x in row) + " |")
    return "\n".join(out)


def get_tables(session):
    rows = session.execute(text("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        ORDER BY table_name
    """)).fetchall()
    return [r[0] for r in rows]


def get_columns(session, table_name):
    rows = session.execute(text("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = :table_name
        ORDER BY ordinal_position
    """), {"table_name": table_name}).fetchall()
    return [r[0] for r in rows]


def pick(cols, candidates):
    for c in candidates:
        if c in cols:
            return c
    return None


def normalize_probs(probs):
    vals = [safe_float(x) for x in probs]
    if any(v is None for v in vals):
        return None

    if sum(vals) > 1.5:
        vals = [v / 100.0 for v in vals]

    s = sum(vals)
    if s <= 0:
        return None

    vals = [max(1e-9, min(1 - 1e-9, v / s)) for v in vals]
    s = sum(vals)
    return [v / s for v in vals]


def blend_probs(model_probs, market_probs, alpha):
    mp = normalize_probs(model_probs)
    kp = normalize_probs(market_probs)
    if not mp or not kp:
        return None

    alpha = max(0.0, min(1.0, safe_float(alpha) if alpha is not None else 0.55))
    blended = [
        alpha * mp[0] + (1.0 - alpha) * kp[0],
        alpha * mp[1] + (1.0 - alpha) * kp[1],
        alpha * mp[2] + (1.0 - alpha) * kp[2],
    ]
    return normalize_probs(blended)


def outcome_from_score(home_score, away_score):
    hs = safe_int(home_score)
    aw = safe_int(away_score)
    if hs is None or aw is None:
        return None
    if hs > aw:
        return 0
    if hs == aw:
        return 1
    return 2


def logloss(probs, y):
    p = max(1e-12, min(1 - 1e-12, probs[y]))
    return -math.log(p)


def brier(probs, y):
    total = 0.0
    for i, p in enumerate(probs):
        target = 1.0 if i == y else 0.0
        total += (p - target) ** 2
    return total


def fair_probs_from_odds(home_odds, draw_odds, away_odds):
    ho = safe_float(home_odds)
    do = safe_float(draw_odds)
    ao = safe_float(away_odds)

    if not ho or not do or not ao:
        return None
    if ho <= 1 or do <= 1 or ao <= 1:
        return None

    raw = [1 / ho, 1 / do, 1 / ao]
    overround = sum(raw)
    if overround <= 0:
        return None

    fair = [x / overround for x in raw]
    return {
        "probs": fair,
        "overround": overround,
        "odds": [ho, do, ao],
    }


def extract_h2h_odds_from_json_text(odds_data_text):
    if not odds_data_text:
        return None

    try:
        obj = json.loads(odds_data_text)
    except Exception:
        return None

    def direct_triplet(d):
        if not isinstance(d, dict):
            return None

        ho = safe_float(
            d.get("home_win")
            or d.get("home")
            or d.get("home_odds")
            or d.get("home_win_odds")
            or d.get("home_price")
            or d.get("h")
        )
        do = safe_float(
            d.get("draw")
            or d.get("draw_odds")
            or d.get("draw_price")
            or d.get("d")
        )
        ao = safe_float(
            d.get("away_win")
            or d.get("away")
            or d.get("away_odds")
            or d.get("away_win_odds")
            or d.get("away_price")
            or d.get("a")
        )

        if ho and do and ao:
            return ho, do, ao
        return None

    direct = direct_triplet(obj)
    if direct:
        return direct

    if isinstance(obj, dict):
        for key in ["h2h", "1x2", "match_winner", "market", "odds", "prices"]:
            nested = obj.get(key)
            direct = direct_triplet(nested)
            if direct:
                return direct

        bookmakers = obj.get("bookmakers") or obj.get("providers")
        if isinstance(bookmakers, list):
            for bm in bookmakers:
                direct = direct_triplet(bm)
                if direct:
                    return direct

                markets = bm.get("markets") if isinstance(bm, dict) else None
                if isinstance(markets, list):
                    for market in markets:
                        if not isinstance(market, dict):
                            continue
                        key = str(market.get("key") or market.get("name") or "").lower()
                        if key and key not in {"h2h", "1x2", "match_winner", "winner"}:
                            continue

                        outcomes = market.get("outcomes")
                        if isinstance(outcomes, list):
                            prices = {}
                            for out in outcomes:
                                if not isinstance(out, dict):
                                    continue
                                name = str(out.get("name") or out.get("label") or "").lower()
                                price = safe_float(out.get("price") or out.get("odds"))
                                if not price:
                                    continue
                                if name in {"home", "home_win", "1"}:
                                    prices["home"] = price
                                elif name in {"draw", "x"}:
                                    prices["draw"] = price
                                elif name in {"away", "away_win", "2"}:
                                    prices["away"] = price
                            if prices.get("home") and prices.get("draw") and prices.get("away"):
                                return prices["home"], prices["draw"], prices["away"]

    return None


def aggregate_group(records):
    if not records:
        return None

    n = len(records)
    acc = mean([1.0 if r["pred"] == r["y"] else 0.0 for r in records])
    ll = mean([r["logloss"] for r in records])
    br = mean([r["brier"] for r in records])

    return {
        "n": n,
        "accuracy": acc,
        "logloss": ll,
        "brier": br,
    }


def summarize_metrics_by(records, key):
    groups = defaultdict(list)
    for r in records:
        groups[r.get(key, "unknown")].append(r)

    rows = []
    for group_key, items in sorted(groups.items(), key=lambda x: str(x[0])):
        agg = aggregate_group(items)
        rows.append([
            group_key,
            agg["n"],
            pct(agg["accuracy"]),
            fmt(agg["logloss"]),
            fmt(agg["brier"]),
        ])
    return rows


def summarize_bets_by(bets, key):
    groups = defaultdict(list)
    for b in bets:
        groups[b.get(key, "unknown")].append(b)

    rows = []
    for group_key, items in sorted(groups.items(), key=lambda x: str(x[0])):
        stake = sum(x["stake"] for x in items)
        profit = sum(x["profit"] for x in items)
        wins = sum(1 for x in items if x["profit"] > 0)
        roi = profit / stake if stake else None
        avg_ev = mean([x["ev"] for x in items])
        avg_edge = mean([x["edge"] for x in items])
        rows.append([
            group_key,
            len(items),
            pct(wins / len(items) if items else None),
            pct(roi),
            fmt(profit, 2),
            pct(avg_ev),
            pct(avg_edge),
        ])
    return rows


def summarize_clv(bets):
    clv_bets = [b for b in bets if b.get("clv") is not None]
    if not clv_bets:
        return {
            "bets_with_clv": 0,
            "avg_clv": None,
            "median_clv": None,
            "positive_clv_rate": None,
            "avg_closing_edge": None,
        }

    positive = sum(1 for b in clv_bets if b["clv"] > 0)
    return {
        "bets_with_clv": len(clv_bets),
        "avg_clv": mean([b.get("clv") for b in clv_bets]),
        "median_clv": median_or_none([b.get("clv") for b in clv_bets]),
        "positive_clv_rate": positive / len(clv_bets) if clv_bets else None,
        "avg_closing_edge": mean([b.get("closing_edge") for b in clv_bets]),
    }


def summarize_clv_by_group(bets, key_name):
    groups = defaultdict(list)
    for b in bets:
        groups[b.get(key_name, "unknown")].append(b)

    rows = []
    for group_key, items in sorted(groups.items(), key=lambda x: str(x[0])):
        summary = summarize_clv(items)
        rows.append([
            group_key,
            summary["bets_with_clv"],
            pct(summary["avg_clv"]),
            pct(summary["median_clv"]),
            pct(summary["positive_clv_rate"]),
            pct(summary["avg_closing_edge"]),
        ])
    return rows


def load_matches(session, tables):
    if "matches" not in tables:
        return [], {"error": "table matches not found"}

    m_cols = get_columns(session, "matches")
    l_cols = get_columns(session, "leagues") if "leagues" in tables else []

    id_col = pick(m_cols, ["id"])
    league_id_col = pick(m_cols, ["league_id"])
    date_col = pick(m_cols, ["utc_date", "kickoff_at", "match_date", "date", "started_at"])
    home_score_col = pick(m_cols, ["home_score", "home_goals", "score_home", "home_team_score"])
    away_score_col = pick(m_cols, ["away_score", "away_goals", "score_away", "away_team_score"])
    status_col = pick(m_cols, ["status", "match_status"])

    if not id_col or not home_score_col or not away_score_col:
        return [], {
            "error": "cannot detect required matches columns",
            "columns": m_cols,
        }

    league_code_expr = "'UNKNOWN'"
    join_league = ""
    if league_id_col and "leagues" in tables:
        league_code_col = pick(l_cols, ["code", "name", "slug"])
        if league_code_col:
            league_code_expr = f"COALESCE(l.{league_code_col}::text, 'UNKNOWN')"
            join_league = f"LEFT JOIN leagues l ON l.id = m.{league_id_col}"

    date_expr = f"m.{date_col}" if date_col else "NULL"
    status_expr = f"m.{status_col}::text" if status_col else "NULL"

    sql = f"""
        SELECT
            m.{id_col} AS match_id,
            {league_code_expr} AS league,
            {date_expr} AS kickoff_at,
            m.{home_score_col} AS home_score,
            m.{away_score_col} AS away_score,
            {status_expr} AS status
        FROM matches m
        {join_league}
        WHERE m.{home_score_col} IS NOT NULL
          AND m.{away_score_col} IS NOT NULL
    """

    rows = session.execute(text(sql)).mappings().all()
    matches = []
    for r in rows:
        y = outcome_from_score(r["home_score"], r["away_score"])
        if y is None:
            continue
        matches.append({
            "match_id": r["match_id"],
            "league": r["league"],
            "kickoff_at": r["kickoff_at"],
            "home_score": r["home_score"],
            "away_score": r["away_score"],
            "status": r["status"],
            "y": y,
        })

    meta = {
        "columns": m_cols,
        "date_col": date_col,
        "home_score_col": home_score_col,
        "away_score_col": away_score_col,
        "status_col": status_col,
    }
    return matches, meta


def _build_odds_consensus_from_snapshots(
    session,
    tables,
    matches_by_id,
    consensus_name,
    reference_times_by_match=None,
):
    if "odds_snapshots" not in tables:
        return {}, {"error": "table odds_snapshots not found"}

    cols = get_columns(session, "odds_snapshots")

    match_id_col = pick(cols, ["match_id", "fixture_id"])
    created_col = pick(cols, ["created_at", "updated_at", "snapshot_at"])
    bookmaker_col = pick(cols, ["bookmaker", "bookmaker_key", "bookmaker_name", "provider"])
    is_mock_col = pick(cols, ["is_mock"])
    odds_data_col = pick(cols, ["odds_data"])

    home_odds_col = pick(cols, [
        "home_win_odds", "home_odds", "odds_home", "home_price", "home_ml"
    ])
    draw_odds_col = pick(cols, [
        "draw_odds", "odds_draw", "draw_price"
    ])
    away_odds_col = pick(cols, [
        "away_win_odds", "away_odds", "odds_away", "away_price", "away_ml"
    ])

    has_json_odds = bool(odds_data_col)
    has_flat_odds = bool(home_odds_col and draw_odds_col and away_odds_col)

    if not match_id_col or not (has_json_odds or has_flat_odds):
        return {}, {
            "error": "cannot detect odds columns",
            "columns": cols,
            "hint": "Expected odds_data JSON or flat home/draw/away odds columns",
        }

    where_mock = ""
    if is_mock_col:
        where_mock = f"AND COALESCE({is_mock_col}, false) = false"

    created_expr = created_col if created_col else "NULL"
    bookmaker_expr = f"{bookmaker_col}::text" if bookmaker_col else "'unknown'"

    if has_json_odds:
        sql = f"""
            SELECT
                {match_id_col} AS match_id,
                {created_expr} AS created_at,
                {bookmaker_expr} AS bookmaker,
                {odds_data_col}::text AS odds_data_text,
                NULL::float AS home_odds,
                NULL::float AS draw_odds,
                NULL::float AS away_odds
            FROM odds_snapshots
            WHERE {odds_data_col} IS NOT NULL
              {where_mock}
        """
    else:
        sql = f"""
            SELECT
                {match_id_col} AS match_id,
                {created_expr} AS created_at,
                {bookmaker_expr} AS bookmaker,
                NULL::text AS odds_data_text,
                {home_odds_col} AS home_odds,
                {draw_odds_col} AS draw_odds,
                {away_odds_col} AS away_odds
            FROM odds_snapshots
            WHERE {home_odds_col} IS NOT NULL
              AND {draw_odds_col} IS NOT NULL
              AND {away_odds_col} IS NOT NULL
              {where_mock}
        """

    rows = session.execute(text(sql)).mappings().all()

    def odds_from_row(r):
        if r.get("odds_data_text"):
            return extract_h2h_odds_from_json_text(r.get("odds_data_text"))

        return (
            safe_float(r.get("home_odds")),
            safe_float(r.get("draw_odds")),
            safe_float(r.get("away_odds")),
        )

    def dt_gt(a, b):
        if a is None or b is None:
            return False
        try:
            return a > b
        except TypeError:
            a2 = a.replace(tzinfo=None) if getattr(a, "tzinfo", None) else a
            b2 = b.replace(tzinfo=None) if getattr(b, "tzinfo", None) else b
            return a2 > b2

    by_match_bookmaker = {}
    rows_after_kickoff_skipped = 0
    rows_without_timing = 0
    rows_timing_compare_errors = 0
    rows_after_reference_skipped = 0
    rows_without_reference_timing = 0
    rows_reference_compare_errors = 0

    reference_times_by_match = reference_times_by_match or {}

    for r in rows:
        mid = r["match_id"]
        if mid not in matches_by_id:
            continue

        match_item = matches_by_id[mid]
        kickoff_at = match_item.get("kickoff_at")
        created_at = r["created_at"]

        if created_at and kickoff_at:
            try:
                if dt_gt(created_at, kickoff_at):
                    rows_after_kickoff_skipped += 1
                    continue
            except Exception:
                rows_timing_compare_errors += 1
        else:
            rows_without_timing += 1

        if reference_times_by_match:
            reference_time = reference_times_by_match.get(mid)

            if created_at and reference_time:
                try:
                    if dt_gt(created_at, reference_time):
                        rows_after_reference_skipped += 1
                        continue
                except Exception:
                    rows_reference_compare_errors += 1
            else:
                rows_without_reference_timing += 1
                continue

        extracted = odds_from_row(r)
        if not extracted:
            continue

        home_odds, draw_odds, away_odds = extracted
        fp = fair_probs_from_odds(home_odds, draw_odds, away_odds)
        if not fp:
            continue

        bookmaker = r["bookmaker"] or "unknown"
        key = (mid, bookmaker)
        prev = by_match_bookmaker.get(key)

        item = {
            "created_at": created_at,
            "probs": fp["probs"],
            "odds": fp["odds"],
            "overround": fp["overround"],
        }

        if prev is None:
            by_match_bookmaker[key] = item
        else:
            if created_at and prev["created_at"] and dt_gt(created_at, prev["created_at"]):
                by_match_bookmaker[key] = item
            elif created_at and not prev["created_at"]:
                by_match_bookmaker[key] = item

    grouped = defaultdict(list)
    for (mid, bookmaker), item in by_match_bookmaker.items():
        grouped[mid].append(item)

    consensus = {}

    for mid, items in grouped.items():
        probs = normalize_probs([
            median_or_none([x["probs"][0] for x in items]),
            median_or_none([x["probs"][1] for x in items]),
            median_or_none([x["probs"][2] for x in items]),
        ])

        odds = [
            median_or_none([x["odds"][0] for x in items]),
            median_or_none([x["odds"][1] for x in items]),
            median_or_none([x["odds"][2] for x in items]),
        ]

        if not probs or any(o is None for o in odds):
            continue

        created_values = [x["created_at"] for x in items if x["created_at"]]
        latest_snapshot_at = max(created_values) if created_values else None

        consensus[mid] = {
            "probs": probs,
            "odds": odds,
            "bookmaker_count": len(items),
            "avg_overround": mean([x["overround"] for x in items]),
            "latest_snapshot_at": latest_snapshot_at,
        }

    meta = {
        "columns": cols,
        "name": consensus_name,
        "mode": "json_odds_data" if has_json_odds else "flat_columns",
        "match_id_col": match_id_col,
        "created_col": created_col,
        "bookmaker_col": bookmaker_col,
        "odds_data_col": odds_data_col,
        "home_odds_col": home_odds_col,
        "draw_odds_col": draw_odds_col,
        "away_odds_col": away_odds_col,
        "is_mock_col": is_mock_col,
        "raw_rows_read": len(rows),
        "pre_match_only": True,
        "reference_limited": bool(reference_times_by_match),
        "reference_times_count": len(reference_times_by_match),
        "rows_after_kickoff_skipped": rows_after_kickoff_skipped,
        "rows_without_timing": rows_without_timing,
        "rows_timing_compare_errors": rows_timing_compare_errors,
        "rows_after_reference_skipped": rows_after_reference_skipped,
        "rows_without_reference_timing": rows_without_reference_timing,
        "rows_reference_compare_errors": rows_reference_compare_errors,
        "matches_with_consensus": len(consensus),
    }

    return consensus, meta
def load_odds_consensus(session, tables, matches_by_id):
    return _build_odds_consensus_from_snapshots(
        session=session,
        tables=tables,
        matches_by_id=matches_by_id,
        consensus_name="latest_pre_match_consensus",
    )


def build_closing_odds_consensus(session, tables, matches_by_id):
    # ВАЖНО: get_tables(session) возвращает list[str], не dict.
    # Поэтому проверяем наличие таблицы через `"odds_snapshots" in tables`.
    if "odds_snapshots" not in tables:
        return {}, {"error": "table odds_snapshots not found"}

    return _build_odds_consensus_from_snapshots(
        session=session,
        tables=tables,
        matches_by_id=matches_by_id,
        consensus_name="closing_latest_pre_kickoff_consensus",
    )



def build_entry_odds_consensus(session, tables, matches_by_id, predictions):
    """
    Entry odds для value simulation.

    Берём последнюю линию, доступную на момент prediction.created_at.
    Это убирает lookahead bias, когда value simulation использует latest pre-kickoff
    как будто это линия входа.
    """
    if "odds_snapshots" not in tables:
        return {}, {"error": "table odds_snapshots not found"}

    reference_times_by_match = {
        mid: item.get("created_at")
        for mid, item in (predictions or {}).items()
        if item.get("created_at") is not None
    }

    if not reference_times_by_match:
        return {}, {
            "error": "no prediction created_at timestamps available for entry odds consensus",
            "matches_with_consensus": 0,
        }

    return _build_odds_consensus_from_snapshots(
        session=session,
        tables=tables,
        matches_by_id=matches_by_id,
        consensus_name="entry_latest_before_prediction_consensus",
        reference_times_by_match=reference_times_by_match,
    )

def detect_prediction_table(session, tables):
    candidates = [
        "model_predictions",
        "ml_predictions",
        "match_predictions",
        "predictions",
    ]

    for table in candidates:
        if table not in tables:
            continue

        cols = get_columns(session, table)
        match_id_col = pick(cols, ["match_id", "fixture_id"])
        home_prob_col = pick(cols, [
            "home_win_prob", "prob_home", "home_prob", "p_home", "home_probability"
        ])
        draw_prob_col = pick(cols, [
            "draw_prob", "prob_draw", "p_draw", "draw_probability"
        ])
        away_prob_col = pick(cols, [
            "away_win_prob", "prob_away", "away_prob", "p_away", "away_probability"
        ])
        created_col = pick(cols, ["created_at", "updated_at", "prediction_at"])
        source_col = pick(cols, ["source", "prediction_source"])

        if match_id_col and home_prob_col and draw_prob_col and away_prob_col:
            return {
                "table": table,
                "columns": cols,
                "match_id_col": match_id_col,
                "home_prob_col": home_prob_col,
                "draw_prob_col": draw_prob_col,
                "away_prob_col": away_prob_col,
                "created_col": created_col,
                "source_col": source_col,
            }

    return None


def load_predictions(session, pred_meta, matches_by_id, source_filter=None):
    if not pred_meta:
        return {}

    table = pred_meta["table"]
    match_id_col = pred_meta["match_id_col"]
    hp = pred_meta["home_prob_col"]
    dp = pred_meta["draw_prob_col"]
    ap = pred_meta["away_prob_col"]
    created_col = pred_meta["created_col"]
    source_col = pred_meta.get("source_col")

    created_expr = created_col if created_col else "NULL"

    sql = f"""
        SELECT
            {match_id_col} AS match_id,
            {created_expr} AS created_at,
            {hp} AS home_prob,
            {dp} AS draw_prob,
            {ap} AS away_prob
        FROM {table}
        WHERE {hp} IS NOT NULL
          AND {dp} IS NOT NULL
          AND {ap} IS NOT NULL
    """

    params = {}
    if source_filter and source_col:
        sql += f" AND {source_col} = :source_filter"
        params["source_filter"] = source_filter

    rows = session.execute(text(sql), params).mappings().all()

    def dt_gt(a, b):
        if a is None or b is None:
            return False
        try:
            return a > b
        except TypeError:
            a2 = a.replace(tzinfo=None) if getattr(a, "tzinfo", None) else a
            b2 = b.replace(tzinfo=None) if getattr(b, "tzinfo", None) else b
            return a2 > b2

    latest = {}
    for r in rows:
        mid = r["match_id"]
        if mid not in matches_by_id:
            continue

        created_at = r["created_at"]
        kickoff_at = matches_by_id[mid].get("kickoff_at")

        # Для честного value/CLV latest prediction после kickoff использовать нельзя.
        if created_at and kickoff_at:
            try:
                if dt_gt(created_at, kickoff_at):
                    continue
            except Exception:
                pass

        probs = normalize_probs([r["home_prob"], r["draw_prob"], r["away_prob"]])
        if not probs:
            continue

        prev = latest.get(mid)
        item = {
            "created_at": created_at,
            "probs": probs,
        }

        if prev is None:
            latest[mid] = item
        else:
            if created_at and prev["created_at"] and dt_gt(created_at, prev["created_at"]):
                latest[mid] = item
            elif created_at and not prev["created_at"]:
                latest[mid] = item

    return latest
def make_blended_predictions(predictions, odds_consensus, blend_alpha):
    blended = {}

    for mid, pred_item in predictions.items():
        if mid not in odds_consensus:
            continue

        probs = blend_probs(
            model_probs=pred_item.get("probs"),
            market_probs=odds_consensus[mid].get("probs"),
            alpha=blend_alpha,
        )
        if not probs:
            continue

        blended[mid] = {
            "created_at": pred_item.get("created_at"),
            "probs": probs,
            "model_probs": pred_item.get("probs"),
            "market_probs": odds_consensus[mid].get("probs"),
            "blend_alpha": blend_alpha,
        }

    return blended


def build_probability_records(matches, probability_by_match, source_name):
    records = []
    for m in matches:
        mid = m["match_id"]
        if mid not in probability_by_match:
            continue

        item = probability_by_match[mid]
        probs = item["probs"]
        y = m["y"]
        pred = max(range(3), key=lambda i: probs[i])
        confidence = probs[pred]

        records.append({
            "source": source_name,
            "match_id": mid,
            "league": m["league"],
            "y": y,
            "pred": pred,
            "confidence": confidence,
            "confidence_bucket": bucket_value(confidence, [
                ("0.00-0.40", 0.00, 0.40),
                ("0.40-0.50", 0.40, 0.50),
                ("0.50-0.60", 0.50, 0.60),
                ("0.60-0.70", 0.60, 0.70),
                ("0.70-0.80", 0.70, 0.80),
                ("0.80-1.01", 0.80, 1.01),
            ]),
            "logloss": logloss(probs, y),
            "brier": brier(probs, y),
        })

    return records


def apply_max_bets_per_league_kickoff(bets, max_bets_per_league_kickoff):
    if not max_bets_per_league_kickoff or max_bets_per_league_kickoff <= 0:
        return bets

    grouped = defaultdict(list)
    for b in bets:
        key = (b.get("league", "UNKNOWN"), b.get("kickoff_group", "unknown"))
        grouped[key].append(b)

    filtered = []
    for key, items in grouped.items():
        items = sorted(items, key=lambda x: (x.get("ev") or 0.0, x.get("edge") or 0.0), reverse=True)
        filtered.extend(items[:max_bets_per_league_kickoff])

    return sorted(filtered, key=lambda x: (str(x.get("league")), str(x.get("kickoff_group")), -(x.get("ev") or 0.0)))


def build_value_bets(
    matches,
    predictions,
    odds_consensus,
    min_ev,
    min_edge,
    min_bookmakers,
    max_overround,
    min_odds,
    max_odds,
    stake,
    max_ev=None,
    max_edge=None,
    max_bets_per_league_kickoff=0,
    strategy_name="model",
):
    bets = []
    matches_by_id = {m["match_id"]: m for m in matches}

    for mid, pred_item in predictions.items():
        if mid not in odds_consensus or mid not in matches_by_id:
            continue

        m = matches_by_id[mid]
        pred_probs = pred_item["probs"]
        market = odds_consensus[mid]
        market_probs = market["probs"]
        odds = market["odds"]

        if market["bookmaker_count"] < min_bookmakers:
            continue
        if market["avg_overround"] and market["avg_overround"] > max_overround:
            continue

        candidates = []
        for i in range(3):
            o = odds[i]
            if o is None:
                continue
            if o < min_odds or o > max_odds:
                continue

            ev = pred_probs[i] * o - 1.0
            edge = pred_probs[i] - market_probs[i]

            if ev < min_ev:
                continue
            if edge < min_edge:
                continue
            if max_ev is not None and ev > max_ev:
                continue
            if max_edge is not None and edge > max_edge:
                continue

            candidates.append({
                "outcome_idx": i,
                "outcome": OUTCOME_NAMES[i],
                "odds": o,
                "ev": ev,
                "edge": edge,
                "pred_prob": pred_probs[i],
                "market_prob": market_probs[i],
            })

        if not candidates:
            continue

        best = max(candidates, key=lambda x: (x["ev"], x["edge"]))
        won = best["outcome_idx"] == m["y"]
        profit = stake * (best["odds"] - 1.0) if won else -stake

        bets.append({
            "strategy": strategy_name,
            "match_id": mid,
            "league": m["league"],
            "kickoff_at": m.get("kickoff_at"),
            "kickoff_group": kickoff_group_key(m.get("kickoff_at")),
            "outcome_idx": best["outcome_idx"],
            "outcome": best["outcome"],
            "odds": best["odds"],
            "odds_bucket": bucket_value(best["odds"], [
                ("1.00-1.50", 1.00, 1.50),
                ("1.50-2.00", 1.50, 2.00),
                ("2.00-3.00", 2.00, 3.00),
                ("3.00-5.00", 3.00, 5.00),
                ("5.00-100", 5.00, 100.0),
            ]),
            "ev": best["ev"],
            "edge": best["edge"],
            "edge_bucket": bucket_value(best["edge"], [
                ("0.00-0.03", 0.00, 0.03),
                ("0.03-0.05", 0.03, 0.05),
                ("0.05-0.08", 0.05, 0.08),
                ("0.08-0.12", 0.08, 0.12),
                ("0.12-1.00", 0.12, 1.00),
            ]),
            "pred_prob": best["pred_prob"],
            "prob_bucket": bucket_value(best["pred_prob"], [
                ("0.00-0.35", 0.00, 0.35),
                ("0.35-0.45", 0.35, 0.45),
                ("0.45-0.55", 0.45, 0.55),
                ("0.55-0.65", 0.55, 0.65),
                ("0.65-1.00", 0.65, 1.00),
            ]),
            "market_prob": best["market_prob"],
            "bookmaker_count": market["bookmaker_count"],
            "overround": market["avg_overround"],
            "stake": stake,
            "profit": profit,
            "won": won,
        })

    return apply_max_bets_per_league_kickoff(bets, max_bets_per_league_kickoff)


def attach_clv_to_bets(bets, closing_odds_consensus):
    def hours_before_kickoff(kickoff_at, snapshot_at):
        if not kickoff_at or not snapshot_at:
            return None
        try:
            return (kickoff_at - snapshot_at).total_seconds() / 3600.0
        except TypeError:
            try:
                k = kickoff_at.replace(tzinfo=None) if getattr(kickoff_at, "tzinfo", None) else kickoff_at
                s = snapshot_at.replace(tzinfo=None) if getattr(snapshot_at, "tzinfo", None) else snapshot_at
                return (k - s).total_seconds() / 3600.0
            except Exception:
                return None
        except Exception:
            return None

    for b in bets:
        b["closing_odds"] = None
        b["closing_prob"] = None
        b["closing_edge"] = None
        b["clv"] = None
        b["clv_bucket"] = "unknown"
        b["closing_snapshot_at"] = None
        b["closing_hours_before_kickoff"] = None
        b["closing_age_bucket"] = "unknown"

        mid = b.get("match_id")
        outcome_idx = b.get("outcome_idx")

        if mid not in closing_odds_consensus or outcome_idx is None:
            continue

        closing = closing_odds_consensus[mid]
        closing_odds_list = closing.get("odds") or []
        closing_probs = closing.get("probs") or []

        if outcome_idx >= len(closing_odds_list) or outcome_idx >= len(closing_probs):
            continue

        closing_odds = safe_float(closing_odds_list[outcome_idx])
        closing_prob = safe_float(closing_probs[outcome_idx])
        entry_odds = safe_float(b.get("odds"))
        model_prob = safe_float(
            b.get("pred_prob")
            or b.get("prob")
            or b.get("model_prob")
            or b.get("prediction_prob")
        )

        if not closing_odds or not entry_odds or closing_odds <= 1 or entry_odds <= 1:
            continue

        closing_edge = None
        if model_prob is not None and closing_prob is not None:
            closing_edge = model_prob - closing_prob

        # Decimal odds CLV:
        # положительный CLV означает, что entry odds лучше closing odds.
        clv = (entry_odds / closing_odds) - 1.0

        b["closing_odds"] = closing_odds
        b["closing_prob"] = closing_prob
        b["closing_edge"] = closing_edge
        b["clv"] = clv

        latest_snapshot_at = closing.get("latest_snapshot_at")
        kickoff_at = b.get("kickoff_at")
        b["closing_snapshot_at"] = latest_snapshot_at

        hours_before = hours_before_kickoff(kickoff_at, latest_snapshot_at)
        b["closing_hours_before_kickoff"] = hours_before

        if hours_before is not None:
            if hours_before < 0:
                b["closing_age_bucket"] = "after_kickoff"
            else:
                b["closing_age_bucket"] = bucket_value(hours_before, [
                    ("<=1h", 0.0, 1.0),
                    ("1-3h", 1.0, 3.0),
                    ("3-6h", 3.0, 6.0),
                    ("6-12h", 6.0, 12.0),
                    ("12-24h", 12.0, 24.0),
                    (">24h", 24.0, 100000.0),
                ])

        b["clv_bucket"] = bucket_value(clv, [
            ("<-10%", -100000.0, -0.10),
            ("-10%..-5%", -0.10, -0.05),
            ("-5%..-2%", -0.05, -0.02),
            ("-2%..0%", -0.02, 0.0),
            ("0%..2%", 0.0, 0.02),
            ("2%..5%", 0.02, 0.05),
            ("5%..10%", 0.05, 0.10),
            (">10%", 0.10, 100000.0),
        ])
def append_value_section(lines, title, value_bets):
    lines.append("")
    lines.append(f"## {title}")
    lines.append("")

    if value_bets:
        stake_total = sum(b["stake"] for b in value_bets)
        profit_total = sum(b["profit"] for b in value_bets)
        wins = sum(1 for b in value_bets if b["won"])
        roi = profit_total / stake_total if stake_total else None
        clv_summary = summarize_clv(value_bets)

        lines.append(md_table(
            ["Metric", "Value"],
            [
                ["bets", len(value_bets)],
                ["winrate", pct(wins / len(value_bets) if value_bets else None)],
                ["stake_total", fmt(stake_total, 2)],
                ["profit_total", fmt(profit_total, 2)],
                ["roi", pct(roi)],
                ["avg_ev", pct(mean([b["ev"] for b in value_bets]))],
                ["avg_edge", pct(mean([b["edge"] for b in value_bets]))],
                ["bets_with_clv", clv_summary["bets_with_clv"]],
                ["avg_clv", pct(clv_summary["avg_clv"])],
                ["median_clv", pct(clv_summary["median_clv"])],
                ["positive_clv_rate", pct(clv_summary["positive_clv_rate"])],
                ["avg_closing_edge", pct(clv_summary["avg_closing_edge"])],
            ],
        ))

        lines.append("")
        lines.append("### Value by league")
        lines.append("")
        lines.append(md_table(
            ["League", "Bets", "Winrate", "ROI", "Profit", "Avg EV", "Avg Edge"],
            summarize_bets_by(value_bets, "league"),
        ))

        lines.append("")
        lines.append("### Value by odds bucket")
        lines.append("")
        lines.append(md_table(
            ["Odds bucket", "Bets", "Winrate", "ROI", "Profit", "Avg EV", "Avg Edge"],
            summarize_bets_by(value_bets, "odds_bucket"),
        ))

        lines.append("")
        lines.append("### Value by edge bucket")
        lines.append("")
        lines.append(md_table(
            ["Edge bucket", "Bets", "Winrate", "ROI", "Profit", "Avg EV", "Avg Edge"],
            summarize_bets_by(value_bets, "edge_bucket"),
        ))

        lines.append("")
        lines.append("### Value by probability bucket")
        lines.append("")
        lines.append(md_table(
            ["Probability bucket", "Bets", "Winrate", "ROI", "Profit", "Avg EV", "Avg Edge"],
            summarize_bets_by(value_bets, "prob_bucket"),
        ))

        lines.append("")
        lines.append("### CLV by league")
        lines.append("")
        lines.append(md_table(
            ["League", "Bets with CLV", "Avg CLV", "Median CLV", "Positive CLV Rate", "Avg Closing Edge"],
            summarize_clv_by_group(value_bets, "league"),
        ))

        lines.append("")
        lines.append("### CLV by CLV bucket")
        lines.append("")
        lines.append(md_table(
            ["CLV bucket", "Bets with CLV", "Avg CLV", "Median CLV", "Positive CLV Rate", "Avg Closing Edge"],
            summarize_clv_by_group(value_bets, "clv_bucket"),
        ))

        lines.append("")
        lines.append("### CLV by closing snapshot age")
        lines.append("")
        lines.append(md_table(
            ["Closing age", "Bets with CLV", "Avg CLV", "Median CLV", "Positive CLV Rate", "Avg Closing Edge"],
            summarize_clv_by_group(value_bets, "closing_age_bucket"),
        ))
    else:
        lines.append("_No value bets simulated._")
        lines.append("")
        lines.append("Возможные причины:")
        lines.append("")
        lines.append("- нет исторических model predictions в БД;")
        lines.append("- нет h2h odds для завершённых матчей;")
        lines.append("- фильтры `min_ev`, `min_edge`, `min_bookmakers`, `max_overround` слишком строгие;")
        lines.append("- predictions сейчас хранятся только в Redis и не могут быть исторически оценены.")


def append_overlap_section(lines, title, market_records, challenger_records, challenger_name):
    lines.append("")
    lines.append(f"## {title}")
    lines.append("")

    if market_records and challenger_records:
        market_agg = aggregate_group(market_records)
        challenger_agg = aggregate_group(challenger_records)

        lines.append(md_table(
            ["Metric", "Market", challenger_name, f"{challenger_name} - Market"],
            [
                ["N", market_agg["n"], challenger_agg["n"], ""],
                [
                    "Accuracy",
                    pct(market_agg["accuracy"]),
                    pct(challenger_agg["accuracy"]),
                    pct(
                        challenger_agg["accuracy"] - market_agg["accuracy"]
                        if challenger_agg["accuracy"] is not None and market_agg["accuracy"] is not None
                        else None
                    ),
                ],
                [
                    "LogLoss",
                    fmt(market_agg["logloss"]),
                    fmt(challenger_agg["logloss"]),
                    fmt(
                        challenger_agg["logloss"] - market_agg["logloss"]
                        if challenger_agg["logloss"] is not None and market_agg["logloss"] is not None
                        else None
                    ),
                ],
                [
                    "Brier",
                    fmt(market_agg["brier"]),
                    fmt(challenger_agg["brier"]),
                    fmt(
                        challenger_agg["brier"] - market_agg["brier"]
                        if challenger_agg["brier"] is not None and market_agg["brier"] is not None
                        else None
                    ),
                ],
            ],
        ))
    else:
        lines.append("_No overlap available._")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default=os.getenv("QUALITY_SOURCE", ""))
    parser.add_argument("--league-include", default=os.getenv("QUALITY_LEAGUE_INCLUDE", ""))
    parser.add_argument("--league-exclude", default=os.getenv("QUALITY_LEAGUE_EXCLUDE", ""))
    parser.add_argument("--min-ev", type=float, default=float(os.getenv("QUALITY_MIN_EV", "0.04")))
    parser.add_argument("--max-ev", type=float, default=float(os.getenv("QUALITY_MAX_EV", "999")))
    parser.add_argument("--min-edge", type=float, default=float(os.getenv("QUALITY_MIN_EDGE", "0.03")))
    parser.add_argument("--max-edge", type=float, default=float(os.getenv("QUALITY_MAX_EDGE", "999")))
    parser.add_argument("--min-bookmakers", type=int, default=int(os.getenv("QUALITY_MIN_BOOKMAKERS", "2")))
    parser.add_argument("--max-overround", type=float, default=float(os.getenv("QUALITY_MAX_OVERROUND", "1.10")))
    parser.add_argument("--min-odds", type=float, default=float(os.getenv("QUALITY_MIN_ODDS", "1.60")))
    parser.add_argument("--max-odds", type=float, default=float(os.getenv("QUALITY_MAX_ODDS", "5.50")))
    parser.add_argument("--stake", type=float, default=float(os.getenv("QUALITY_STAKE", "100")))
    parser.add_argument("--blend-alpha", type=float, default=float(os.getenv("QUALITY_BLEND_ALPHA", "0.55")))
    parser.add_argument(
        "--max-bets-per-league-kickoff",
        type=int,
        default=int(os.getenv("QUALITY_MAX_BETS_PER_LEAGUE_KICKOFF", "0")),
    )
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    session = get_session()

    try:
        tables = get_tables(session)

        matches, matches_meta = load_matches(session, tables)

        include_leagues = parse_csv_set(args.league_include)
        exclude_leagues = parse_csv_set(args.league_exclude)
        matches = filter_matches_by_league(
            matches,
            include_leagues=include_leagues,
            exclude_leagues=exclude_leagues,
        )

        matches_by_id = {m["match_id"]: m for m in matches}

        odds_consensus, odds_meta = load_odds_consensus(session, tables, matches_by_id)
        closing_odds_consensus, closing_odds_meta = build_closing_odds_consensus(session, tables, matches_by_id)

        pred_meta = detect_prediction_table(session, tables)
        predictions = load_predictions(
            session,
            pred_meta,
            matches_by_id,
            source_filter=args.source.strip() or None,
        ) if pred_meta else {}

        entry_odds_consensus, entry_odds_meta = build_entry_odds_consensus(
            session=session,
            tables=tables,
            matches_by_id=matches_by_id,
            predictions=predictions,
        ) if predictions else ({}, {"info": "no predictions, entry odds consensus not built"})

        blended_predictions = make_blended_predictions(
            predictions=predictions,
            odds_consensus=entry_odds_consensus,
            blend_alpha=args.blend_alpha,
        ) if predictions and entry_odds_consensus else {}

        market_records = build_probability_records(matches, odds_consensus, "market")
        model_records = build_probability_records(matches, predictions, "model") if predictions else []
        blended_records = build_probability_records(matches, blended_predictions, "blended") if blended_predictions else []

        overlap_ids = set(odds_consensus.keys()) & set(predictions.keys()) if predictions else set()
        overlap_matches = [m for m in matches if m["match_id"] in overlap_ids]
        overlap_market_records = build_probability_records(overlap_matches, odds_consensus, "market") if overlap_matches else []
        overlap_model_records = build_probability_records(overlap_matches, predictions, "model") if overlap_matches and predictions else []

        overlap_blended_ids = set(odds_consensus.keys()) & set(blended_predictions.keys()) if blended_predictions else set()
        overlap_blended_matches = [m for m in matches if m["match_id"] in overlap_blended_ids]
        overlap_blended_market_records = build_probability_records(overlap_blended_matches, odds_consensus, "market") if overlap_blended_matches else []
        overlap_blended_records = build_probability_records(overlap_blended_matches, blended_predictions, "blended") if overlap_blended_matches and blended_predictions else []

        value_bets = []
        if predictions and entry_odds_consensus:
            value_bets = build_value_bets(
                matches=matches,
                predictions=predictions,
                odds_consensus=entry_odds_consensus,
                min_ev=args.min_ev,
                min_edge=args.min_edge,
                min_bookmakers=args.min_bookmakers,
                max_overround=args.max_overround,
                min_odds=args.min_odds,
                max_odds=args.max_odds,
                stake=args.stake,
                max_ev=None if args.max_ev >= 999 else args.max_ev,
                max_edge=None if args.max_edge >= 999 else args.max_edge,
                max_bets_per_league_kickoff=args.max_bets_per_league_kickoff,
                strategy_name="model",
            )
            attach_clv_to_bets(value_bets, closing_odds_consensus)

        blended_value_bets = []
        if blended_predictions and entry_odds_consensus:
            blended_value_bets = build_value_bets(
                matches=matches,
                predictions=blended_predictions,
                odds_consensus=entry_odds_consensus,
                min_ev=args.min_ev,
                min_edge=args.min_edge,
                min_bookmakers=args.min_bookmakers,
                max_overround=args.max_overround,
                min_odds=args.min_odds,
                max_odds=args.max_odds,
                stake=args.stake,
                max_ev=None if args.max_ev >= 999 else args.max_ev,
                max_edge=None if args.max_edge >= 999 else args.max_edge,
                max_bets_per_league_kickoff=args.max_bets_per_league_kickoff,
                strategy_name="blended",
            )
            attach_clv_to_bets(blended_value_bets, closing_odds_consensus)

        lines = []
        lines.append("# QuantBet Quality Report")
        lines.append("")
        lines.append(f"Generated UTC: `{datetime.now(timezone.utc).isoformat()}`")
        lines.append("")
        lines.append("## Parameters")
        lines.append("")
        lines.append(md_table(
            ["Parameter", "Value"],
            [
                ["source", args.source.strip() or "all/latest"],
                ["league_include", args.league_include.strip() or "all"],
                ["league_exclude", args.league_exclude.strip() or "none"],
                ["min_ev", pct(args.min_ev)],
                ["max_ev", "none" if args.max_ev >= 999 else pct(args.max_ev)],
                ["min_edge", pct(args.min_edge)],
                ["max_edge", "none" if args.max_edge >= 999 else pct(args.max_edge)],
                ["min_bookmakers", args.min_bookmakers],
                ["max_overround", fmt(args.max_overround)],
                ["min_odds", fmt(args.min_odds)],
                ["max_odds", fmt(args.max_odds)],
                ["flat_stake", fmt(args.stake, 2)],
                ["blend_alpha", fmt(args.blend_alpha)],
                ["max_bets_per_league_kickoff", args.max_bets_per_league_kickoff or "none"],
            ],
        ))

        lines.append("")
        lines.append("## Data coverage")
        lines.append("")
        lines.append(md_table(
            ["Metric", "Value"],
            [
                ["tables_count", len(tables)],
                ["finished_matches", len(matches)],
                ["matches_with_h2h_odds_consensus", len(odds_consensus)],
                ["matches_with_entry_odds_consensus", len(entry_odds_consensus)],
                ["matches_with_closing_consensus", len(closing_odds_consensus)],
                ["market_metric_records", len(market_records)],
                ["prediction_table", pred_meta["table"] if pred_meta else "NOT FOUND"],
                ["matches_with_model_predictions", len(predictions)],
                ["model_metric_records", len(model_records)],
                ["matches_with_blended_predictions", len(blended_predictions)],
                ["blended_metric_records", len(blended_records)],
                ["value_bets_found", len(value_bets)],
                ["blended_value_bets_found", len(blended_value_bets)],
            ],
        ))

        lines.append("")
        lines.append("## Detected schema")
        lines.append("")
        lines.append("### matches")
        lines.append("")
        lines.append("```text")
        lines.append(str(matches_meta))
        lines.append("```")
        lines.append("")
        lines.append("### odds_snapshots")
        lines.append("")
        lines.append("```text")
        lines.append(str(odds_meta))
        lines.append("```")
        lines.append("")
        lines.append("### entry odds consensus")
        lines.append("")
        lines.append("```text")
        lines.append(str(entry_odds_meta))
        lines.append("```")

        lines.append("")
        lines.append("### closing odds consensus")
        lines.append("")
        lines.append("```text")
        lines.append(str(closing_odds_meta))
        lines.append("```")
        lines.append("")
        lines.append("### predictions")
        lines.append("")
        lines.append("```text")
        lines.append(str(pred_meta) if pred_meta else "Prediction table not found. Скорее всего, исторические ML-прогнозы сейчас не сохраняются в БД.")
        lines.append("```")

        lines.append("")
        lines.append("## Match coverage by league")
        lines.append("")
        by_league_matches = defaultdict(list)
        for m in matches:
            by_league_matches[m["league"]].append(m)

        coverage_rows = []
        for league, items in sorted(by_league_matches.items(), key=lambda x: str(x[0])):
            ids = {x["match_id"] for x in items}
            odds_n = sum(1 for mid in ids if mid in odds_consensus)
            closing_n = sum(1 for mid in ids if mid in closing_odds_consensus)
            pred_n = sum(1 for mid in ids if mid in predictions)
            blended_n = sum(1 for mid in ids if mid in blended_predictions)
            coverage_rows.append([
                league,
                len(items),
                odds_n,
                pct(odds_n / len(items) if items else None),
                closing_n,
                pct(closing_n / len(items) if items else None),
                pred_n,
                pct(pred_n / len(items) if items else None),
                blended_n,
                pct(blended_n / len(items) if items else None),
            ])

        lines.append(md_table(
            [
                "League",
                "Finished matches",
                "With odds",
                "Odds coverage",
                "With closing",
                "Closing coverage",
                "With predictions",
                "Prediction coverage",
                "With blended",
                "Blended coverage",
            ],
            coverage_rows,
        ))

        lines.append("")
        lines.append("## Market baseline quality by league")
        lines.append("")
        if market_records:
            lines.append(md_table(
                ["League", "N", "Accuracy", "LogLoss", "Brier"],
                summarize_metrics_by(market_records, "league"),
            ))
        else:
            lines.append("_No market records available._")

        lines.append("")
        lines.append("## Market calibration by confidence bucket")
        lines.append("")
        if market_records:
            lines.append(md_table(
                ["Confidence bucket", "N", "Accuracy", "LogLoss", "Brier"],
                summarize_metrics_by(market_records, "confidence_bucket"),
            ))
        else:
            lines.append("_No market records available._")

        lines.append("")
        lines.append("## Model quality by league")
        lines.append("")
        if model_records:
            lines.append(md_table(
                ["League", "N", "Accuracy", "LogLoss", "Brier"],
                summarize_metrics_by(model_records, "league"),
            ))
        else:
            lines.append("_No historical model prediction records found. Нужна запись прогнозов в БД или интеграция с backtest_engine._")

        lines.append("")
        lines.append("## Model calibration by confidence bucket")
        lines.append("")
        if model_records:
            lines.append(md_table(
                ["Confidence bucket", "N", "Accuracy", "LogLoss", "Brier"],
                summarize_metrics_by(model_records, "confidence_bucket"),
            ))
        else:
            lines.append("_No historical model prediction records found._")

        lines.append("")
        lines.append("## Blended quality by league")
        lines.append("")
        if blended_records:
            lines.append(md_table(
                ["League", "N", "Accuracy", "LogLoss", "Brier"],
                summarize_metrics_by(blended_records, "league"),
            ))
        else:
            lines.append("_No blended records available. Need both market odds and model predictions._")

        lines.append("")
        lines.append("## Blended calibration by confidence bucket")
        lines.append("")
        if blended_records:
            lines.append(md_table(
                ["Confidence bucket", "N", "Accuracy", "LogLoss", "Brier"],
                summarize_metrics_by(blended_records, "confidence_bucket"),
            ))
        else:
            lines.append("_No blended records available._")

        append_overlap_section(
            lines=lines,
            title="Model vs Market overlap",
            market_records=overlap_market_records,
            challenger_records=overlap_model_records,
            challenger_name="Model",
        )

        append_overlap_section(
            lines=lines,
            title="Blended vs Market overlap",
            market_records=overlap_blended_market_records,
            challenger_records=overlap_blended_records,
            challenger_name="Blended",
        )

        append_value_section(lines, "Value simulation", value_bets)
        append_value_section(lines, "Blended value simulation", blended_value_bets)

        lines.append("")
        lines.append("## CLV analysis")
        lines.append("")
        if value_bets or blended_value_bets:
            model_clv = summarize_clv(value_bets)
            blended_clv = summarize_clv(blended_value_bets)
            lines.append(md_table(
                ["Metric", "Model value", "Blended value"],
                [
                    ["bets_with_clv", model_clv["bets_with_clv"], blended_clv["bets_with_clv"]],
                    ["avg_clv", pct(model_clv["avg_clv"]), pct(blended_clv["avg_clv"])],
                    ["median_clv", pct(model_clv["median_clv"]), pct(blended_clv["median_clv"])],
                    ["positive_clv_rate", pct(model_clv["positive_clv_rate"]), pct(blended_clv["positive_clv_rate"])],
                    ["avg_closing_edge", pct(model_clv["avg_closing_edge"]), pct(blended_clv["avg_closing_edge"])],
                ],
            ))
        else:
            lines.append("_No bets available for CLV analysis._")

        lines.append("")
        lines.append("## Interpretation")
        lines.append("")
        lines.append("Что смотреть в первую очередь:")
        lines.append("")
        lines.append("1. `Blended LogLoss` против `Market LogLoss`: если blended ниже market — модель добавляет информацию к рынку.")
        lines.append("2. `Blended vs Market overlap`: главная секция для оценки, бьём ли рынок на общей выборке.")
        lines.append("3. `CLV analysis`: положительный средний CLV и positive CLV rate выше 50% — признак, что сигналы двигаются в сторону beating closing line.")
        lines.append("4. `CLV by closing snapshot age`: если большинство closing snapshots старше 12-24h, CLV нельзя считать полноценным closing-line benchmark.")
        lines.append("5. Лиги с плохим blended/model LogLoss хуже market baseline — отключать или ужесточать фильтры.")
        lines.append("6. Если ROI положительный, но CLV отрицательный — результат может быть шумом, а не реальным edge.")
        lines.append("7. Если market baseline сильно лучше модели — нужно усиливать калибровку, feature engineering и blending с market probabilities.")

        report = "\n".join(lines)

        out_path = args.out
        if not out_path:
            Path("reports").mkdir(exist_ok=True)
            out_path = f"reports/quality_report_{now_str()}.md"

        Path(out_path).write_text(report, encoding="utf-8")

        print(report)
        print("")
        print(f"Saved report: {out_path}")

    finally:
        session.close()


if __name__ == "__main__":
    main()
