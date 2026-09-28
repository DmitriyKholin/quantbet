from fastapi import APIRouter, Depends
from typing import List
from src.api.deps import get_current_user
from src.services.bet_decision_service import get_clv_history, get_clv_summary
from src.schemas.api_schemas import CLVResponse, CLVSummaryResponse

router = APIRouter(prefix="/clv", tags=["Analytics"])

@router.get("/history", response_model=List[CLVResponse])
def get_clv(limit: int = 50, offset: int = 0, current_user = Depends(get_current_user)):
    data = get_clv_history(limit=limit, offset=offset)
    return [{
        "date": d["Дата"],
        "match": d["Матч"],
        "bet": d["Исход"],
        "taken": d["Взят"],
        "closing": d["Закрытие"],
        "clv_pct": d["CLV (%)"],
        "status": d["Статус"]
    } for d in data]

@router.get("/summary", response_model=CLVSummaryResponse)
def get_summary(current_user = Depends(get_current_user)):
    return get_clv_summary()