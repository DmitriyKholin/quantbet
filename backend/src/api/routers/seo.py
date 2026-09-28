import math
import re
import unicodedata
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.analysis.ml_model import get_cached_predictions
from src.db.models import League, Match, OddsSnapshot, Team, SeoPage, SeoGenerationLog
from src.utils.logger import logger
from src.utils.time_utils import utc_now
from sqlalchemy import text

router = APIRouter(prefix="/seo", tags=["Programmatic SEO"])


# --- dynamic seo widgets routes: inserted safely ---
def _seo_dynamic_widget_payload(db: Session, widget_key: str):
    row = db.execute(
        text("""
            select widget_key, payload, source, updated_at
            from seo_dynamic_widgets
            where widget_key = :widget_key
            limit 1
        """),
        {"widget_key": widget_key},
    ).mappings().first()

    if not row:
        raise HTTPException(status_code=404, detail=f"SEO widget not found: {widget_key}")

    payload = row.get("payload") or {}
    if not isinstance(payload, dict):
        payload = {}

    return {
        "key": row.get("widget_key"),
        "source": row.get("source"),
        "updated_at": row.get("updated_at").isoformat() if row.get("updated_at") else None,
        **payload,
    }


@router.get("/world-cup-2026/groups")
def world_cup_2026_groups_widget_safe(db: Session = Depends(get_db)):
    """
    Dynamic SEO widget: World Cup 2026 groups.
    Reads data from seo_dynamic_widgets.
    """
    return _seo_dynamic_widget_payload(db, "world-cup-2026:groups")



@router.get("/world-cup-2026/playoff")
def world_cup_2026_playoff_widget_safe(db: Session = Depends(get_db)):
    """
    Dynamic SEO widget: World Cup 2026 playoff bracket.
    Reads data from seo_dynamic_widgets.
    """
    return _seo_dynamic_widget_payload(db, "world-cup-2026:playoff")


@router.get("/champions-league/table")
def champions_league_table_widget_safe(db: Session = Depends(get_db)):
    """
    Dynamic SEO widget: Champions League table/playoff.
    Reads data from seo_dynamic_widgets.
    """
    return _seo_dynamic_widget_payload(db, "champions-league:table")

# --- /dynamic seo widgets routes ---

LEAGUE_SLUGS = {
    "PL": "epl",
    "PD": "la-liga",
    "SA": "serie-a",
    "BL1": "bundesliga",
    "FL1": "ligue-1",
    "CL": "champions-league",
    "ELC": "championship",
    "DED": "eredivisie",
    "BSA": "brasileirao",
    "PPL": "primeira-liga",
    "WC": "world-cup",
    "EC": "euro",
}

MARKET_LABELS = {
    "1": "Победа хозяев",
    "X": "Ничья",
    "2": "Победа гостей",
    "home": "Победа хозяев",
    "draw": "Ничья",
    "away": "Победа гостей",
    "HOME": "Победа хозяев",
    "DRAW": "Ничья",
    "AWAY": "Победа гостей",
}


def _slugify(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9а-яё]+", "-", text, flags=re.IGNORECASE)
    text = re.sub(r"-+", "-", text).strip("-")
    return text or "item"


