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
from kip_register.db import refs
from kip_register.db.base import Base
from kip_register.db.models import (  # noqa: F401 — регистрирует таблицы
    Base as _ModelsBase,
)
from kip_register.db.session import create_session_factory
from kip_register.db.standard import ProjectStandard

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


# ---------------------------------------------------------------------------
# Фикстуры справочников и проектного стандарта (для тестов приборов)
# ---------------------------------------------------------------------------


@pytest.fixture()
def refs_set(session) -> dict:
    """Создаёт по одной записи в каждом справочнике, нужном прибору.

    Возвращает словарь: url → id. Используется для заполнения
    project_standard и device.
    """
    data: dict[str, int] = {}

    def _add(url: str, **fields) -> int:
        model = __import__(
            "kip_register.refs.registry", fromlist=["REFS_BY_URL"]
        ).REFS_BY_URL[url].model
        obj = model(**fields)
        session.add(obj)
        session.flush()
        data[url] = obj.id
        return obj.id

    _add("device-type", name="Тип")
    _add("manufacturer", name="Завод")
    _add("device-model", name="Модель", device_type_id=data["device-type"],
         manufacturer_id=data["manufacturer"])
    _add("ip-rating", code="IP65")
    _add("ex-marking", code="Ex ia")
    _add("climate-rating", code="У2")
    _add("wetted-material", name="Сталь")
    _add("body-material", name="Алюминий")
    _add("process-connection-type", name="Фланец")
    _add("cable-entry-type", name="M20")
    _add("unit", name="МПа")
    _add("purchase-status", name="Заказано")
    _add("room", number="101", name="Аппаратная")
    _add("mounting-type", name="Кронштейн")
    _add("electrical-implementation", name="4-20 мА", core_count=2)
    _add("setpoint-level", code="HH")
    _add("control-system", name="РСУ")
    _add("document", doc_type="Чертёж", number="001", revision="0", name="Чертёж")

    session.commit()
    return data


@pytest.fixture()
def standard(session, refs_set) -> ProjectStandard:
    """Проектный стандарт с заполненными характеристиками."""
    std = ProjectStandard(
        device_model_id=refs_set["device-model"],
        name="Стандарт 1",
        ip_rating_id=refs_set["ip-rating"],
        ex_marking_id=refs_set["ex-marking"],
        climate_rating_id=refs_set["climate-rating"],
        wetted_material_id=refs_set["wetted-material"],
        body_material_id=refs_set["body-material"],
        process_connection_type_id=refs_set["process-connection-type"],
        process_connection_size="DN50",
        cable_entry_type_id=refs_set["cable-entry-type"],
        cable_entry_count=2,
    )
    session.add(std)
    session.commit()
    session.refresh(std)
    return std


@pytest.fixture()
def empty_standard(session, refs_set) -> ProjectStandard:
    """Проектный стандарт со всеми NULL в характеристиках."""
    std = ProjectStandard(
        device_model_id=refs_set["device-model"],
        name="Пустой стандарт",
    )
    session.add(std)
    session.commit()
    session.refresh(std)
    return std

@pytest.fixture()
def standard_with_signals(session, refs_set) -> ProjectStandard:
    """Проектный стандарт с составом сигналов (AI1, DI1).

    Нужен для тестов автосоздания сигналов: у обычного standard
    шаблонов нет, сигналы не создаются.
    """
    from kip_register.db.standard import ProjectStandardSignal

    std = ProjectStandard(
        device_model_id=refs_set["device-model"],
        name="Стандарт с сигналами",
        ip_rating_id=refs_set["ip-rating"],
    )
    session.add(std)
    session.flush()

    session.add_all([
        ProjectStandardSignal(
            project_standard_id=std.id,
            position="AI1",
            electrical_implementation_id=refs_set["electrical-implementation"],
            setpoint_level_id=refs_set["setpoint-level"],
            setpoint_value=50,
        ),
        ProjectStandardSignal(
            project_standard_id=std.id,
            position="DI1",
        ),
    ])
    session.commit()
    session.refresh(std)
    return std