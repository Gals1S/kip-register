"""Окружение Alembic для Register.

Строка подключения берётся из REGISTER_DATABASE_URL: сначала из
окружения, при отсутствии — из .env в корне проекта (load_dotenv).
Метаданные — из kip_register.db.models. Значение sqlalchemy.url
в alembic.ini не используется.

URL не передаётся через config.set_main_option: configparser
интерпретирует символ '%' (закодированные символы пароля вроде %21)
как подстановку и падает. Поэтому движок создаётся напрямую.
"""

import os
from logging.config import fileConfig

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import create_engine, pool

from kip_register.db.models import Base

# Читает .env из корня проекта; существующие переменные не трогает.
load_dotenv()

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_database_url() -> str:
    """Строка подключения из окружения или .env."""
    url = os.environ.get("REGISTER_DATABASE_URL")
    if not url:
        raise RuntimeError(
            "Не задана переменная окружения REGISTER_DATABASE_URL "
            "и не найден .env с ней"
        )
    return url


def run_migrations_offline() -> None:
    """Offline-режим: генерация SQL без подключения к БД.

    Соответствует сценарию «БД остановлена, миграции применяются
    скриптом» (REG-ADR-002, п. 2.6).
    """
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Online-режим: применение миграций с подключением к БД."""
    connectable = create_engine(get_database_url(), poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()