from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status, Form, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from jose import jwt

from src.config import settings
from src.db.models import User, Subscription
from src.api.deps import get_db, get_current_user
from src.schemas.api_schemas import (
    Token,
    UserResponse,
    RegisterRequest,
    ForgotPasswordRequest,
    GenericMessageResponse,
)
from src.utils.time_utils import utc_now
from src.utils.security import verify_password, get_password_hash
from src.utils.logger import logger
from src.services.email_service import send_registration_credentials_email


router = APIRouter(prefix="/auth", tags=["Auth"])


def create_access_token(data: dict, expires_delta: timedelta):
    to_encode = data.copy()
    expire = utc_now() + expires_delta
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def set_auth_cookie(response: Response, token: str, expires_in: int):
    max_age = expires_in
    response.set_cookie(
        key=settings.COOKIE_AUTH_NAME,
        value=token,
        httponly=True,
        secure=settings.COOKIE_SECURE or settings.is_production,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        domain=settings.COOKIE_DOMAIN or None,
        path="/",
    )


def clear_auth_cookie(response: Response):
    response.delete_cookie(
        key=settings.COOKIE_AUTH_NAME,
        domain=settings.COOKIE_DOMAIN or None,
        path="/",
        secure=settings.COOKIE_SECURE or settings.is_production,
        samesite=settings.COOKIE_SAMESITE,
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == req.email).first():
        raise HTTPException(status_code=400, detail="Email уже зарегистрирован")

    plain_password = req.password

    new_user = User(
        email=req.email,
        hashed_password=get_password_hash(plain_password),
        role="client",
        is_active=True
    )
    db.add(new_user)
    db.flush()

    sub = Subscription(user_id=new_user.id, plan_name="free")
    db.add(sub)

    db.commit()
    db.refresh(new_user)

    try:
        send_registration_credentials_email(
            to_email=new_user.email,
            login=new_user.email,
            password=plain_password
        )
    except Exception as e:
        logger.exception(
            f"📧 Unexpected error while sending registration email to {new_user.email}: {e}"
        )

    return new_user


@router.post("/login", response_model=Token)
def login_for_access_token(
        response: Response,
        form_data: OAuth2PasswordRequestForm = Depends(),
        remember_me: bool = Form(False),
        db: Session = Depends(get_db)
):
    logger.info(f"🔐 LOGIN ATTEMPT: username={form_data.username} | remember_me={remember_me}")

    user = db.query(User).filter(User.email == form_data.username).first()
    logger.info(f"🔐 LOGIN STEP: user_lookup_done | found={bool(user)}")

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный email или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Аккаунт заблокирован",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user.hashed_password is None:
        provider_name = user.auth_provider.capitalize() if user.auth_provider and user.auth_provider != "local" else "OAuth"
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Для этого аккаунта вход по паролю недоступен. Используйте вход через {provider_name}.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    logger.info(f"🔐 LOGIN STEP: verify_password_start | email={user.email}")
    password_ok = verify_password(form_data.password, user.hashed_password)
    logger.info(f"🔐 LOGIN STEP: verify_password_done | email={user.email} | ok={password_ok}")

    if not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный email или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if remember_me:
        access_token_expires = timedelta(days=settings.REMEMBER_ME_EXPIRE_DAYS)
        expires_in = settings.REMEMBER_ME_EXPIRE_DAYS * 24 * 60 * 60
    else:
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        expires_in = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60

    access_token = create_access_token(
        data={"sub": user.email},
        expires_delta=access_token_expires
    )

    if settings.effective_cookie_auth_enabled:
        set_auth_cookie(response, access_token, expires_in)

    logger.info(f"✅ LOGIN SUCCESS | email={user.email}")

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": expires_in,
    }


@router.post("/logout", response_model=GenericMessageResponse)
def logout(response: Response):
    clear_auth_cookie(response)
    return {
        "status": "success",
        "message": "Сессия завершена"
    }


@router.post("/forgot-password", response_model=GenericMessageResponse)
def forgot_password(req: ForgotPasswordRequest, db: Session = Depends(get_db)):
    generic_response = {
        "status": "success",
        "message": "Если аккаунт существует, инструкция по восстановлению пароля будет отправлена на email или доступна через поддержку."
    }

    user = db.query(User).filter(User.email == req.email).first()
    if not user:
        logger.info(f"🔐 Forgot password requested for unknown email: {req.email}")
        return generic_response

    if user.auth_provider != "local" or user.hashed_password is None:
        logger.info(
            f"🔐 Forgot password requested for OAuth account: {req.email} | provider={user.auth_provider}"
        )
        return generic_response

    logger.info(
        f"🔐 Forgot password requested for local account: {req.email}. "
        f"MVP mode without SMTP: redirect user to support/manual reset."
    )
    return generic_response


@router.get("/me", response_model=UserResponse)
def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user