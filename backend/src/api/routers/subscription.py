from fastapi import APIRouter, Depends, HTTPException
from src.api.deps import get_current_user
from src.db.models import User
from src.schemas.api_schemas import SubscriptionResponse
from src.utils.time_utils import utc_now
router = APIRouter(prefix="/subscription", tags=["Subscription"])
@router.get("/me", response_model=SubscriptionResponse)
def get_my_subscription(current_user: User = Depends(get_current_user)):
    sub = current_user.subscription
    # Fallback: Если у юзера нет записи о подписке, возвращаем дефолтную free,
    # чтобы не ломать фронтенд выбросом 404 ошибки в процессе логина.
    if not sub:
        return {
            "plan_name": "free",
            "status": "free",
            "active_until": None,
            "is_active": True,
            "role": current_user.role,
            "can_use_pro_features": current_user.role == "admin",
            "days_left": None
        }
    now = utc_now()
    is_active = True
    days_left = None
    status = "free"

    if sub.plan_name == "pro":
        if sub.active_until and sub.active_until > now:
            status = "pro"
            days_left = (sub.active_until - now).days
        else:
            status = "expired"
            is_active = False
    can_use_pro = (status == "pro") or current_user.role == "admin"

    return {
        "plan_name": sub.plan_name,
        "status": status,
        "active_until": sub.active_until,
        "is_active": is_active,
        "role": current_user.role,
        "can_use_pro_features": can_use_pro,
        "days_left": max(0, days_left) if days_left is not None else None
    }
