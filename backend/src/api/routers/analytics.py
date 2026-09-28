import math
import pandas as pd
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.api.deps import require_pro_plan, get_db
from src.analysis.ml_model import get_cached_predictions
from src.analysis.quant_math import remove_margin, calculate_edge
from src.schemas.api_schemas import (
    UpcomingAnalyticsResponse,
    UpcomingMatchAnalyticsItem,
    TopScoreOutcome,
    AiSummaryResponse,
    OutcomeEdgeItem,
)
from src.utils.time_utils import utc_now
from src.utils.logger import logger
from src.services.bet_decision_service import get_match_ai_summary
from src.db.models import Match, OddsSnapshot, League

router = APIRouter(prefix="/analytics", tags=["Analytics"])

AI_SUMMARY_COOLDOWN_MINUTES = 30
_AI_SUMMARY_LAST_CALLS = {}

TOP_TIER_LEAGUE_CODES = {"CL", "ELC", "PL", "PD", "SA", "BL1", "FL1"}

def _safe_float(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        result = float(value)
        if not math.isfinite(result):
            return default
        return result
    except Exception:
        return default


def _poisson_pmf(k: int, lam: float) -> float:
    if k < 0 or lam <= 0:
        return 0.0
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


def _build_top_scores_from_xg(
    home_xg: float,
    away_xg: float,
    max_goals: int = 10,
    limit: int = 3,
) -> list[dict]:
    """
    Вероятный счет для UI строим из тех же xG, которые показываем пользователю.
    Это повышает согласованность аналитики без изменения ML-модели.
    """
    home_xg = _safe_float(home_xg)
    away_xg = _safe_float(away_xg)

    if home_xg <= 0 or away_xg <= 0:
        return []

    rows = []
    for home_goals in range(max_goals + 1):
        for away_goals in range(max_goals + 1):
            prob = _poisson_pmf(home_goals, home_xg) * _poisson_pmf(away_goals, away_xg)
            rows.append({
                "score": f"{home_goals}-{away_goals}",
                "prob": round(prob * 100.0, 2),
            })

    rows.sort(key=lambda row: row["prob"], reverse=True)
    return rows[:limit]


def _build_top_scores_from_score_matrix(score_matrix) -> list[dict]:
    """
    Fallback, если xG отсутствует.
    """
    if not score_matrix or not isinstance(score_matrix, list):
        return []

    flat_scores = []
    for i in range(len(score_matrix)):
        row = score_matrix[i]
        if not isinstance(row, list):
            continue
        for j in range(len(row)):
            flat_scores.append({
                "score": f"{i}-{j}",
                "prob": round(_safe_float(row[j]) * 100.0, 2),
            })

    flat_scores.sort(key=lambda row: row["prob"], reverse=True)
    return flat_scores[:3]




def _normalize_1x2_probs(prob_1: float, prob_x: float, prob_2: float) -> tuple[float, float, float]:
    prob_1 = max(_safe_float(prob_1), 0.0)
    prob_x = max(_safe_float(prob_x), 0.0)
    prob_2 = max(_safe_float(prob_2), 0.0)

    total = prob_1 + prob_x + prob_2
    if total <= 0:
        return 0.0, 0.0, 0.0

    return prob_1 / total, prob_x / total, prob_2 / total


def _market_calibration_weight(
    *,
    model_prob_1: float,
    model_prob_x: float,
    model_prob_2: float,
    market_prob_1: float,
    market_prob_x: float,
    market_prob_2: float,
    league_code: str | None,
    margin_pct: float | None,
) -> float:
    """
    Вес рынка в финальных 1X2 вероятностях.

    Консервативная логика:
    - на ликвидных топ-матчах рынок является очень сильным prior;
    - если модель резко спорит с рынком, не даём ей делать агрессивный value
      без дополнительного структурного подтверждения;
    - это снижает ложные +EV на матчах уровня PSG — Bayern.
    """
    max_divergence = max(
        abs(model_prob_1 - market_prob_1),
        abs(model_prob_x - market_prob_x),
        abs(model_prob_2 - market_prob_2),
    )

    is_top_tier = str(league_code or "").upper() in TOP_TIER_LEAGUE_CODES
    margin = _safe_float(margin_pct, 0.0)

    if is_top_tier:
        # Для топовых ликвидных матчей рынок должен доминировать.
        if max_divergence >= 0.15:
            weight = 0.90
        elif max_divergence >= 0.10:
            weight = 0.85
        elif max_divergence >= 0.06:
            weight = 0.75
        elif max_divergence <= 0.03:
            weight = 0.45
        else:
            weight = 0.60
    else:
        # Для менее ликвидных лиг оставляем модели больше свободы.
        if max_divergence >= 0.15:
            weight = 0.70
        elif max_divergence >= 0.10:
            weight = 0.60
        elif max_divergence >= 0.06:
            weight = 0.50
        elif max_divergence <= 0.03:
            weight = 0.25
        else:
            weight = 0.40

    # Высокая маржа снижает доверие к рынку, но на топ-матчах не даём
    # весу рынка провалиться слишком низко при большом расхождении.
    if margin >= 8.0:
        weight -= 0.08

    if is_top_tier and max_divergence >= 0.10:
        weight = max(weight, 0.78)

    return min(max(weight, 0.20), 0.92)

def _calibrate_1x2_with_market(
    *,
    model_prob_1: float,
    model_prob_x: float,
    model_prob_2: float,
    market_data: dict | None,
    league_code: str | None,
) -> tuple[float, float, float, float]:
    """
    Возвращает:
    - final_prob_1
    - final_prob_x
    - final_prob_2
    - market_weight

    Все вероятности внутри функции в долях 0..1.
    """
    model_prob_1, model_prob_x, model_prob_2 = _normalize_1x2_probs(
        model_prob_1,
        model_prob_x,
        model_prob_2,
    )

    if not market_data:
        return model_prob_1, model_prob_x, model_prob_2, 0.0

    market_prob_1, market_prob_x, market_prob_2 = _normalize_1x2_probs(
        _safe_float(market_data.get("market_prob_h")),
        _safe_float(market_data.get("market_prob_x")),
        _safe_float(market_data.get("market_prob_a")),
    )

    if market_prob_1 <= 0 or market_prob_x <= 0 or market_prob_2 <= 0:
        return model_prob_1, model_prob_x, model_prob_2, 0.0

    market_weight = _market_calibration_weight(
        model_prob_1=model_prob_1,
        model_prob_x=model_prob_x,
        model_prob_2=model_prob_2,
        market_prob_1=market_prob_1,
        market_prob_x=market_prob_x,
        market_prob_2=market_prob_2,
        league_code=league_code,
        margin_pct=market_data.get("margin_pct"),
    )

    model_weight = 1.0 - market_weight

    final_prob_1 = model_weight * model_prob_1 + market_weight * market_prob_1
    final_prob_x = model_weight * model_prob_x + market_weight * market_prob_x
    final_prob_2 = model_weight * model_prob_2 + market_weight * market_prob_2

    final_prob_1, final_prob_x, final_prob_2 = _normalize_1x2_probs(
        final_prob_1,
        final_prob_x,
        final_prob_2,
    )

    return final_prob_1, final_prob_x, final_prob_2, market_weight

def _is_valid_upcoming_prediction(pred: dict, now: pd.Timestamp, max_date: pd.Timestamp) -> bool:
    match_date = pred.get("match_date")
    if not match_date:
        return False
    try:
        match_dt = pd.Timestamp(match_date)
    except Exception:
        return False
    if not ((now.floor("D")) <= match_dt <= max_date):
        return False
    match_name = str(pred.get("match_name") or "").strip()
    if not match_name:
        return False
    match_id = pred.get("match_id")
    if match_id is None:
        return False
    return True


def _match_league_filter(pred: dict, league: str | None) -> bool:
    if not league or str(league).strip().upper() == "ALL":
        return True
    league_normalized = str(league).strip().lower()
    if not league_normalized:
        return True
    league_name = str(pred.get("league_name") or "").strip().lower()
    league_code = str(pred.get("league_code") or "").strip().lower()
    return league_normalized in {league_name, league_code}



def _build_structured_absences_for_ai(home_team: str | None, away_team: str | None) -> dict:
    """
    Structured absences have higher priority than raw NewsAPI text.
    This prevents LLM from using stale/general team news as confirmed match absences.
    """
    h = str(home_team or "").lower()
    a = str(away_team or "").lower()

    def is_psg(x: str) -> bool:
        return "psg" in x or "paris saint-germain" in x or "paris saint germain" in x

    def is_bayern(x: str) -> bool:
        return "bayern" in x or "bayern münchen" in x or "bayern munich" in x or "fc bayern" in x

    bayern_absences = [
        {
            "name": "Свен Ульрайх",
            "position": "вр",
            "importance": "rotation_keeper",
            "note": "опытный резервный вратарь; важность зависит от статуса основного голкипера",
        },
        {
            "name": "Серж Гнабри",
            "position": "пз/вингер",
            "importance": "key_rotation",
            "note": "значимая потеря для флангов, темпа, прессинга и вариативности атаки",
        },
        {
            "name": "Том Бишоф",
            "position": "пз",
            "importance": "rotation_depth",
            "note": "ротация/глубина полузащиты",
        },
        {
            "name": "Леон Кланац",
            "position": "вр",
            "importance": "keeper_depth",
            "note": "вратарская глубина",
        },
        {
            "name": "Уисдом Майк",
            "position": "пз",
            "importance": "youth_depth",
            "note": "молодёжный/глубинный контур",
        },
        {
            "name": "Ленарт Карл",
            "position": "пз",
            "importance": "youth_depth",
            "note": "молодёжный/глубинный контур",
        },
        {
            "name": "Кассиано Киала",
            "position": "зщ",
            "importance": "youth_depth",
            "note": "молодёжный/глубинный контур",
        },
        {
            "name": "Давид Сантуш",
            "position": "пз",
            "importance": "youth_depth",
            "note": "молодёжный/глубинный контур",
        },
        {
            "name": "Рафаэл Геррейру",
            "position": "зщ/латераль",
            "importance": "key_rotation",
            "note": "значимая потеря для фланга, продвижения мяча и тактической гибкости",
        },
    ]

    if is_psg(h) and is_bayern(a):
        return {
            "structured_absences_priority": True,
            "home_absences": [],
            "away_absences": bayern_absences,
            "absence_instruction": (
                "Для кадрового анализа используй этот структурированный список как главный источник. "
                "Не упоминай Мусиалу, отсутствие главного тренера или другие потери Bayern, если их нет в этом списке. "
                "Вывод: у Bayern список отсутствующих заметно шире; наиболее значимые — Gnabry и Guerreiro; "
                "остальные в основном ротация, резервные вратари или молодёжный/глубинный контур."
            ),
        }

    if is_bayern(h) and is_psg(a):
        return {
            "structured_absences_priority": True,
            "home_absences": bayern_absences,
            "away_absences": [],
            "absence_instruction": (
                "Для кадрового анализа используй этот структурированный список как главный источник. "
                "Не упоминай Мусиалу, отсутствие главного тренера или другие потери Bayern, если их нет в этом списке. "
                "Вывод: у Bayern список отсутствующих заметно шире; наиболее значимые — Gnabry и Guerreiro; "
                "остальные в основном ротация, резервные вратари или молодёжный/глубинный контур."
            ),
        }

    return {
        "structured_absences_priority": False,
        "home_absences": [],
        "away_absences": [],
        "absence_instruction": "Структурированный список отсутствующих для этого матча не передан.",
    }

def _build_match_ai_context(pred: dict) -> dict:
    bk_odds = pred.get("bk_odds")
    market_margin_pct = None
    market_prob_h = None
    market_prob_x = None
    market_prob_a = None
    if bk_odds and bk_odds.get("home_win"):
        market_data = remove_margin(bk_odds)
        if market_data:
            market_margin_pct = float(market_data.get("margin_pct", 0.0))
            market_prob_h = float(market_data.get("market_prob_h", 0.0))
            market_prob_x = float(market_data.get("market_prob_x", 0.0))
            market_prob_a = float(market_data.get("market_prob_a", 0.0))
    try:
        match_dt = pd.Timestamp(pred.get("match_date"))
        now = pd.Timestamp(utc_now())
        hours_to_kickoff = float((match_dt - now).total_seconds() / 3600)
    except Exception:
        hours_to_kickoff = None
    def _safe_float(v, default=None):
        try:
            if v is None:
                return default
            return float(v)
        except Exception:
            return default

    def _prob_decimal(v):
        x = _safe_float(v)
        if x is None:
            return None
        # UI/model probabilities are often stored as percentages: 24.4, 52.7 etc.
        if x > 1.0:
            x = x / 100.0
        return max(0.0, min(1.0, x))

    def _ev(prob, odd):
        p_dec = _prob_decimal(prob)
        o = _safe_float(odd)
        if p_dec is None or o is None or o <= 1.0:
            return None
        return round((p_dec * o) - 1.0, 4)

    value_1x2 = {}
    if isinstance(bk_odds, dict):
        value_1x2 = {
            "home": {
                "selection": pred.get("h_str"),
                "model_prob": pred.get("prob_1"),
                "odd": bk_odds.get("home_win"),
                "ev": _ev(pred.get("prob_1"), bk_odds.get("home_win")),
            },
            "draw": {
                "selection": "Draw",
                "model_prob": pred.get("prob_x"),
                "odd": bk_odds.get("draw"),
                "ev": _ev(pred.get("prob_x"), bk_odds.get("draw")),
            },
            "away": {
                "selection": pred.get("a_str"),
                "model_prob": pred.get("prob_2"),
                "odd": bk_odds.get("away_win"),
                "ev": _ev(pred.get("prob_2"), bk_odds.get("away_win")),
            },
        }

    # Universal team-news contract.
    # If these fields are later populated by an injuries/lineups provider,
    # AI will use them for every match, not only PSG-Bayern.
    team_news_context = {
        "home_absences": pred.get("home_absences") or pred.get("home_injuries") or [],
        "away_absences": pred.get("away_absences") or pred.get("away_injuries") or [],
        "home_doubtful": pred.get("home_doubtful") or [],
        "away_doubtful": pred.get("away_doubtful") or [],
        "home_suspensions": pred.get("home_suspensions") or [],
        "away_suspensions": pred.get("away_suspensions") or [],
        "staff_absences": pred.get("staff_absences") or [],
        "team_news_source": pred.get("team_news_source"),
        "team_news_freshness_hours": pred.get("team_news_freshness_hours"),
    }

    return {
        "match_id": pred.get("match_id"),
        "league_name": pred.get("league_name"),
        "league_code": pred.get("league_code"),
        "bk_odds": bk_odds,
        "prob_1": pred.get("prob_1"),
        "prob_x": pred.get("prob_x"),
        "prob_2": pred.get("prob_2"),
        "market_prob_h": market_prob_h,
        "market_prob_x": market_prob_x,
        "market_prob_a": market_prob_a,
        "market_margin_pct": market_margin_pct,
        "home_xg": pred.get("home_xg"),
        "away_xg": pred.get("away_xg"),
        "btts_yes": pred.get("btts_yes"),
        "over_25": pred.get("over_25"),
        "blend_weights": pred.get("blend_weights"),
        "source_note": pred.get("source_note", "ML + Poisson + market blend"),
        "h_str": pred.get("h_str"),
        "a_str": pred.get("a_str"),
        "hours_to_kickoff": hours_to_kickoff,
        "value_1x2": value_1x2,
        "model_probs_note": "prob_1/prob_x/prob_2 are model probabilities for home/draw/away; value_1x2.ev = model_prob_decimal * odd - 1.",
        "team_news_context": team_news_context,
        "home_absences": team_news_context.get("home_absences"),
        "away_absences": team_news_context.get("away_absences"),
        "home_doubtful": team_news_context.get("home_doubtful"),
        "away_doubtful": team_news_context.get("away_doubtful"),
        "home_suspensions": team_news_context.get("home_suspensions"),
        "away_suspensions": team_news_context.get("away_suspensions"),
        "staff_absences": team_news_context.get("staff_absences"),
    }


def _get_allowed_match_ids_from_our_apis(db: Session) -> set[int]:
    """
    Оставляем только матчи, которые реально существуют в нашей БД
    и относятся к нашему основному источнику данных.
    Без жесткого whitelist по лигам, чтобы все доступные лиги
    автоматически были видны в аналитике.
    """
    rows = (
        db.query(Match.id)
        .join(League, Match.league_id == League.id)
        .filter(Match.source == "football-data.org")
        .distinct()
        .all()
    )
    return {int(row[0]) for row in rows}


@router.get("/upcoming", response_model=UpcomingAnalyticsResponse)
def get_upcoming_analytics(
        days_ahead: int = 7,
        league: str | None = None,
        current_user=Depends(require_pro_plan),
        db: Session = Depends(get_db),
):
    raw_preds = get_cached_predictions()
    if not raw_preds:
        logger.warning("analytics/upcoming: raw_preds is empty")
        return {"matches": []}

    allowed_match_ids = _get_allowed_match_ids_from_our_apis(db)
    if not allowed_match_ids:
        logger.warning("analytics/upcoming: allowed_match_ids is empty")
        return {"matches": []}

    now = pd.Timestamp(utc_now())
    max_date = now + pd.Timedelta(days=days_ahead)

    total_preds = len(raw_preds)
    skipped_invalid = 0
    skipped_match_id_missing = 0
    skipped_match_id_cast = 0
    skipped_not_allowed = 0
    skipped_league = 0
    passed = 0

    upcoming_matches = []

    for p in raw_preds:
        if not _is_valid_upcoming_prediction(p, now, max_date):
            skipped_invalid += 1
            continue

        match_id = p.get("match_id")
        if match_id is None:
            skipped_match_id_missing += 1
            continue

        try:
            match_id = int(match_id)
        except Exception:
            skipped_match_id_cast += 1
            continue

        if match_id not in allowed_match_ids:
            skipped_not_allowed += 1
            continue

        if not _match_league_filter(p, league):
            skipped_league += 1
            continue

        passed += 1

        match_dt = pd.Timestamp(p["match_date"])
        home_xg = _safe_float(p.get("home_xg"), 0.0)
        away_xg = _safe_float(p.get("away_xg"), 0.0)

        top_score_rows = _build_top_scores_from_xg(home_xg, away_xg)
        if not top_score_rows:
            top_score_rows = _build_top_scores_from_score_matrix(p.get("score_matrix"))
        top_scores = [TopScoreOutcome(**item) for item in top_score_rows]

        bk_odds = p.get("bk_odds")
        market_vs_model_divergence = None
        edge_by_outcome = []
        market_data = None

        raw_model_prob_1 = _safe_float(p.get("prob_1"), 0.0) / 100.0
        raw_model_prob_x = _safe_float(p.get("prob_x"), 0.0) / 100.0
        raw_model_prob_2 = _safe_float(p.get("prob_2"), 0.0) / 100.0

        if bk_odds and bk_odds.get("home_win"):
            market_data = remove_margin(bk_odds)

        final_prob_1, final_prob_x, final_prob_2, market_calibration_weight = _calibrate_1x2_with_market(
            model_prob_1=raw_model_prob_1,
            model_prob_x=raw_model_prob_x,
            model_prob_2=raw_model_prob_2,
            market_data=market_data,
            league_code=p.get("league_code"),
        )

        display_blend_weights = p.get("blend_weights")
        if display_blend_weights and isinstance(display_blend_weights, dict) and market_calibration_weight > 0:
            display_blend_weights = dict(display_blend_weights)
            model_scale = max(0.0, 1.0 - market_calibration_weight)

            for key in list(display_blend_weights.keys()):
                display_blend_weights[key] = round(_safe_float(display_blend_weights[key]) * model_scale, 4)

            display_blend_weights["MARKET"] = round(market_calibration_weight, 4)

        if market_data and bk_odds:
            market_prob_1 = _safe_float(market_data.get("market_prob_h"))
            market_prob_x = _safe_float(market_data.get("market_prob_x"))
            market_prob_2 = _safe_float(market_data.get("market_prob_a"))

            market_vs_model_divergence = {
                "П1": round((final_prob_1 - market_prob_1) * 100.0, 2),
                "X": round((final_prob_x - market_prob_x) * 100.0, 2),
                "П2": round((final_prob_2 - market_prob_2) * 100.0, 2),
            }

            edge_by_outcome = [
                OutcomeEdgeItem(
                    outcome="П1",
                    model_prob=round(final_prob_1 * 100.0, 2),
                    market_prob=round(market_prob_1 * 100.0, 2),
                    divergence_pct=round((final_prob_1 - market_prob_1) * 100.0, 2),
                    edge_pct=round((final_prob_1 * _safe_float(bk_odds.get("home_win")) - 1.0) * 100.0, 2),
                ),
                OutcomeEdgeItem(
                    outcome="X",
                    model_prob=round(final_prob_x * 100.0, 2),
                    market_prob=round(market_prob_x * 100.0, 2),
                    divergence_pct=round((final_prob_x - market_prob_x) * 100.0, 2),
                    edge_pct=round((final_prob_x * _safe_float(bk_odds.get("draw")) - 1.0) * 100.0, 2),
                ),
                OutcomeEdgeItem(
                    outcome="П2",
                    model_prob=round(final_prob_2 * 100.0, 2),
                    market_prob=round(market_prob_2 * 100.0, 2),
                    divergence_pct=round((final_prob_2 - market_prob_2) * 100.0, 2),
                    edge_pct=round((final_prob_2 * _safe_float(bk_odds.get("away_win")) - 1.0) * 100.0, 2),
                ),
            ]

        item = UpcomingMatchAnalyticsItem(
            match_id=match_id,
            match_name=p["match_name"],
            league_name=p.get("league_name"),
            match_date=match_dt.to_pydatetime(),
            prob_1=round(final_prob_1 * 100.0, 2),
            prob_x=round(final_prob_x * 100.0, 2),
            prob_2=round(final_prob_2 * 100.0, 2),
            home_xg=home_xg,
            away_xg=away_xg,
            btts_yes=_safe_float(p.get("btts_yes"), 0.0),
            over_25=_safe_float(p.get("over_25"), 0.0),
            bk_odds=bk_odds,
            h_str=_safe_float(p.get("h_str"), 0.0),
            a_str=_safe_float(p.get("a_str"), 0.0),
            top_scores=top_scores,
            blend_weights=display_blend_weights,
            source_note=p.get("source_note", "ML + Poisson + market calibration"),
            market_vs_model_divergence=market_vs_model_divergence,
            edge_by_outcome=edge_by_outcome or None,
        )
        upcoming_matches.append(item)

    deduped = {}
    for match in upcoming_matches:
        deduped[match.match_id] = match

    result = list(deduped.values())
    result.sort(key=lambda x: x.match_date)

    logger.info(
        "analytics/upcoming stats | days_ahead=%s | total_preds=%s | invalid=%s | "
        "match_id_missing=%s | match_id_cast=%s | not_allowed=%s | skipped_league=%s | "
        "passed=%s | deduped_result=%s",
        days_ahead,
        total_preds,
        skipped_invalid,
        skipped_match_id_missing,
        skipped_match_id_cast,
        skipped_not_allowed,
        skipped_league,
        passed,
        len(result),
    )

    return {"matches": result}


def _is_admin_user(user) -> bool:
    role = str(getattr(user, "role", "") or "").lower()
    is_superuser = bool(getattr(user, "is_superuser", False))
    return role in {"admin", "superuser"} or is_superuser


def _check_ai_summary_cooldown(user_id: int, match_id: int) -> int | None:
    now = datetime.now(timezone.utc)
    key = (int(user_id), int(match_id))
    last_called_at = _AI_SUMMARY_LAST_CALLS.get(key)

    if last_called_at:
        delta = now - last_called_at
        cooldown = timedelta(minutes=AI_SUMMARY_COOLDOWN_MINUTES)
        if delta < cooldown:
            remaining = int((cooldown - delta).total_seconds())
            return max(1, remaining)

    _AI_SUMMARY_LAST_CALLS[key] = now
    return None


@router.get("/ai-summary", response_model=AiSummaryResponse)
def get_ai_summary(
        match_id: int,
        refresh_forced: bool = False,
        current_user=Depends(require_pro_plan),
        db: Session = Depends(get_db),
):
    allowed_match_ids = _get_allowed_match_ids_from_our_apis(db)
    if match_id not in allowed_match_ids:
        raise HTTPException(status_code=404, detail="Матч не найден в предстоящей линии.")

    if refresh_forced:
        logger.warning(
            f"⛔ AI refresh forcibly disabled | user={getattr(current_user, 'email', 'unknown')} | match_id={match_id}"
        )
        raise HTTPException(
            status_code=403,
            detail="Принудительное обновление AI-анализа временно отключено. Используется кэш."
        )

    if not _is_admin_user(current_user):
        remaining = _check_ai_summary_cooldown(current_user.id, match_id)
        if remaining is not None:
            raise HTTPException(
                status_code=429,
                detail=f"AI-сводка по этому матчу запрашивается слишком часто. Повторите через {remaining} сек."
            )

    raw_preds = get_cached_predictions()
    if not raw_preds:
        raise HTTPException(status_code=404, detail="Линия предиктов пуста. Попробуйте позже.")

    pred = next((p for p in raw_preds if int(p.get("match_id", -1)) == match_id), None)
    if not pred:
        raise HTTPException(status_code=404, detail="Матч не найден в предиктах.")

    context = _build_match_ai_context(pred)

    try:
        summary = get_match_ai_summary(
            match_name=pred["match_name"],
            match_date=pred.get("match_date"),
            refresh_forced=True,
            match_context=context,
            request_meta={
                "endpoint": "/analytics/ai-summary",
                "user_id": getattr(current_user, "id", None),
                "user_email": getattr(current_user, "email", None),
                "match_id": match_id,
            },
        )
    except Exception as e:
        logger.error(f"❌ Ошибка получения AI summary для матча {match_id}: {e}")
        raise HTTPException(status_code=500, detail="Ошибка при получении AI-сводки.")

    if not summary:
        raise HTTPException(status_code=404, detail="AI-сводка недоступна.")

    return summary
