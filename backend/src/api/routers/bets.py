import pandas as pd
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from typing import List, Optional
from sqlalchemy.orm import Session
from src.api.deps import get_current_user, require_pro_plan, get_db
from src.schemas.api_schemas import ValueBetResponse, AnalyzeBetRequest, BetAnalysisResponse
from src.analysis.ml_model import get_cached_predictions
from src.services.decision_service import get_value_bets
from src.services.bet_decision_service import process_and_save_bet
from src.utils.time_utils import utc_now
from src.utils.logger import logger
from src.db.models import Match, League

router = APIRouter(prefix="/bets", tags=["Bets"])

# Все лиги, доступные в системе
ALLOWED_LEAGUES = ["WC", "PL", "PD", "SA", "BL1", "FL1", "CL", "ELC", "DED", "BSA", "PPL", "EC"]

BET_ANALYZE_COOLDOWN_MINUTES = 30
_BET_ANALYZE_LAST_CALLS = {}

@router.get("/value", response_model=List[ValueBetResponse])
def get_current_value_bets(
        days_ahead: int = 3,
        min_edge: float = 3.0,
        league: Optional[str] = None,
        current_user=Depends(get_current_user),
        db: Session = Depends(get_db)
):
    raw_preds = get_cached_predictions()
    if not raw_preds:
        logger.warning("⚠️ /bets/value: кэш и live fallback не дали ни одного предикта.")
        return []

    allowed_ids = {
        int(row[0]) for row in db.query(Match.id)
        .join(League, Match.league_id == League.id)
        .filter(
            Match.source == "football-data.org",
            League.code.in_(ALLOWED_LEAGUES)
        ).all()
    }

    now = pd.Timestamp(utc_now())
    max_date = now + pd.Timedelta(days=days_ahead)
    valid_preds = []

    for p in raw_preds:
        match_id = p.get("match_id")
        if match_id is None or int(match_id) not in allowed_ids:
            continue

        try:
            match_dt = pd.Timestamp(p["match_date"])
        except Exception:
            continue

        if (now - pd.Timedelta(hours=2)) <= match_dt <= max_date:
            if league and league != "ALL":
                if p.get("league_name") != league and p.get("league_code") != league:
                    continue
            item = dict(p)
            item["match_date"] = match_dt.to_pydatetime()
            valid_preds.append(item)

    values = []
    current_utc = utc_now()
    for row in valid_preds:
        found_bets = get_value_bets(row, current_utc, min_edge_pct=min_edge)
        values.extend(found_bets)

    values.sort(key=lambda x: (x["edge"], x["match_date"] or utc_now()), reverse=True)
    return values


def _check_bet_analyze_cooldown(user_id: int, match_id: int, bet_type: str) -> int | None:
    now = datetime.now(timezone.utc)
    key = (int(user_id), int(match_id), str(bet_type))
    last_called_at = _BET_ANALYZE_LAST_CALLS.get(key)

    if last_called_at:
        delta = now - last_called_at
        cooldown = timedelta(minutes=BET_ANALYZE_COOLDOWN_MINUTES)
        if delta < cooldown:
            remaining = int((cooldown - delta).total_seconds())
            return max(1, remaining)

    _BET_ANALYZE_LAST_CALLS[key] = now
    return None


@router.post("/analyze", response_model=BetAnalysisResponse)
def analyze_bet(
        req: AnalyzeBetRequest,
        current_user=Depends(require_pro_plan)
):
    logger.info(f"👤 User {current_user.email} запросил анализ ставки ID: {req.match_id} | {req.bet_type}")

    remaining = _check_bet_analyze_cooldown(current_user.id, req.match_id, req.bet_type)
    if remaining is not None:
        raise HTTPException(
            status_code=429,
            detail=f"AI-анализ этой ставки запрашивается слишком часто. Повторите через {remaining} сек."
        )
    raw_preds = get_cached_predictions()
    if not raw_preds:
        raise HTTPException(status_code=404, detail="Линия предиктов пуста. Попробуйте позже.")

    match_data = next((p for p in raw_preds if p.get("match_id") == req.match_id), None)
    if not match_data:
        raise HTTPException(status_code=404, detail="Матч не найден в линии.")

    try:
        match_data = dict(match_data)
        match_data["match_date"] = pd.Timestamp(match_data["match_date"]).to_pydatetime()
    except Exception:
        raise HTTPException(status_code=400, detail="Некорректная дата матча в линии.")

    found_bets = get_value_bets(match_data, utc_now(), min_edge_pct=0.0)
    target_bet = next((b for b in found_bets if b["bet_type"] == req.bet_type), None)
    if not target_bet:
        raise HTTPException(status_code=400, detail="Коэффициент на этот исход в данный момент недоступен.")

    try:
        target_bet = dict(target_bet)
        target_bet["request_meta"] = {
            "user_email": current_user.email,
            "user_id": current_user.id,
            "endpoint": "/bets/analyze",
            "match_id": req.match_id,
        }
        res = process_and_save_bet(target_bet, bankroll=req.bankroll)
        return {
            "status": res.get("status", "unknown"),
            "already_settled": res.get("already_settled", False),
            "bet_id": res.get("bet_id"),
            "stake_amount": res.get("stake_amount", 0.0),
            "placed_at": res.get("placed_at"),
            "llm_uncertainty": res.get("llm_uncertainty", 0.5),
            "llm_reason": res.get("llm_reason", "No reason provided"),
            "injuries_risk": res.get("injuries_risk", "unknown"),
            "confidence_score": res.get("confidence_score", 0.0),
            "lineup_confirmed": res.get("lineup_confirmed", False),
            "news_freshness_hours": res.get("news_freshness_hours", 999),
            "source_count": res.get("source_count", 0),
            "detailed_reason": res.get("detailed_reason", res.get("llm_reason", "No reason provided")),
            "decision": res.get("decision", {})
        }
    except Exception as e:
        logger.error(f"❌ Ошибка анализа ставки: {e}")
        raise HTTPException(status_code=500, detail="Внутренняя ошибка сервера при анализе.")