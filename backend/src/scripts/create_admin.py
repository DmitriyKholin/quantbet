import argparse
from datetime import timedelta
from sqlalchemy.orm import Session
from src.db.database import SessionLocal
from src.db.models import User, Subscription
from src.utils.security import get_password_hash # ИСПРАВЛЕНИЕ: Используем единый метод
from src.utils.time_utils import utc_now
from src.utils.logger import logger

def create_user(email: str, password: str, role: str, plan: str):
    with SessionLocal() as db:
        if db.query(User).filter(User.email == email).first():
            logger.error(f"❌ Пользователь {email} уже существует!")
            return

        hashed_pw = get_password_hash(password)
        new_user = User(
            email=email,
            hashed_password=hashed_pw,
            role=role,
            is_active=True
        )
        db.add(new_user)
        db.flush() # Получаем ID юзера

        # Создаем подписку
        active_until = utc_now() + timedelta(days=365) if plan != "free" else None
        new_sub = Subscription(
            user_id=new_user.id,
            plan_name=plan,
            active_until=active_until
        )
        db.add(new_sub)
        db.commit()
        logger.info(f"✅ Успешно создан пользователь: {email} | Роль: {role} | План: {plan}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Создание пользователя для API")
    parser.add_argument("--email", required=True, help="Email пользователя")
    parser.add_argument("--password", required=True, help="Пароль")
    parser.add_argument("--role", default="admin", help="admin или client")
    parser.add_argument("--plan", default="pro", help="free или pro")

    args = parser.parse_args()
    create_user(args.email, args.password, args.role, args.plan)

# Запуск: python -m src.scripts.create_admin --email admin@quant.com --password superpass123