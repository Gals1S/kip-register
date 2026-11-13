"""Подключение к PostgreSQL и фабрика сессий.

Строка подключения берётся из переменной окружения REGISTER_DATABASE_URL.
Значение по умолчанию читается из файла .env в корне проекта
(load_dotenv не перезаписывает уже заданную переменную).
"""

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Читает .env из корня проекта; существующие переменные не трогает.
load_dotenv()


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


def create_db_engine(database_url: str | None = None):
    """Создаёт движок SQLAlchemy."""
    url = database_url or get_database_url()
    return create_engine(url, future=True)


def create_session_factory(engine) -> sessionmaker[Session]:
    """Создаёт фабрику сессий."""
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)