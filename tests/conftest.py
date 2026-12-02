"""Общие фикстуры тестов Register.

Тестовая БД: REGISTER_TEST_DATABASE_URL из .env или окружения;
если не задана — REGISTER_DATABASE_URL с именем базы, заменённым
на kip_register_test.

Схема создаётся из метаданных моделей (Base.metadata.create_all):
тесты CRUD проверяют код, а не миграции; схема та же, что в
миграциях (мados/models — источник).

Между тестами — TRUNCATE ... RESTART IDENTITY CASCADE по всем
таблицам, чтобы тесты не влияли друг на друга.
"""

import os

import pytest
from sqlalchemy import create_engine, text

from kip_register.app import create_app
from kip_register.db import refs  # noqa: F401
from kip_register.db.base import Base
from kip_register.db.models import (  # noqa: F401 — регистрирует таблицы
    Base as _ModelsBase,
)
from kip_register.db.session import create_session_factory
from kip_register.db.project import Project
from kip_register.db.room import Room
from kip_register.db.document import Document
from kip_register.db.model_signal import RefDeviceModelSignal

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
# Фикстуры проекта и проектных сущностей
# ---------------------------------------------------------------------------

@pytest.fixture()
def project(session) -> Project:
    """Тестовый проект."""
    proj = Project(code="TEST-01", name="Тестовый проект", tag_prefix="TST")
    session.add(proj)
    session.commit()
    session.refresh(proj)
    return proj

@pytest.fixture()
def room(session, project) -> Room:
    """Тестовое помещение (проектная сущность)."""
    r = Room(
        project_id=project.id,
        number="101",
        name="Аппаратная",
        required_ip_rating_id=None,
    )
    session.add(r)
    session.commit()
    session.refresh(r)
    return r

@pytest.fixture()
def document(session, project, refs_set) -> Document:
    """Тестовый документ (проектная сущность)."""
    doc = Document(
        project_id=project.id,
        doc_type_id=refs_set["document-type"],
        number="001",
        revision="0",
        name="Тестовый чертёж",
    )
    session.add(doc)
    session.commit()
    session.refresh(doc)
    return doc

# ---------------------------------------------------------------------------
# Фикстуры справочников (Библиотека)
# ---------------------------------------------------------------------------

@pytest.fixture()
def refs_set(session) -> dict:
    """Создаёт по одной записи в каждом справочнике, нужном прибору.

    Возвращает словарь: url → id. Используется для заполнения
    ref_device_model и других сущностей.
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
    _add("mounting-type", name="Кронштейн")
    _add("electrical-implementation", name="4-20 мА", core_count=2)
    _add("setpoint-level", code="HH")
    _add("control-system", name="РСУ")
    _add("document-type", name="Чертёж")
    _add("cable-mark", name="КВВГ", core_count=4, core_section=1.5, shield=True, armor=False)

    session.commit()
    return data

@pytest.fixture()
def model_with_signals(session, refs_set) -> int:
    """Модель прибора с библиотечным шаблоном сигналов (AI1, DI1).

    Возвращает ID модели (ref_device_model_id).
    """
    model_id = refs_set["device-model"]
    
    session.add_all([
        RefDeviceModelSignal(
            ref_device_model_id=model_id,
            position="AI1",
            electrical_implementation_id=refs_set["electrical-implementation"],
        ),
        RefDeviceModelSignal(
            ref_device_model_id=model_id,
            position="DI1",
            electrical_implementation_id=None,
        ),
    ])
    session.commit()
    return model_id

@pytest.fixture()
def model(session, refs_set) -> int:
    """Модель прибора с заполненными заводскими характеристиками."""
    from kip_register.db.refs import RefDeviceModel
    m = RefDeviceModel(
        name="Модель с характеристиками",
        device_type_id=refs_set["device-type"],
        manufacturer_id=refs_set["manufacturer"],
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
    session.add(m)
    session.commit()
    session.refresh(m)
    return m.id

@pytest.fixture()
def empty_model(session, refs_set) -> int:
    """Модель прибора без заводских характеристик (все наследуемые поля NULL)."""
    from kip_register.db.refs import RefDeviceModel
    m = RefDeviceModel(
        name="Пустая модель",
        device_type_id=refs_set["device-type"],
        manufacturer_id=refs_set["manufacturer"],
    )
    session.add(m)
    session.commit()
    session.refresh(m)
    return m.id