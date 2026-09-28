from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import joinedload, Session
from src.api.deps import get_current_user, get_db
from src.db.models import BetDecision, Match, User, League
from src.schemas.api_schemas import BetHistoryResponse
router = APIRouter(prefix="/history", tags=["History"])
@router.get("", response_model=List[BetHistoryResponse])
def get_bet_history(
        limit: int = 50,
        offset: int = 0,
        status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        league: Optional[str] = None,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    query = db.query(BetDecision).options(
        joinedload(BetDecision.match).joinedload(Match.home_team),
        joinedload(BetDecision.match).joinedload(Match.away_team),
        joinedload(BetDecision.match).joinedload(Match.league)
    )
    if status:
        normalized_status = status.strip().lower()
        if normalized_status in ["placed", "settled", "skipped"]:
            query = query.filter(BetDecision.status == normalized_status)
    if date_from:
        query = query.filter(BetDecision.placed_at.isnot(None))
        query = query.filter(BetDecision.placed_at >= date_from)
    if date_to:
        query = query.filter(BetDecision.placed_at.isnot(None))
        query = query.filter(BetDecision.placed_at <= f"{date_to} 23:59:59")
    if league:
        query = query.join(Match, BetDecision.match_id == Match.id).join(League, Match.league_id == League.id)
        query = query.filter((League.code == league) | (League.name == league))
    decisions = query.order_by(BetDecision.placed_at.desc().nullslast(), BetDecision.id.desc()).offset(offset).limit(limit).all()
    result = []
    for bet in decisions:
        match = bet.match
        match_name = f"{match.home_team.name} vs {match.away_team.name}" if match.home_team and match.away_team else f"Match {match.id}"
        placed_str = bet.placed_at.isoformat() if bet.placed_at else "N/A"
        league_name = match.league.name if match and match.league else None
        result.append({
            "bet_id": bet.id,
            "match_id": bet.match_id,
            "match_name": match_name,
            "league_name": league_name,
            "bet_type": bet.bet_type,
            "placed_at": placed_str,
            "status": bet.status,
            "pnl": bet.pnl,
            "stake_amount": bet.stake_amount
        })
    return result
