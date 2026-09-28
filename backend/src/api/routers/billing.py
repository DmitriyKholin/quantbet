import uuid
from datetime import timedelta
from typing import List
from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from yookassa import Configuration, Payment as YooPayment
from yookassa.domain.notification import WebhookNotificationFactory, WebhookNotificationEventType
from src.api.deps import get_current_user, get_db
from src.db.models import User, Subscription, Payment
from src.utils.time_utils import utc_now
from src.utils.logger import logger
from src.schemas.api_schemas import (
    CheckoutRequest,
    CheckoutResponse,
    WebhookResponse,
    PaymentHistoryResponse,
    PaymentStatusRefreshResponse,
)
from src.config import settings

router = APIRouter(prefix="/billing", tags=["Billing"])

Configuration.account_id = settings.YOOKASSA_SHOP_ID
Configuration.secret_key = settings.YOOKASSA_SECRET_KEY

PRICES = {
    "pro": settings.PRO_PLAN_PRICE_RUB
}


def _apply_success_payment(db: Session, db_payment: Payment, plan_name: str, user_id: int | None) -> dict:
    if db_payment.status == "succeeded":
        logger.info(f"⚡ Платеж {db_payment.external_payment_id} уже обработан ранее.")
        return {"status": "ok", "message": "Already processed", "payment_status": "succeeded"}

    db_payment.status = "succeeded"

    if user_id:
        sub = db.query(Subscription).filter(Subscription.user_id == int(user_id)).first()
        if sub:
            sub.plan_name = plan_name
            current_expiry = sub.active_until if sub.active_until and sub.active_until > utc_now() else utc_now()
            sub.active_until = current_expiry + timedelta(days=30)
            db.commit()
            logger.info(
                f"✅ Подписка юзера {user_id} обновлена до {plan_name}. Действует до {sub.active_until}"
            )
            return {"status": "ok", "message": "Subscription updated", "payment_status": "succeeded"}

    db.commit()
    return {"status": "ok", "message": "Payment marked as succeeded", "payment_status": "succeeded"}


