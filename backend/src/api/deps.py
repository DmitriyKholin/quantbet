from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from src.config import settings
from src.db.database import SessionLocal
from src.db.models import User
from src.utils.time_utils import utc_now
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
def get_request_token(request: Request, bearer_token: str | None = Depends(oauth2_scheme)) -> str | None:
    if bearer_token:
        return bearer_token


    if settings.effective_cookie_auth_enabled:
        cookie_token = request.cookies.get(settings.COOKIE_AUTH_NAME)
        if cookie_token:
            return cookie_token
    return None
def get_current_user(token: str | None = Depends(get_request_token), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Не удалось валидировать учетные данные",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception


    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Аккаунт заблокирован")
    return user
def require_pro_plan(current_user: User = Depends(get_current_user)):
    """Проверка PRO-подписки: явно проверяем статусы free, pro, expired."""
    if current_user.role == "admin":
        return current_user


    sub = current_user.subscription
    if not sub:
        raise HTTPException(status_code=403, detail="Требуется подписка")
    if sub.plan_name != "pro":
        raise HTTPException(status_code=403, detail="Требуется PRO подписка (ваш текущий статус: free)")


    if sub.active_until and sub.active_until < utc_now():
        raise HTTPException(status_code=403, detail="Подписка истекла (expired)")


    return current_user
def require_admin(current_user: User = Depends(get_current_user)):
    """Проверка прав администратора."""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Требуются права администратора")
    return current_user