def _safe_float(value: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        if value is None:
            return default
        result = float(value)
        if math.isnan(result) or math.isinf(result):
            return default
        return result
    except Exception:
        return default


def _percent(value: Any) -> Optional[float]:
    num = _safe_float(value)
    if num is None:
        return None
    if num <= 1:
        return round(num * 100, 2)
    return round(num, 2)


def _prob01(value: Any) -> Optional[float]:
    num = _safe_float(value)
    if num is None:
        return None
    if num > 1:
        num = num / 100
    if num <= 0:
        return None
    return max(0.0001, min(0.9999, num))


def _fair_odd(prob: Any) -> Optional[float]:
    p = _prob01(prob)
    if not p:
        return None
    return round(1 / p, 3)


def _format_date(value: Any) -> Optional[str]:
    try:
        return pd.Timestamp(value).date().isoformat()
    except Exception:
        return None


def _to_iso(value: Any) -> Optional[str]:
    try:
        return pd.Timestamp(value).to_pydatetime().isoformat()
    except Exception:
        return None


def _split_match_name(match_name: str) -> Tuple[str, str]:
    parts = re.split(r"\s+(?:vs|v|—|-)\s+", match_name or "", maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return match_name or "Home team", "Away team"


def _match_slug(pred: Dict[str, Any]) -> str:
    match_name = pred.get("match_name") or f"{pred.get('home_team', '')} {pred.get('away_team', '')}"
    date_part = _format_date(pred.get("match_date")) or _format_date(pred.get("date")) or "upcoming"
    return f"{_slugify(match_name)}-{date_part}"


def _extract_market_odds(raw: Any) -> Dict[str, Optional[float]]:
    if not isinstance(raw, dict):
        return {"home": None, "draw": None, "away": None}

    candidates = [raw]
    for key in ("1x2", "h2h", "match_winner", "winner", "full_time_result", "odds"):
        if isinstance(raw.get(key), dict):
            candidates.append(raw[key])

    home_keys = ("home", "1", "HOME", "Home", "H", "team_home", "home_win")
    draw_keys = ("draw", "x", "X", "DRAW", "Draw", "D")
    away_keys = ("away", "2", "AWAY", "Away", "A", "team_away", "away_win")

    def pick(keys: Tuple[str, ...]) -> Optional[float]:
        for item in candidates:
            for key in keys:
                if key in item:
                    val = _safe_float(item.get(key))
                    if val and val > 1:
                        return round(val, 3)
        return None

    return {
        "home": pick(home_keys),
        "draw": pick(draw_keys),
        "away": pick(away_keys),
    }


def _latest_odds_from_db(db: Session, match_id: Optional[int]) -> Tuple[Dict[str, Optional[float]], List[Dict[str, Any]]]:
    empty = {"home": None, "draw": None, "away": None}
    if not match_id:
        return empty, []

    snapshots = (
        db.query(OddsSnapshot)
        .filter(OddsSnapshot.match_id == int(match_id))
        .order_by(OddsSnapshot.created_at.asc())
        .limit(50)
        .all()
    )

    movement: List[Dict[str, Any]] = []
    latest = empty

    for snap in snapshots:
        odds = _extract_market_odds(snap.odds_data)
        if any(v for v in odds.values()):
            latest = odds
            movement.append(
                {
                    "created_at": snap.created_at.isoformat() if snap.created_at else None,
                    "bookmaker": snap.bookmaker,
                    "home": odds.get("home"),
                    "draw": odds.get("draw"),
                    "away": odds.get("away"),
                    "is_closing": bool(snap.is_closing),
                }
            )

    return latest, movement[-12:]


def _normalize_prediction(pred: Dict[str, Any], db: Optional[Session] = None) -> Dict[str, Any]:
    match_name = pred.get("match_name") or "Football match"
    home_team, away_team = _split_match_name(match_name)

    match_id = pred.get("match_id")
    market_odds = _extract_market_odds(pred.get("bk_odds") or pred.get("market_odds") or {})
    line_movement: List[Dict[str, Any]] = []

    if db is not None:
        db_odds, line_movement = _latest_odds_from_db(db, _safe_float(match_id))
        market_odds = {
            "home": market_odds.get("home") or db_odds.get("home"),
            "draw": market_odds.get("draw") or db_odds.get("draw"),
            "away": market_odds.get("away") or db_odds.get("away"),
        }

    probabilities = {
        "home": _prob01(pred.get("prob_1") or pred.get("home_prob") or pred.get("p_home")),
        "draw": _prob01(pred.get("prob_x") or pred.get("draw_prob") or pred.get("p_draw")),
        "away": _prob01(pred.get("prob_2") or pred.get("away_prob") or pred.get("p_away")),
    }

    fair_odds = {
        "home": _fair_odd(probabilities.get("home")),
        "draw": _fair_odd(probabilities.get("draw")),
        "away": _fair_odd(probabilities.get("away")),
    }

    value_flags: Dict[str, Dict[str, Any]] = {}
    for key in ("home", "draw", "away"):
        p = probabilities.get(key)
        odd = market_odds.get(key)
        edge_pct = None
        has_value = False

        if p and odd and odd > 1:
            edge_pct = round((p * odd - 1) * 100, 2)
            has_value = edge_pct > 0

        value_flags[key] = {
            "label": {"home": "П1", "draw": "X", "away": "П2"}[key],
            "has_value": has_value,
            "edge_pct": edge_pct,
        }

    best = max(
        value_flags.items(),
        key=lambda item: item[1]["edge_pct"] if item[1]["edge_pct"] is not None else -999,
    )

    home_xg = _safe_float(pred.get("home_xg"), 0.0)
    away_xg = _safe_float(pred.get("away_xg"), 0.0)
    h_str = _safe_float(pred.get("h_str"), 0.0)
    a_str = _safe_float(pred.get("a_str"), 0.0)

    return {
        "match_id": match_id,
        "slug": _match_slug(pred),
        "match_name": match_name,
        "home_team": pred.get("home_team") or home_team,
        "away_team": pred.get("away_team") or away_team,
        "league_name": pred.get("league_name"),
        "league_code": pred.get("league_code"),
        "league_slug": LEAGUE_SLUGS.get(str(pred.get("league_code") or "").upper(), _slugify(pred.get("league_name") or "league")),
        "match_date": _to_iso(pred.get("match_date") or pred.get("date")),
        "probabilities": {
            "home": _percent(probabilities.get("home")),
            "draw": _percent(probabilities.get("draw")),
            "away": _percent(probabilities.get("away")),
        },
        "fair_odds": fair_odds,
        "market_odds": market_odds,
        "value_flags": value_flags,
        "best_value": {
            "outcome": best[0],
            **best[1],
        },
        "xg": {
            "home": round(home_xg or 0, 2),
            "away": round(away_xg or 0, 2),
            "total": round((home_xg or 0) + (away_xg or 0), 2),
        },
        "form": {
            "home_strength": round(h_str or 0, 3),
            "away_strength": round(a_str or 0, 3),
        },
        "line_movement": line_movement,
        "top_scores": pred.get("top_scores") or [],
        "model_history": {
            "source_note": pred.get("source_note") or "Расчет основан на ансамбле вероятностной модели, Poisson/xG-логике и рыночной калибровке, если она доступна.",
            "blend_weights": pred.get("blend_weights") or {},
            "market_vs_model_divergence": pred.get("market_vs_model_divergence") or {},
        },
        "plain_explanation": _plain_match_explanation(match_name, probabilities, market_odds, value_flags),
    }


def _plain_match_explanation(
    match_name: str,
    probabilities: Dict[str, Optional[float]],
    market_odds: Dict[str, Optional[float]],
    value_flags: Dict[str, Dict[str, Any]],
) -> str:
    best_key = max(
        value_flags.keys(),
        key=lambda key: value_flags[key]["edge_pct"] if value_flags[key]["edge_pct"] is not None else -999,
    )
    best = value_flags[best_key]
    best_label = best.get("label") or best_key

    if best.get("has_value"):
        return (
            f"По матчу {match_name} модель видит расхождение между своей вероятностью и рыночной ценой. "
            f"Наиболее интересный исход сейчас — {best_label}: расчетный edge около {best.get('edge_pct')}%. "
            f"Это не прогноз-гарантия, а сигнал о возможной неэффективности коэффициента."
        )

    return (
        f"По матчу {match_name} модель не видит устойчивого положительного value на основных исходах 1X2. "
        f"Вероятности можно использовать как ориентир для сравнения с рынком, но текущая цена выглядит близкой к справедливой."
    )



WORLD_CUP_2026_TEAM_SEED_NAMES = [
    "United States", "Canada", "Mexico",
    "Argentina", "Brazil", "Uruguay", "Colombia", "Ecuador", "Chile", "Paraguay", "Peru",
    "France", "England", "Spain", "Germany", "Portugal", "Netherlands", "Belgium", "Croatia",
    "Italy", "Switzerland", "Denmark", "Austria", "Poland", "Serbia", "Sweden", "Norway",
    "Morocco", "Senegal", "Egypt", "Nigeria", "Ghana", "Algeria", "Tunisia", "South Africa",
    "Japan", "South Korea", "Australia", "Iran", "Saudi Arabia", "Qatar", "Uzbekistan", "Jordan",
    "New Zealand", "Costa Rica", "Panama", "Jamaica"
]

TOP_LEAGUE_WEIGHTS = {
    "WC": 100,
    "FWC": 100,
    "CL": 95,
    "PL": 85,
    "PD": 80,
    "SA": 78,
    "BL1": 78,
    "FL1": 72,
    "EL": 70,
    "EC": 70,
}

POPULAR_TEAM_KEYWORDS = [
    "arsenal", "chelsea", "liverpool", "manchester city", "manchester united", "tottenham",
    "real madrid", "barcelona", "atletico", "bayern", "borussia dortmund", "psg", "paris",
    "juventus", "inter", "milan", "napoli", "roma", "benfica", "porto", "ajax",
    "france", "england", "spain", "germany", "argentina", "brazil", "portugal", "netherlands",
    "italy", "belgium", "croatia", "uruguay", "colombia", "morocco", "senegal", "japan",
    "usa", "united states", "mexico", "canada"
]


def _contains_any(text: Any, needles: List[str]) -> bool:
    haystack = str(text or "").lower()
    return any(needle in haystack for needle in needles)


def _is_world_cup_item(item: Dict[str, Any]) -> bool:
    code = str(item.get("league_code") or "").upper()
    name = str(item.get("league_name") or "").lower()
    return code in {"WC", "FWC"} or "world cup" in name or "fifa world cup" in name


def _is_champions_league_item(item: Dict[str, Any]) -> bool:
    code = str(item.get("league_code") or "").upper()
    name = str(item.get("league_name") or "").lower()
    return code == "CL" or "champions league" in name


def _has_market_odds(item: Dict[str, Any]) -> bool:
    odds = item.get("market_odds") or {}
    return any(_safe_float(odds.get(key)) and _safe_float(odds.get(key)) > 1 for key in ("home", "draw", "away"))


def _has_model_probabilities(item: Dict[str, Any]) -> bool:
    probs = item.get("probabilities") or {}
    return any(_safe_float(probs.get(key)) for key in ("home", "draw", "away"))


def _has_value_candidate(item: Dict[str, Any]) -> bool:
    best = item.get("best_value") or {}
    return bool(best.get("has_value"))


def _date_proximity_score(value: Any) -> int:
    try:
        match_date = pd.Timestamp(value).tz_convert("UTC") if pd.Timestamp(value).tzinfo else pd.Timestamp(value).tz_localize("UTC")
        now_ts = pd.Timestamp(utc_now())
        if now_ts.tzinfo is None:
            now_ts = now_ts.tz_localize("UTC")
        days = (match_date - now_ts).days
        if -1 <= days <= 2:
            return 18
        if 3 <= days <= 7:
            return 15
        if 8 <= days <= 14:
            return 10
        if 15 <= days <= 30:
            return 6
    except Exception:
        return 0
    return 0


def _league_weight(item: Dict[str, Any]) -> int:
    code = str(item.get("league_code") or "").upper()
    name = str(item.get("league_name") or "").lower()

    if _is_world_cup_item(item):
        return 100
    if _is_champions_league_item(item):
        return 95

    if code in TOP_LEAGUE_WEIGHTS:
        return TOP_LEAGUE_WEIGHTS[code]

    if "premier league" in name:
        return 85
    if "la liga" in name:
        return 80
    if "serie a" in name:
        return 78
    if "bundesliga" in name:
        return 78
    if "ligue 1" in name:
        return 72

    return 45


def _match_seo_score(item: Dict[str, Any]) -> int:
    score = _league_weight(item)

    if _contains_any(item.get("match_name"), POPULAR_TEAM_KEYWORDS):
        score += 18
    if _contains_any(item.get("home_team"), POPULAR_TEAM_KEYWORDS):
        score += 10
    if _contains_any(item.get("away_team"), POPULAR_TEAM_KEYWORDS):
        score += 10
    if _has_market_odds(item):
        score += 10
    if _has_model_probabilities(item):
        score += 10
    if _has_value_candidate(item):
        score += 12

    score += _date_proximity_score(item.get("match_date"))

    return max(0, min(100, int(score)))


def _analysis_level(score: int, item: Dict[str, Any]) -> str:
    if _is_world_cup_item(item):
        return "world_cup"
    if _is_champions_league_item(item):
        return "top"
    if score >= 85:
        return "top"
    if score >= 65:
        return "full"
    return "basic"


def _indexable_match(score: int, item: Dict[str, Any]) -> bool:
    if _is_world_cup_item(item) or _is_champions_league_item(item):
        return True
    return score >= 55


def _page_entry(url: str, title: str, priority: float, changefreq: str = "daily", seo_score: int = 90) -> Dict[str, Any]:
    return {
        "slug": _slugify(url.strip("/") or "home"),
        "url": url,
        "title": title,
        "seo_score": seo_score,
        "indexable": True,
        "analysis_level": "hub",
        "priority": priority,
        "changefreq": changefreq,
    }


def _team_entry(name: str, base_url: str, league_name: str, seo_score: int = 90) -> Dict[str, Any]:
    slug = _slugify(name)
    return {
        "slug": slug,
        "url": f"{base_url}/{slug}",
        "name": name,
        "title": f"{name} World Cup 2026 Predictions, Odds & Team Analysis" if "world-cup" in base_url else f"{name} Champions League Value Bets & Match Analysis",
        "league_name": league_name,
        "seo_score": seo_score,
        "indexable": True,
        "analysis_level": "top" if seo_score >= 85 else "full",
        "priority": 0.9 if seo_score >= 90 else 0.84,
        "changefreq": "daily",
    }


def _match_index_entry(normalized: Dict[str, Any], url: str, title_suffix: str = "") -> Dict[str, Any]:
    score = _match_seo_score(normalized)
    title = normalized["match_name"]
    if title_suffix:
        title = f"{title} {title_suffix}"

    return {
        "slug": normalized["slug"],
        "url": url,
        "title": title,
        "league_name": normalized.get("league_name"),
        "league_code": normalized.get("league_code"),
        "match_date": normalized.get("match_date"),
        "seo_score": score,
        "indexable": _indexable_match(score, normalized),
        "analysis_level": _analysis_level(score, normalized),
        "priority": 0.95 if _is_world_cup_item(normalized) else 0.9 if _is_champions_league_item(normalized) else min(0.88, max(0.62, score / 100)),
        "changefreq": "daily",
        "is_world_cup": _is_world_cup_item(normalized),
        "is_champions_league": _is_champions_league_item(normalized),
    }


def _static_world_cup_pages() -> List[Dict[str, Any]]:
    return [
        _page_entry("/world-cup-2026", "World Cup 2026 Predictions, Odds & Value Bets", 1.0, "daily", 100),
        _page_entry("/world-cup-2026/predictions", "World Cup 2026 Predictions", 0.98, "daily", 99),
        _page_entry("/world-cup-2026/odds", "World Cup 2026 Odds Analysis", 0.96, "daily", 98),
        _page_entry("/world-cup-2026/value-bets", "World Cup 2026 Value Bets", 0.96, "daily", 98),
        _page_entry("/world-cup-2026/matches", "World Cup 2026 Matches", 0.95, "daily", 97),
        _page_entry("/world-cup-2026/teams", "World Cup 2026 Teams", 0.95, "daily", 97),
        _page_entry("/world-cup-2026/groups", "World Cup 2026 Groups", 0.9, "daily", 92),
    ]


def _static_champions_league_pages() -> List[Dict[str, Any]]:
    return [
        _page_entry("/champions-league/predictions", "Champions League Predictions", 0.94, "daily", 95),
        _page_entry("/champions-league/odds", "Champions League Odds Analysis", 0.92, "daily", 94),
        _page_entry("/champions-league/value-bets", "Champions League Value Bets", 0.92, "daily", 94),
        _page_entry("/champions-league/matches", "Champions League Matches", 0.9, "daily", 92),
    ]


def _get_predictions() -> List[Dict[str, Any]]:
    raw = get_cached_predictions() or []
    result = []
    for item in raw:
        if isinstance(item, dict):
            result.append(dict(item))
    return result


@router.get("/programmatic-index")
def get_programmatic_index(db: Session = Depends(get_db)):
    predictions = _get_predictions()
    now = utc_now()

    normalized_predictions: List[Dict[str, Any]] = []
    matches: List[Dict[str, Any]] = []
    world_cup_matches: List[Dict[str, Any]] = []
    champions_league_matches: List[Dict[str, Any]] = []

    for pred in predictions[:500]:
        try:
            normalized = _normalize_prediction(pred)
            if not normalized.get("match_date"):
                continue

            normalized["seo_score"] = _match_seo_score(normalized)
            normalized["indexable"] = _indexable_match(normalized["seo_score"], normalized)
            normalized["analysis_level"] = _analysis_level(normalized["seo_score"], normalized)
            normalized["is_world_cup"] = _is_world_cup_item(normalized)
            normalized["is_champions_league"] = _is_champions_league_item(normalized)
            normalized_predictions.append(normalized)

            entry = _match_index_entry(normalized, f"/match/{normalized['slug']}", "Prediction, Odds & Value Bets")
            if entry["indexable"]:
                matches.append(entry)

            if normalized["is_world_cup"]:
                world_cup_matches.append(
                    _match_index_entry(
                        normalized,
                        f"/world-cup-2026/match/{normalized['slug']}",
                        "Prediction, Odds & Value Bets - World Cup 2026",
                    )
                )

            if normalized["is_champions_league"]:
                champions_league_matches.append(entry)
        except Exception as exc:
            logger.warning(f"SEO index: failed to normalize prediction: {exc}")

    matches = sorted(matches, key=lambda item: item.get("seo_score", 0), reverse=True)[:500]
    world_cup_matches = sorted(world_cup_matches, key=lambda item: item.get("seo_score", 0), reverse=True)[:500]
    champions_league_matches = sorted(champions_league_matches, key=lambda item: item.get("seo_score", 0), reverse=True)[:300]

    teams: List[Dict[str, Any]] = []
    try:
        rows = (
            db.query(Team, League)
            .outerjoin(League, Team.league_id == League.id)
            .order_by(Team.name.asc())
            .limit(500)
            .all()
        )
        seen = set()
        for team, league in rows:
            slug = _slugify(team.name)
            if slug in seen:
                continue
            seen.add(slug)

            league_name = league.name if league else None
            league_code = str(league.code or "").upper() if league else ""
            score = TOP_LEAGUE_WEIGHTS.get(league_code, 60)
            if _contains_any(team.name, POPULAR_TEAM_KEYWORDS):
                score += 15
            score = max(50, min(95, int(score)))

            teams.append(
                {
                    "slug": slug,
                    "url": f"/team/{slug}/value-bets",
                    "name": team.name,
                    "league_name": league_name,
                    "seo_score": score,
                    "indexable": True,
                    "analysis_level": "full" if score >= 70 else "basic",
                    "priority": min(0.86, max(0.68, score / 100)),
                    "changefreq": "daily",
                }
            )
    except Exception as exc:
        logger.warning(f"SEO index: failed to load teams: {exc}")

    leagues: List[Dict[str, Any]] = []
    try:
        rows = db.query(League).order_by(League.name.asc()).limit(100).all()
        for league in rows:
            slug = LEAGUE_SLUGS.get(str(league.code or "").upper(), _slugify(league.name))
            code = str(league.code or "").upper()
            score = TOP_LEAGUE_WEIGHTS.get(code, 65)
            if slug == "champions-league":
                score = 95
            if slug == "world-cup":
                score = 100

            leagues.append(
                {
                    "slug": slug,
                    "url": f"/league/{slug}/odds-movement",
                    "name": league.name,
                    "code": league.code,
                    "seo_score": score,
                    "indexable": True,
                    "analysis_level": "top" if score >= 85 else "full",
                    "priority": min(0.94, max(0.72, score / 100)),
                    "changefreq": "daily",
                }
            )
    except Exception as exc:
        logger.warning(f"SEO index: failed to load leagues: {exc}")

    wc_team_names = set(WORLD_CUP_2026_TEAM_SEED_NAMES)
    cl_team_names = set()

    for item in normalized_predictions:
        if item.get("is_world_cup"):
            wc_team_names.add(item.get("home_team") or "")
            wc_team_names.add(item.get("away_team") or "")
        if item.get("is_champions_league"):
            cl_team_names.add(item.get("home_team") or "")
            cl_team_names.add(item.get("away_team") or "")

    world_cup_teams = [
        _team_entry(name, "/world-cup-2026/team", "FIFA World Cup 2026", 92)
        for name in sorted(name for name in wc_team_names if str(name).strip())
    ]

    champions_league_teams = [
        {
            **_team_entry(name, "/team", "UEFA Champions League", 88),
            "url": f"/team/{_slugify(name)}/value-bets",
            "title": f"{name} Champions League Predictions, Odds & Value Bets",
        }
        for name in sorted(name for name in cl_team_names if str(name).strip())
    ]

    return {
        "generated_at": now.isoformat(),
        "matches": matches,
        "teams": teams,
        "leagues": leagues,
        "world_cup": {
            "pages": _static_world_cup_pages(),
            "teams": world_cup_teams,
            "matches": world_cup_matches,
        },
        "champions_league": {
            "pages": _static_champions_league_pages(),
            "teams": champions_league_teams,
            "matches": champions_league_matches,
        },
    }

@router.get("/match/{slug}")
def get_match_page(slug: str, db: Session = Depends(get_db)):
    predictions = _get_predictions()

    for pred in predictions:
        try:
            if _match_slug(pred) == slug:
                normalized = _normalize_prediction(pred, db)
                
                # --- ИЩЕМ СВЯЗАННЫЕ СТАТЬИ ---
                breakdowns = db.execute(text("""
                    SELECT slug, title, created_at
                    FROM breakdowns
                    WHERE status = 'published'
                      AND (data_json->>'event_key' = :slug
                           OR title ILIKE :h OR title ILIKE :a)
                    ORDER BY created_at DESC LIMIT 3
                """), {
                    "slug": slug, 
                    "h": f"%{normalized.get('home_team', '')}%", 
                    "a": f"%{normalized.get('away_team', '')}%"
                }).fetchall()
                
                rel_br = [dict(r._mapping) for r in breakdowns]
                for b in rel_br:
                    if b['created_at']:
                        b['created_at'] = b['created_at'].isoformat()
                normalized['related_breakdowns'] = rel_br
                # -----------------------------
                
                return normalized
        except Exception:
            continue

    raise HTTPException(status_code=404, detail="SEO match page not found")


@router.get("/team/{team_slug}/value-bets")
def get_team_value_page(team_slug: str, db: Session = Depends(get_db)):
    team_name = None
    try:
        team = db.query(Team).filter(Team.name.ilike("%" + team_slug.replace("-", "%") + "%")).first()
        if team:
            team_name = team.name
    except Exception:
        team_name = None

    predictions = _get_predictions()
    matches: List[Dict[str, Any]] = []

    for pred in predictions:
        normalized = _normalize_prediction(pred, db)
        home_slug = _slugify(normalized.get("home_team"))
        away_slug = _slugify(normalized.get("away_team"))
        match_slug = _slugify(normalized.get("match_name"))

        if team_slug in (home_slug, away_slug) or team_slug in match_slug:
            matches.append(normalized)

    display_name = team_name or (matches[0]["home_team"] if matches and _slugify(matches[0]["home_team"]) == team_slug else team_slug.replace("-", " ").title())

    # --- ИЩЕМ СВЯЗАННЫЕ СТАТЬИ КОМАНДЫ ---
    breakdowns = db.execute(text("""
        SELECT slug, title, created_at
        FROM breakdowns
        WHERE status = 'published'
          AND title ILIKE :t
        ORDER BY created_at DESC LIMIT 3
    """), {"t": f"%{display_name}%"}).fetchall()
    
    rel_br = [dict(r._mapping) for r in breakdowns]
    for b in rel_br:
        if b['created_at']:
            b['created_at'] = b['created_at'].isoformat()
    # ------------------------------------

    return {
        "team_slug": team_slug,
        "team_name": display_name,
        "title": f"{display_name}: value bets и модельные вероятности",
        "description": f"Автоматическая SEO-страница QuantBet по команде {display_name}: вероятности модели, fair odds, сравнение с рынком и признаки value.",
        "matches": matches[:30],
        "summary": {
            "matches_count": len(matches),
            "value_candidates": sum(1 for m in matches if m.get("best_value", {}).get("has_value")),
        },
        "related_breakdowns": rel_br,
    }


@router.get("/league/{league_slug}/odds-movement")
def get_league_odds_page(league_slug: str, db: Session = Depends(get_db)):
    league_code = None
    league_name = league_slug.replace("-", " ").upper()

    for code, slug in LEAGUE_SLUGS.items():
        if slug == league_slug:
            league_code = code
            break

    try:
        query = db.query(League)
        league = None
        if league_code:
            league = query.filter(League.code == league_code).first()
        if not league:
            league = query.filter(League.name.ilike("%" + league_slug.replace("-", "%") + "%")).first()
        if league:
            league_name = league.name
            league_code = league.code
    except Exception:
        pass

    predictions = _get_predictions()
    matches: List[Dict[str, Any]] = []

    for pred in predictions:
        pred_code = str(pred.get("league_code") or "").upper()
        pred_league_slug = LEAGUE_SLUGS.get(pred_code, _slugify(pred.get("league_name") or ""))
        if (league_code and pred_code == league_code) or pred_league_slug == league_slug:
            matches.append(_normalize_prediction(pred, db))

    return {
        "league_slug": league_slug,
        "league_code": league_code,
        "league_name": league_name,
        "title": f"{league_name}: движение линии и value-сигналы",
        "description": f"Автоматическая страница по лиге {league_name}: odds movement, вероятности модели, fair odds и расхождение между моделью и рынком.",
        "matches": matches[:50],
        "summary": {
            "matches_count": len(matches),
            "value_candidates": sum(1 for m in matches if m.get("best_value", {}).get("has_value")),
        },
    }


@router.get("/cache/status")
def get_seo_cache_status(db: Session = Depends(get_db)):
    latest_log = (
        db.query(SeoGenerationLog)
        .order_by(SeoGenerationLog.started_at.desc())
        .first()
    )

    total_pages = db.query(SeoPage).count()
    published_pages = db.query(SeoPage).filter(SeoPage.status == "published", SeoPage.indexable == True).count()
    noindex_pages = db.query(SeoPage).filter(SeoPage.status == "noindex").count()

    return {
        "total_pages": total_pages,
        "published_pages": published_pages,
        "noindex_pages": noindex_pages,
        "latest_generation": {
            "started_at": latest_log.started_at.isoformat() if latest_log and latest_log.started_at else None,
            "finished_at": latest_log.finished_at.isoformat() if latest_log and latest_log.finished_at else None,
            "status": latest_log.status if latest_log else None,
            "pages_total": latest_log.pages_total if latest_log else 0,
            "pages_created": latest_log.pages_created if latest_log else 0,
            "pages_updated": latest_log.pages_updated if latest_log else 0,
            "errors_json": latest_log.errors_json if latest_log else None,
        } if latest_log else None,
    }


@router.get("/cached-index")
def get_cached_programmatic_index(db: Session = Depends(get_db)):
    pages = (
        db.query(SeoPage)
        .filter(SeoPage.status == "published", SeoPage.indexable == True)
        .order_by(SeoPage.seo_score.desc(), SeoPage.updated_at.desc())
        .limit(2000)
        .all()
    )

    result = {
        "generated_at": utc_now().isoformat(),
        "matches": [],
        "teams": [],
        "leagues": [],
        "world_cup": {"pages": [], "teams": [], "matches": []},
        "champions_league": {"pages": [], "teams": [], "matches": []},
    }

    for page in pages:
        entry = {
            "slug": page.slug,
            "url": page.url,
            "title": page.title,
            "seo_score": page.seo_score,
            "indexable": page.indexable,
            "priority": min(1.0, max(0.5, (page.seo_score or 50) / 100)),
            "changefreq": "daily",
            "lastmod": page.updated_at.isoformat() if page.updated_at else None,
        }

        if page.entity_type == "match":
            result["matches"].append(entry)
        elif page.entity_type == "team":
            result["teams"].append(entry)
        elif page.entity_type == "league":
            result["leagues"].append(entry)
        elif page.entity_type == "world_cup_hub":
            result["world_cup"]["pages"].append(entry)
        elif page.entity_type == "world_cup_team":
            result["world_cup"]["teams"].append(entry)
        elif page.entity_type == "world_cup_match":
            result["world_cup"]["matches"].append(entry)
        elif page.entity_type == "champions_league_hub":
            result["champions_league"]["pages"].append(entry)
        elif page.entity_type == "champions_league_team":
            result["champions_league"]["teams"].append(entry)
        elif page.entity_type == "champions_league_match":
            result["champions_league"]["matches"].append(entry)

    return result


@router.get("/page-by-url")
def get_cached_seo_page_by_url(url: str, db: Session = Depends(get_db)):
    page = (
        db.query(SeoPage)
        .filter(SeoPage.url == url)
        .first()
    )

    if not page:
        raise HTTPException(status_code=404, detail="Cached SEO page not found")

    return {
        "slug": page.slug,
        "entity_type": page.entity_type,
        "url": page.url,
        "title": page.title,
        "description": page.description,
        "h1": page.h1,
        "intro": page.intro,
        "plain_explanation": page.plain_explanation,
        "faq": page.faq_json or [],
        "links": page.links_json or [],
        "data": page.data_json or {},
        "canonical": page.canonical,
        "status": page.status,
        "indexable": page.indexable,
        "seo_score": page.seo_score,
        "last_generated_at": page.last_generated_at.isoformat() if page.last_generated_at else None,
        "updated_at": page.updated_at.isoformat() if page.updated_at else None,
    }


@router.get("/public-preview")
def public_seo_preview(
    limit: int = 8,
    league: str = "",
    db: Session = Depends(get_db),
):
    """
    Публичная SEO-витрина прогнозов.

    Без авторизации. Отдаёт бесплатный preview:
    - матч;
    - лига;
    - дата;
    - мягкий прогнозный сценарий;
    - короткая аналитика.

    Не отдаёт платные value edge, CLV, полные fair odds и закрытый AI-разбор.
    """
    safe_limit = max(1, min(int(limit or 8), 12))
    league_filter = (league or "").strip().lower()

    league_like = ""
    if league_filter in {"champions-league", "champions league", "ucl", "лига чемпионов"}:
        league_like = "%champions league%"

    sql = text("""
        select
            m.id as match_id,
            m.date as match_date,
            coalesce(m.status, '') as status,
            coalesce(ht.name, 'Home team') as home_team,
            coalesce(at.name, 'Away team') as away_team,
            coalesce(l.name, 'Football') as league_name,
            mp.home_win_prob,
            mp.draw_prob,
            mp.away_win_prob,
            mp.predicted_outcome,
            mp.confidence
        from matches m
        join teams ht on ht.id = m.home_team_id
        join teams at on at.id = m.away_team_id
        left join leagues l on l.id = m.league_id
        left join lateral (
            select
                p.home_win_prob,
                p.draw_prob,
                p.away_win_prob,
                p.predicted_outcome,
                p.confidence,
                p.created_at,
                p.id
            from model_predictions p
            where p.match_id = m.id
            order by p.created_at desc nulls last, p.id desc
            limit 1
        ) mp on true
        where
            m.date >= now() - interval '12 hours'
            and m.date <= now() + interval '45 days'
            and lower(coalesce(m.status, '')) not in ('finished', 'ft', 'cancelled', 'canceled', 'postponed')
            and (
                :league_filter != 'champions-league'
                or (
                    lower(coalesce(l.name, '')) like '%champions league%'
                    and lower(coalesce(l.name, '')) not like '%championship%'
                )
            )
            and (
                :league_like = ''
                or lower(coalesce(l.name, '')) like :league_like
                or lower(coalesce(m.meta_data::text, '')) like :league_like
            )
        order by
            case when mp.confidence is null then 1 else 0 end,
            m.date asc
        limit :limit
    """)

    rows = db.execute(
        sql,
        {
            "limit": safe_limit,
            "league_like": league_like,
            "league_filter": league_filter,
        },
    ).mappings().all()
    items = []

    for row in rows:
        home = row.get("home_team") or "Home team"
        away = row.get("away_team") or "Away team"
        league_name = row.get("league_name") or "Football"
        title = f"{home} — {away}"

        home_prob = row.get("home_win_prob")
        draw_prob = row.get("draw_prob")
        away_prob = row.get("away_win_prob")
        confidence = row.get("confidence")

        probs = []
        if isinstance(home_prob, (int, float)):
            probs.append(("победу хозяев", home_prob))
        if isinstance(draw_prob, (int, float)):
            probs.append(("ничью", draw_prob))
        if isinstance(away_prob, (int, float)):
            probs.append(("победу гостей", away_prob))

        if probs:
            best_name, _ = max(probs, key=lambda x: x[1])

            if confidence is not None and confidence >= 0.62:
                signal = f"Прогноз модели: основной сценарий — {best_name}"
            else:
                signal = f"Прогноз модели: небольшой перевес на {best_name}"

            analysis = (
                f"{title}: бесплатный preview QuantBet показывает общий прогнозный сценарий без раскрытия "
                f"платных value-метрик. Модель учитывает форму команд, календарь, силу состава, рыночные "
                f"коэффициенты и implied probability. Подробные вероятности, fair odds, value-сигналы, "
                f"движение линии и расширенный AI-разбор доступны в терминале."
            )
        else:
            signal = "Preview матча: базовый аналитический сценарий"
            analysis = (
                f"{title}: матч находится в бесплатной публичной витрине QuantBet. До старта модель оценивает "
                f"контекст игры, календарь, рыночную линию и возможные сценарии. Полный прогноз с вероятностями, "
                f"fair odds и value-разбором доступен в терминале после авторизации."
            )

        numeric_probs = []
        for label, value in [
            ("победа хозяев", home_prob),
            ("ничья", draw_prob),
            ("победа гостей", away_prob),
        ]:
            try:
                if value is not None:
                    numeric_probs.append((label, float(value)))
            except (TypeError, ValueError):
                pass
        
        probability_preview = (
            "Матч выглядит близким по модельной оценке: публичная версия показывает "
            "сценарий без точных вероятностей."
        )
        confidence_label = "Умеренная уверенность"
        risk_label = "Средний риск"
        
        if numeric_probs:
            best_label, best_value = max(numeric_probs, key=lambda x: x[1])
        
            if best_value >= 0.62:
                probability_preview = f"Модель видит выраженный перевес на сценарий: {best_label}."
                confidence_label = "Повышенная уверенность"
                risk_label = "Контролируемый риск"
            elif best_value >= 0.54:
                probability_preview = f"Модель видит умеренный перевес на сценарий: {best_label}."
                confidence_label = "Умеренная уверенность"
                risk_label = "Средний риск"
            else:
                probability_preview = (
                    "Модель оценивает матч как близкий: явного доминирующего сценария "
                    "в публичной версии нет."
                )
                confidence_label = "Низкая или умеренная уверенность"
                risk_label = "Повышенный риск"
        
        market_context = (
            "Публичный preview не раскрывает точные fair odds и value edge, но показывает, "
            "что матч проходит через фильтры модели: календарь, форма, сила команд, рынок "
            "и implied probability."
        )
        
        model_factors = [
            "форма и стабильность команд",
            "сила состава и календарная нагрузка",
            "рыночные коэффициенты и implied probability",
            "история турнира и профиль матча",
        ]
        
        terminal_unlock = (
            "В терминале доступны точные вероятности, fair odds, value-разница, движение линии, "
            "CLV-контроль, риск-профиль и расширенный AI-разбор."
        )
        
        items.append(
            {
                "key": f"public:{row.get('match_id')}",
                "title": title,
                "match_name": title,
                "league": league_name,
                "kickoff": row.get("match_date").isoformat() if row.get("match_date") else None,
                "href": "/pricing",
                "source": "public",
                "signal": signal,
                "analysis": analysis,
                "probability_preview": probability_preview,
                "confidence_label": confidence_label,
                "risk_label": risk_label,
                "market_context": market_context,
                "model_factors": model_factors,
                "terminal_unlock": terminal_unlock,
            }
        )

    if not items:
        if league_like:
            items = [
                {
                    "key": "editorial:ucl:1",
                    "title": "Лига чемпионов: ближайший матч",
                    "match_name": "Лига чемпионов: ближайший матч",
                    "league": "UEFA Champions League",
                    "kickoff": None,
                    "href": "/pricing",
                    "source": "public",
                    "signal": "Preview Лиги чемпионов: сценарий матча перед стартом",
                    "analysis": "Бесплатный preview QuantBet показывает общий аналитический контекст Лиги чемпионов: темп матча, риск ничьей, силу состава, календарную нагрузку и рыночную линию. Полные вероятности, fair odds и value-сигналы доступны в терминале.",
                },
                {
                    "key": "editorial:ucl:2",
                    "title": "Лига чемпионов: рынок и коэффициенты",
                    "match_name": "Лига чемпионов: рынок и коэффициенты",
                    "league": "UEFA Champions League",
                    "kickoff": None,
                    "href": "/pricing",
                    "source": "public",
                    "signal": "Прогнозный фокус: движение линии и implied probability",
                    "analysis": "QuantBet сравнивает рыночные коэффициенты с модельной оценкой. В публичной версии отображается только общий сценарий, а детальные расхождения, value edge и история линии остаются внутри терминала.",
                },
            ][:safe_limit]
        else:
            items = [
                {
                    "key": "editorial:football:1",
                    "title": "Футбольный матч: бесплатный preview",
                    "match_name": "Футбольный матч: бесплатный preview",
                    "league": "Football",
                    "kickoff": None,
                    "href": "/pricing",
                    "source": "public",
                    "signal": "Preview матча: модельный сценарий перед игрой",
                    "analysis": "QuantBet показывает бесплатный preview с общим прогнозным сценарием: форма команд, календарный контекст, рыночная линия и implied probability. Точные вероятности, fair odds и value-сигналы доступны в терминале.",
                },
                {
                    "key": "editorial:football:2",
                    "title": "Футбол сегодня: рынок и прогноз",
                    "match_name": "Футбол сегодня: рынок и прогноз",
                    "league": "Football",
                    "kickoff": None,
                    "href": "/pricing",
                    "source": "public",
                    "signal": "Прогнозный фокус: где модель ищет перевес",
                    "analysis": "Публичная витрина показывает только безопасную часть аналитики. В терминале доступны расширенные прогнозы, fair odds, value bets, CLV и история изменения коэффициентов.",
                },
            ][:safe_limit]

    return {
        "items": items,
        "count": len(items),
        "limit": safe_limit,
        "league": league_filter or None,
    }