@router.post("/checkout", response_model=CheckoutResponse)
def create_checkout_session(
        req: CheckoutRequest,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    if req.plan_name not in PRICES:
        raise HTTPException(status_code=400, detail="Неизвестный план подписки. Доступны: pro.")

    amount = PRICES[req.plan_name]
    idempotence_key = str(uuid.uuid4())

    try:
        payment = YooPayment.create({
            "amount": {
                "value": f"{amount}.00",
                "currency": "RUB"
            },
            "confirmation": {
                "type": "redirect",
                "return_url": f"{settings.FRONTEND_URL}/dashboard/subscription/success"
            },
            "capture": True,
            "description": f"Подписка {req.plan_name.upper()} для {current_user.email}",
            "receipt": {
                "customer": {
                    "email": current_user.email
                },
                "items": [
                    {
                        "description": f"Подписка {req.plan_name.upper()} (30 дней)",
                        "quantity": "1.00",
                        "amount": {
                            "value": f"{amount}.00",
                            "currency": "RUB"
                        },
                        "vat_code": 1,
                        "payment_subject": "service",
                        "payment_mode": "full_payment"
                    }
                ]
            },
            "metadata": {
                "user_id": current_user.id,
                "plan_name": req.plan_name
            }
        }, idempotence_key)

        new_payment = Payment(
            user_id=current_user.id,
            external_payment_id=payment.id,
            plan_name=req.plan_name,
            amount=amount,
            status="pending"
        )
        db.add(new_payment)
        db.commit()

        logger.info(f"💳 Создан платеж для {current_user.email}. ID: {payment.id}")

        return {
            "checkout_url": payment.confirmation.confirmation_url,
            "payment_id": payment.id,
            "plan_name": req.plan_name,
            "status": "pending"
        }
    except Exception as e:
        logger.error(f"❌ Ошибка создания платежа ЮKassa: {e}")
        raise HTTPException(status_code=500, detail="Ошибка при создании сессии оплаты.")


@router.get("/history", response_model=List[PaymentHistoryResponse])
def get_billing_history(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    payments = db.query(Payment).filter(Payment.user_id == current_user.id).order_by(Payment.created_at.desc()).all()
    return [
        {
            "payment_id": p.external_payment_id,
            "plan_name": p.plan_name,
            "amount": p.amount,
            "status": p.status,
            "created_at": p.created_at
        }
        for p in payments
    ]


@router.post("/refresh-status", response_model=PaymentStatusRefreshResponse)
def refresh_billing_status(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    db_payment = db.query(Payment).filter(
        Payment.user_id == current_user.id
    ).order_by(Payment.created_at.desc()).first()

    if not db_payment:
        return {
            "status": "not_found",
            "message": "Платежей не найдено.",
            "payment_status": None,
            "subscription_status": current_user.subscription.plan_name if current_user.subscription else "free",
            "is_processing": False,
        }

    try:
        yoo_payment = YooPayment.find_one(db_payment.external_payment_id)
        yoo_status = str(getattr(yoo_payment, "status", "") or "").lower()

        logger.info(
            f"🔄 Ручное обновление статуса платежа {db_payment.external_payment_id} для {current_user.email}: {yoo_status}"
        )

        if yoo_status == "succeeded":
            metadata = getattr(yoo_payment, "metadata", {}) or {}
            plan_name = metadata.get("plan_name") or db_payment.plan_name or "pro"
            user_id = metadata.get("user_id") or current_user.id

            res = _apply_success_payment(db, db_payment, plan_name, int(user_id) if user_id else current_user.id)
            sub = db.query(Subscription).filter(Subscription.user_id == current_user.id).first()

            return {
                "status": "succeeded",
                "message": "Оплата подтверждена. Подписка обновлена.",
                "payment_status": "succeeded",
                "subscription_status": sub.plan_name if sub else "free",
                "is_processing": False,
            }

        if yoo_status in ["pending", "waiting_for_capture"]:
            db_payment.status = "pending"
            db.commit()
            sub = db.query(Subscription).filter(Subscription.user_id == current_user.id).first()

            return {
                "status": "processing",
                "message": "Платеж в обработке. Billing webhook может прийти с задержкой.",
                "payment_status": yoo_status,
                "subscription_status": sub.plan_name if sub else "free",
                "is_processing": True,
            }

        if yoo_status:
            db_payment.status = yoo_status
            db.commit()
            sub = db.query(Subscription).filter(Subscription.user_id == current_user.id).first()

            return {
                "status": "updated",
                "message": f"Статус платежа обновлен: {yoo_status}.",
                "payment_status": yoo_status,
                "subscription_status": sub.plan_name if sub else "free",
                "is_processing": False,
            }

        return {
            "status": "unknown",
            "message": "Не удалось определить статус платежа.",
            "payment_status": db_payment.status,
            "subscription_status": current_user.subscription.plan_name if current_user.subscription else "free",
            "is_processing": db_payment.status == "pending",
        }
    except Exception as e:
        logger.error(f"❌ Ошибка ручного обновления статуса платежа {db_payment.external_payment_id}: {e}")
        raise HTTPException(status_code=500, detail="Ошибка при обновлении статуса оплаты.")


@router.post("/webhook", response_model=WebhookResponse)
async def billing_webhook(request: Request, secret: str = "", db: Session = Depends(get_db)):
    if secret != settings.YOOKASSA_SECRET_KEY:
        logger.warning(f"⚠️ Отклонен запрос к webhook. Неверный или отсутствующий secret: {secret}")
        raise HTTPException(status_code=403, detail="Forbidden: Invalid webhook secret")

    payload = await request.json()
    logger.info("🔔 Получен вебхук от ЮKassa")

    try:
        notification_object = WebhookNotificationFactory().create(payload)
        response_object = notification_object.object

        if notification_object.event == WebhookNotificationEventType.PAYMENT_SUCCEEDED:
            payment_id = response_object.id
            metadata = response_object.metadata
            user_id = metadata.get("user_id")
            plan_name = metadata.get("plan_name", "pro")

            db_payment = db.query(Payment).filter(Payment.external_payment_id == payment_id).first()
            if not db_payment:
                logger.warning(f"⚠️ Платеж {payment_id} не найден в БД!")
                return {"status": "error", "message": "Payment not found"}

            return _apply_success_payment(db, db_payment, plan_name, int(user_id) if user_id else None)

        return {"status": "ignored", "message": "Event type not target"}
    except Exception as e:
        logger.error(f"❌ Ошибка обработки вебхука: {e}")
        return {"status": "error", "message": str(e)}