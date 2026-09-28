import requests
from urllib.parse import urlencode
from datetime import timedelta

from fastapi import APIRouter, Depends
from starlette.responses import RedirectResponse
from sqlalchemy.orm import Session
from src.config import settings
from src.db.models import User, Subscription
from src.api.deps import get_db
from src.api.routers.auth import create_access_token
from src.utils.logger import logger

router = APIRouter(prefix="/oauth", tags=["OAuth"])


@router.get("/google/login")
def google_login():
    """Редирект на страницу авторизации Google"""
    if not settings.GOOGLE_CLIENT_ID:
        logger.warning("⚠️ GOOGLE_CLIENT_ID не задан. Прерывание OAuth flow.")
        return RedirectResponse(f"{settings.FRONTEND_URL}/auth/callback?error=GoogleNotConfigured")

    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "online",
    }
    url = f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"
    return RedirectResponse(url)


@router.get("/google/callback")
def google_callback(code: str, db: Session = Depends(get_db)):
    """Обработка коллбэка от Google, обмен кода на токен и получение профиля"""
    token_url = "https://oauth2.googleapis.com/token"
    data = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "client_secret": settings.GOOGLE_CLIENT_SECRET,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
    }

    try:
        res = requests.post(token_url, data=data, timeout=10)
        res.raise_for_status()
        access_token = res.json().get("access_token")

        user_res = requests.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10
        )
        user_res.raise_for_status()
        user_info = user_res.json()

        email = user_info.get("email")
        full_name = user_info.get("name", "")
        provider_id = user_info.get("id", "")

        return process_oauth_user(db, email, full_name, provider_id, "google")

    except Exception as e:
        logger.error(f"❌ Google OAuth Error: {e}")
        return RedirectResponse(f"{settings.FRONTEND_URL}/auth/callback?error=GoogleAuthFailed")


@router.get("/yandex/login")
def yandex_login():
    """Редирект на страницу авторизации Yandex"""
    if not settings.YANDEX_CLIENT_ID:
        logger.warning("⚠️ YANDEX_CLIENT_ID не задан. Прерывание OAuth flow.")
        return RedirectResponse(f"{settings.FRONTEND_URL}/auth/callback?error=YandexNotConfigured")

    params = {
        "client_id": settings.YANDEX_CLIENT_ID,
        "redirect_uri": settings.YANDEX_REDIRECT_URI,
        "response_type": "code"
    }
    url = f"https://oauth.yandex.ru/authorize?{urlencode(params)}"
    return RedirectResponse(url)


@router.get("/yandex/callback")
def yandex_callback(code: str, db: Session = Depends(get_db)):
    """Обработка коллбэка от Yandex, обмен кода на токен и получение профиля"""
    token_url = "https://oauth.yandex.ru/token"
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "client_id": settings.YANDEX_CLIENT_ID,
        "client_secret": settings.YANDEX_CLIENT_SECRET,
        "redirect_uri": settings.YANDEX_REDIRECT_URI,
    }

    try:
        res = requests.post(token_url, data=data, timeout=10)
        res.raise_for_status()
        access_token = res.json().get("access_token")

        user_res = requests.get(
            "https://login.yandex.ru/info",
            headers={"Authorization": f"OAuth {access_token}"},
            timeout=10
        )
        user_res.raise_for_status()
        user_info = user_res.json()

        email = user_info.get("default_email") or (user_info.get("emails") and user_info["emails"][0])
        full_name = user_info.get("real_name", "")
        provider_id = user_info.get("id", "")

        return process_oauth_user(db, email, full_name, provider_id, "yandex")

    except Exception as e:
        logger.error(f"❌ Yandex OAuth Error: {e}")
        return RedirectResponse(f"{settings.FRONTEND_URL}/auth/callback?error=YandexAuthFailed")


def process_oauth_user(db: Session, email: str, full_name: str, provider_id: str, provider: str):
    """Общая логика создания/авторизации пользователя после успешного OAuth"""
    if not email:
        logger.error(f"OAuth failed: No email provided by {provider}")
        return RedirectResponse(f"{settings.FRONTEND_URL}/auth/callback?error=NoEmailProvided")

    user = db.query(User).filter(User.email == email).first()

    if not user:
        user = User(
            email=email,
            role="client",
            is_active=True,
            auth_provider=provider,
            provider_user_id=str(provider_id),
            full_name=full_name
        )
        db.add(user)
        db.flush()

        sub = Subscription(user_id=user.id, plan_name="free")
        db.add(sub)
        db.commit()
        db.refresh(user)
        logger.info(f"✅ Created new OAuth user: {email} via {provider}")
    else:
        user.auth_provider = provider
        user.provider_user_id = str(provider_id)
        if full_name:
            user.full_name = full_name

        if not user.subscription:
            sub = Subscription(user_id=user.id, plan_name="free")
            db.add(sub)
            logger.info(f"✅ Created missing subscription for existing OAuth user: {email}")

        db.commit()
        db.refresh(user)

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(data={"sub": user.email}, expires_delta=access_token_expires)

    if settings.effective_cookie_auth_enabled:
        redirect = RedirectResponse(f"{settings.FRONTEND_URL}/auth/callback")
        redirect.set_cookie(
            key=settings.COOKIE_AUTH_NAME,
            value=access_token,
            httponly=True,
            secure=settings.COOKIE_SECURE or settings.is_production,
            samesite=settings.COOKIE_SAMESITE,
            max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            domain=settings.COOKIE_DOMAIN or None,
            path="/",
        )
        return redirect

    return RedirectResponse(f"{settings.FRONTEND_URL}/auth/callback?token={access_token}")