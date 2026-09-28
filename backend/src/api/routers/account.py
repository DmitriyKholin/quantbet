from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.deps import get_current_user, get_db
from src.db.models import User, BetDecision
from src.schemas.api_schemas import (
    DashboardSummaryResponse,
    ChangePasswordRequest,
    GenericMessageResponse,
    AccountProfileResponse,
    UpdateProfileRequest,
)
from src.utils.time_utils import utc_now
from src.config import settings
from src.utils.security import verify_password, get_password_hash
from src.utils.logger import logger

router = APIRouter(prefix="/account", tags=["Account"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_account_summary(
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    sub = current_user.subscription
    plan_name = sub.plan_name if sub else "free"
    active_until = sub.active_until if sub else None
    now = utc_now()
    subscription_status = "free"
    days_left = None

    if plan_name == "pro":
        if active_until and active_until > now:
            subscription_status = "pro"
            days_left = (active_until - now).days
        else:
            subscription_status = "expired"

    total_signals = db.query(BetDecision).filter(
        BetDecision.status.in_(["placed", "settled"])
    ).count()

    settled_bets = db.query(BetDecision).filter(BetDecision.status == "settled").all()
    settled_count = len(settled_bets)
    system_total_pnl = sum((b.pnl for b in settled_bets if b.pnl is not None))
    clv_bets = db.query(BetDecision.clv_pct).filter(BetDecision.clv_pct.isnot(None)).all()
    avg_clv = sum(b[0] for b in clv_bets) / len(clv_bets) if clv_bets else 0.0

    return {
        "plan_name": plan_name,
        "active_until": active_until,
        "system_total_signals": total_signals,
        "settled_count": settled_count,
        "system_total_pnl": system_total_pnl,
        "avg_clv": avg_clv,
        "subscription_status": subscription_status,
        "days_left": max(0, days_left) if days_left is not None else None,
        "pro_price_rub": settings.PRO_PLAN_PRICE_RUB,
    }


@router.get("/profile", response_model=AccountProfileResponse)
def get_account_profile(current_user: User = Depends(get_current_user)):
    return {
        "email": current_user.email,
        "full_name": current_user.full_name,
        "auth_provider": current_user.auth_provider,
        "has_password": bool(current_user.hashed_password),
    }


@router.post("/profile", response_model=GenericMessageResponse)
def update_account_profile(
        req: UpdateProfileRequest,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    full_name = req.full_name.strip()

    if len(full_name) < 2:
        raise HTTPException(status_code=400, detail="Имя должно содержать минимум 2 символа")
    if len(full_name) > 255:
        raise HTTPException(status_code=400, detail="Имя слишком длинное")

    db_user = db.query(User).filter(User.id == current_user.id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    db_user.full_name = full_name
    db.commit()

    logger.info(f"👤 User {db_user.email} updated full_name to: {full_name}")

    return {
        "status": "success",
        "message": "Имя успешно обновлено",
    }


@router.post("/change-password", response_model=GenericMessageResponse)
def change_password(
        req: ChangePasswordRequest,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user)
):
    if current_user.hashed_password is None or current_user.auth_provider != "local":
        provider_name = current_user.auth_provider.capitalize() if current_user.auth_provider else "OAuth"
        raise HTTPException(
            status_code=400,
            detail=f"Для этого аккаунта смена пароля недоступна. Используйте вход через {provider_name}.",
        )

    if len(req.new_password) < 6:
        raise HTTPException(status_code=400, detail="Новый пароль должен содержать минимум 6 символов")
    if req.current_password == req.new_password:
        raise HTTPException(status_code=400, detail="Новый пароль должен отличаться от текущего")

    db_user = db.query(User).filter(User.id == current_user.id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    if not verify_password(req.current_password, db_user.hashed_password):
        raise HTTPException(status_code=400, detail="Текущий пароль указан неверно")

    db_user.hashed_password = get_password_hash(req.new_password)
    db.commit()

    logger.info(f"🔐 User {db_user.email} successfully changed password")

    return {
        "status": "success",
        "message": "Пароль успешно изменен",
    }