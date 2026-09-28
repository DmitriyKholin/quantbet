from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from typing import List
from datetime import timedelta
from urllib.parse import quote

from src.api.deps import get_db, require_admin
from src.db.models import User, Subscription, Payment, ContactRequest, BetDecision
from src.schemas.api_schemas import (
    AdminUserResponse,
    AdminSubscriptionResponse,
    AdminPaymentResponse,
    AdminContactRequestResponse,
    AdminSignalsSummaryResponse,
    AdminGrantProRequest,
    AdminUpdateContactStatusRequest,
)
from src.utils.time_utils import utc_now
from src.utils.logger import logger

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/users", response_model=List[AdminUserResponse])
def get_users(
        limit: int = 100,
        offset: int = 0,
        db: Session = Depends(get_db),
        current_admin: User = Depends(require_admin),
):
    users = db.query(User).order_by(User.created_at.desc()).offset(offset).limit(limit).all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "role": u.role,
            "is_active": u.is_active,
            "auth_provider": u.auth_provider,
            "created_at": u.created_at,
        }
        for u in users
    ]


@router.get("/subscriptions", response_model=List[AdminSubscriptionResponse])
def get_subscriptions(
        limit: int = 100,
        offset: int = 0,
        db: Session = Depends(get_db),
        current_admin: User = Depends(require_admin),
):
    subs = (
        db.query(Subscription)
        .options(joinedload(Subscription.user))
        .order_by(Subscription.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": s.id,
            "user_id": s.user_id,
            "user_email": s.user.email if s.user else "Unknown",
            "plan_name": s.plan_name,
            "active_until": s.active_until,
        }
        for s in subs
    ]


@router.get("/payments", response_model=List[AdminPaymentResponse])
def get_payments(
        limit: int = 100,
        offset: int = 0,
        db: Session = Depends(get_db),
        current_admin: User = Depends(require_admin),
):
    payments = (
        db.query(Payment)
        .options(joinedload(Payment.user))
        .order_by(Payment.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": p.id,
            "user_id": p.user_id,
            "user_email": p.user.email if p.user else "Unknown",
            "external_payment_id": p.external_payment_id,
            "plan_name": p.plan_name,
            "amount": p.amount,
            "status": p.status,
            "created_at": p.created_at,
        }
        for p in payments
    ]


@router.get("/contact-requests", response_model=List[AdminContactRequestResponse])
def get_contact_requests(
        limit: int = 100,
        offset: int = 0,
        db: Session = Depends(get_db),
        current_admin: User = Depends(require_admin),
):
    requests = (
        db.query(ContactRequest)
        .order_by(ContactRequest.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "name": r.name,
            "email": r.email,
            "message": r.message,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r in requests
    ]


@router.post("/contact-requests/{request_id}/status", response_model=AdminContactRequestResponse)
def update_contact_request_status(
        request_id: int,
        req: AdminUpdateContactStatusRequest,
        db: Session = Depends(get_db),
        current_admin: User = Depends(require_admin),
):
    contact_request = db.query(ContactRequest).filter(ContactRequest.id == request_id).first()
    if not contact_request:
        raise HTTPException(status_code=404, detail="Contact request not found")

    contact_request.status = req.status
    db.commit()
    db.refresh(contact_request)

    logger.info(
        f"📩 Admin {current_admin.email} changed contact request #{contact_request.id} "
        f"status to {contact_request.status}"
    )

    return {
        "id": contact_request.id,
        "name": contact_request.name,
        "email": contact_request.email,
        "message": contact_request.message,
        "status": contact_request.status,
        "created_at": contact_request.created_at,
    }


@router.get("/contact-requests/{request_id}/reply-link")
def get_contact_request_reply_link(
        request_id: int,
        db: Session = Depends(get_db),
        current_admin: User = Depends(require_admin),
):
    contact_request = db.query(ContactRequest).filter(ContactRequest.id == request_id).first()
    if not contact_request:
        raise HTTPException(status_code=404, detail="Contact request not found")

    subject = quote(f"Re: QuantBet contact request #{contact_request.id}")
    body = quote(
        f"Здравствуйте, {contact_request.name}!\n\n"
        f"Спасибо за ваше обращение.\n\n"
        f"Ваше сообщение:\n{contact_request.message}\n\n"
    )
    mailto = f"mailto:{contact_request.email}?subject={subject}&body={body}"

    return {"mailto": mailto}


@router.get("/signals-summary", response_model=AdminSignalsSummaryResponse)
def get_signals_summary(
        db: Session = Depends(get_db),
        current_admin: User = Depends(require_admin),
):
    total = db.query(BetDecision).count()
    placed = db.query(BetDecision).filter(BetDecision.status == "placed").count()
    settled = db.query(BetDecision).filter(BetDecision.status == "settled").count()
    skipped = db.query(BetDecision).filter(BetDecision.status == "skipped").count()

    settled_bets = db.query(BetDecision).filter(BetDecision.status == "settled").all()
    total_pnl = sum((b.pnl for b in settled_bets if b.pnl is not None))

    return {
        "total_signals": total,
        "placed_signals": placed,
        "settled_signals": settled,
        "skipped_signals": skipped,
        "total_pnl": total_pnl,
    }


@router.post("/users/{user_id}/block")
def block_user(
        user_id: int,
        db: Session = Depends(get_db),
        current_admin: User = Depends(require_admin),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == "admin":
        raise HTTPException(status_code=400, detail="Cannot block an admin")

    user.is_active = False
    db.commit()
    logger.info(f"🛡️ Admin {current_admin.email} BLOCKED user {user.email}")
    return {"status": "success", "message": f"User {user.email} blocked"}


@router.post("/users/{user_id}/unblock")
def unblock_user(
        user_id: int,
        db: Session = Depends(get_db),
        current_admin: User = Depends(require_admin),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_active = True
    db.commit()
    logger.info(f"🛡️ Admin {current_admin.email} UNBLOCKED user {user.email}")
    return {"status": "success", "message": f"User {user.email} unblocked"}


@router.post("/subscriptions/{user_id}/grant-pro")
def grant_pro_subscription(
        user_id: int,
        req: AdminGrantProRequest,
        db: Session = Depends(get_db),
        current_admin: User = Depends(require_admin),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    sub = db.query(Subscription).filter(Subscription.user_id == user_id).first()
    if not sub:
        sub = Subscription(user_id=user.id, plan_name="pro")
        db.add(sub)

    sub.plan_name = "pro"
    now = utc_now()
    current_expiry = sub.active_until if sub.active_until and sub.active_until > now else now
    sub.active_until = current_expiry + timedelta(days=req.days)

    db.commit()
    logger.info(f"💎 Admin {current_admin.email} granted PRO to user {user.email} for {req.days} days")
    return {"status": "success", "message": f"Granted PRO to {user.email} until {sub.active_until}"}