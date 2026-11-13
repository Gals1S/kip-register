"""Общие фикстуры тестов Register.

Тестовая БД: REGISTER_TEST_DATABASE_URL из .env или окружения;
если не задана — REGISTER_DATABASE_URL с именем базы, заменённым
на kip_register_test.

Схема создаётся из метаданных моделей (Base.metadata.create_all):
тесты CRUD проверяют код, а не миграции; схема та же, что в
миграциях (модели — источник).

Между тестами — TRUNCATE ... RESTART IDENTITY CASCADE по всем
таблицам, чтобы тесты не влияли друг на друга.
"""

import os

import pytest
from sqlalchemy import create_engine, text

from kip_register.app import create_app
from kip_register.db.base import Base
from kip_register.db.models import (  # noqa: F401 — регистрирует таблицы
    Base as _ModelsBase,
)
from kip_register.db.session import create_session_factory

TEST_DB_NAME = "kip_register_test"


def _test_database_url() -> str:
    url = os.environ.get("REGISTER_TEST_DATABASE_URL")
    if url:
        return url
    base = os.environ.get("REGISTER_DATABASE_URL")
    if not base:
        raise RuntimeError(
            "Не задана ни REGISTER_TEST_DATABASE_URL, ни REGISTER_DATABASE_URL"
        )
    # Заменяем имя базы в конце URL.
    head, _, _ = base.rpartition("/")
    return f"{head}/{TEST_DB_NAME}"


@pytest.fixture(scope="session")
def engine():
    """Движок тестовой БД; схема создаётся один раз."""
    eng = create_engine(_test_database_url(), future=True)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture()
def app(engine):
    """Flask-приложение на тестовой БД."""
    application = create_app(_test_database_url())
    application.config.update(TESTING=True)
    yield application


@pytest.fixture()
def client(app):
    """HTTP-клиент Flask."""
    return app.test_client()


@pytest.fixture()
def session(engine):
    """Сессия SQLAlchemy к тестовой БД."""
    factory = create_session_factory(engine)
    s = factory()
    yield s
    s.close()


@pytest.fixture(autouse=True)
def _clean_tables(engine):
    """Очищает все таблицы перед каждым тестом."""
    with engine.begin() as conn:
        tables = ", ".join(
            f'"{name}"' for name in Base.metadata.tables.keys()
        )
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    yield