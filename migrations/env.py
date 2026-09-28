import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# ==========================================
# 1. ДОБАВЛЯЕМ ПУТИ И ИМПОРТЫ ДЛЯ НАШЕГО MVP
# ==========================================
# Указываем Python, где находится корень проекта (чтобы он видел папку src)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

# Импортируем наши настройки (.env) и базовый класс моделей
from src.config import settings
from src.db.models import Base
from src.db.models import User, Subscription
# ==========================================
# 2. СТАНДАРТНАЯ НАСТРОЙКА ALEMBIC
# ==========================================
# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Передаем URL базы данных из нашего config.py (который прочитал .env) прямо в Alembic
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
# ЗДЕСЬ МЫ УКАЗЫВАЕМ ALEMBIC СМОТРЕТЬ НА НАШИ ТАБЛИЦЫ
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()