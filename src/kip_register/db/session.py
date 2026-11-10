"""Подключение к PostgreSQL и фабрика сессий.

Строка подключения берётся из переменной окружения REGISTER_DATABASE_URL.
Конкретные параметры портативной сборки PostgreSQL задаются при
развёртывании, а не в коде.
"""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


def get_database_url() -> str:
    """Возвращает строку подключения из окружения.

    Формат: postgresql+psycopg://user:password@host:port/dbname
    """
    url = os.environ.get("REGISTER_DATABASE_URL")
    if not url:
        raise RuntimeError(
            "Не задана переменная окружения REGISTER_DATABASE_URL"
        )
    return url


def create_db_engine():
    """Создаёт движок SQLAlchemy."""
    return create_engine(get_database_url(), future=True)


def create_session_factory(engine) -> sessionmaker[Session]:
    """Создаёт фабрику сессий."""
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)