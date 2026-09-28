import argparse
from sqlalchemy.orm import Session
from src.db.database import SessionLocal
from src.db.models import User
from src.utils.security import get_password_hash
from src.utils.logger import logger


def reset_password(email: str, new_password: str):
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == email).first()

        if not user:
            logger.error(f"❌ Пользователь {email} не найден.")
            return

        user.hashed_password = get_password_hash(new_password)
        user.auth_provider = "local"
        user.is_active = True
        db.commit()

        logger.info(f"✅ Пароль успешно обновлен для пользователя: {email}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сброс пароля пользователя")
    parser.add_argument("--email", required=True, help="Email пользователя")
    parser.add_argument("--password", required=True, help="Новый пароль")
    args = parser.parse_args()

    reset_password(args.email, args.password)