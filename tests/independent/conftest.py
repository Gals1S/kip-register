"""Дополнительные фикстуры для независимых контрактных тестов.

Не редактирует tests/conftest.py — только дополняет.
Базовые фикстуры (project, refs_set, model_with_signals, model,
empty_model, room, document, session, client) импортируются из
общего tests/conftest.py автоматически.

Дополнения:
- project2 — второй проект для проверки области уникальности (project_id, tag).
- model_v2 — модель с другим набором сигналов (AI1, AO1) для смены модели.
- model_empty_signals — модель с пустым шаблоном сигналов.
- model_no_electrical — модель с сигналом, у которого electrical_implementation_id = NULL.
- model_alt_electrical — модель с сигналом, у которого другой electrical_implementation_id.
- cabinet_id — шкаф-черновик для target_cabinet_id сигнала.
- second_electrical_implementation_id — вторая запись electrical-implementation.
- second_ip_rating_id — вторая запись ip-rating (для override проверок).
- make_device — фабрика приборов для удобства.
- make_ref — фабрика записей справочников через API.
"""

import pytest

from kip_register.db.project import Project
from kip_register.db.model_signal import RefDeviceModelSignal
from kip_register.db.refs import RefDeviceModel
from kip_register.refs.registry import REFS_BY_URL


# ---------------------------------------------------------------------------
# Дополнительные проекты
# ---------------------------------------------------------------------------

@pytest.fixture()
def project2(session) -> Project:
    """Второй проект для проверки области уникальности (project_id, tag)."""
    proj = Project(code="TEST-02", name="Второй проект", tag_prefix="T2")
    session.add(proj)
    session.commit()
    session.refresh(proj)
    return proj


# ---------------------------------------------------------------------------
# Дополнительные записи справочников (для override / вариантов)
# ---------------------------------------------------------------------------

@pytest.fixture()
def second_electrical_implementation_id(session, refs_set) -> int:
    """Вторая запись electrical-implementation (для override проверок)."""
    model = REFS_BY_URL["electrical-implementation"].model
    obj = model(name="0-10 В", core_count=2)
    session.add(obj)
    session.flush()
    session.commit()
    session.refresh(obj)
    return obj.id


@pytest.fixture()
def second_ip_rating_id(session, refs_set) -> int:
    """Вторая запись ip-rating (для override проверок)."""
    model = REFS_BY_URL["ip-rating"].model
    obj = model(code="IP67")
    session.add(obj)
    session.flush()
    session.commit()
    session.refresh(obj)
    return obj.id


@pytest.fixture()
def second_control_system_id(session, refs_set) -> int:
    """Вторая запись control-system (для вариантов)."""
    model = REFS_BY_URL["control-system"].model
    obj = model(name="ПАЗ")
    session.add(obj)
    session.flush()
    session.commit()
    session.refresh(obj)
    return obj.id


# ---------------------------------------------------------------------------
# Дополнительные модели приборов
# ---------------------------------------------------------------------------

@pytest.fixture()
def model_v2(session, refs_set) -> int:
    """Модель с другим набором сигналов (AI1, AO1) — для смены модели.

    Сигналы:
    - AI1: electrical_implementation_id = refs_set['electrical-implementation']
    - AO1: electrical_implementation_id = refs_set['electrical-implementation']
    """
    m = RefDeviceModel(
        name="Модель V2",
        device_type_id=refs_set["device-type"],
        manufacturer_id=refs_set["manufacturer"],
    )
    session.add(m)
    session.flush()
    session.add_all([
        RefDeviceModelSignal(
            ref_device_model_id=m.id,
            position="AI1",
            electrical_implementation_id=refs_set["electrical-implementation"],
        ),
        RefDeviceModelSignal(
            ref_device_model_id=m.id,
            position="AO1",
            electrical_implementation_id=refs_set["electrical-implementation"],
        ),
    ])
    session.commit()
    session.refresh(m)
    return m.id


@pytest.fixture()
def model_empty_signals(session, refs_set) -> int:
    """Модель с пустым шаблоном сигналов."""
    m = RefDeviceModel(
        name="Пустой шаблон",
        device_type_id=refs_set["device-type"],
        manufacturer_id=refs_set["manufacturer"],
    )
    session.add(m)
    session.commit()
    session.refresh(m)
    return m.id


@pytest.fixture()
def model_no_electrical(session, refs_set) -> int:
    """Модель с сигналом AI1, у которого electrical_implementation_id = NULL."""
    m = RefDeviceModel(
        name="Модель без EI",
        device_type_id=refs_set["device-type"],
        manufacturer_id=refs_set["manufacturer"],
    )
    session.add(m)
    session.flush()
    session.add(RefDeviceModelSignal(
        ref_device_model_id=m.id,
        position="AI1",
        electrical_implementation_id=None,
    ))
    session.commit()
    session.refresh(m)
    return m.id


@pytest.fixture()
def model_with_ei_override(session, refs_set, second_electrical_implementation_id) -> int:
    """Модель с сигналом AI1, у которого electrical_implementation_id = второй EI."""
    m = RefDeviceModel(
        name="Модель с другим EI",
        device_type_id=refs_set["device-type"],
        manufacturer_id=refs_set["manufacturer"],
    )
    session.add(m)
    session.flush()
    session.add(RefDeviceModelSignal(
        ref_device_model_id=m.id,
        position="AI1",
        electrical_implementation_id=second_electrical_implementation_id,
    ))
    session.commit()
    session.refresh(m)
    return m.id


# ---------------------------------------------------------------------------
# Шкаф (для target_cabinet_id сигнала)
# ---------------------------------------------------------------------------

@pytest.fixture()
def cabinet_id(session, project) -> int:
    """Шкаф-черновик для target_cabinet_id сигнала.

    API cabinet вне объёма — создаём через session напрямую.
    Импорт Cabinet выполняется внутри фикстуры, чтобы не зависеть
    от точного пути модуля (если он отличается от kip_register.db.cabinet).
    """
    try:
        from kip_register.db.cabinet import Cabinet
    except ImportError:
        from kip_register.db.models import Cabinet
    c = Cabinet(
        project_id=project.id,
        designation="CAB-001",
    )
    session.add(c)
    session.commit()
    session.refresh(c)
    return c.id


# ---------------------------------------------------------------------------
# Хелперы
# ---------------------------------------------------------------------------

@pytest.fixture()
def make_device(client):
    """Фабрика приборов: make_device(project_id, tag, **fields) -> JSON-ответ."""
    def _make(project_id, tag, **fields):
        body = {"project_id": project_id, "tag": tag, **fields}
        resp = client.post("/api/devices", json=body)
        assert resp.status_code == 201, resp.get_json()
        return resp.get_json()
    return _make


@pytest.fixture()
def make_ref(client):
    """Фабрика записей справочников: make_ref(url, **fields) -> JSON-ответ."""
    def _make(url, **fields):
        resp = client.post(f"/api/refs/{url}", json=fields)
        assert resp.status_code == 201, resp.get_json()
        return resp.get_json()
    return _make


@pytest.fixture()
def device_with_model(client, project, model_with_signals):
    """Прибор с моделью (сигналы AI1, DI1). Возвращает полный JSON."""
    resp = client.post("/api/devices", json={
        "project_id": project.id,
        "tag": "PT-001",
        "ref_device_model_id": model_with_signals,
    })
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


@pytest.fixture()
def device_draft(client, project):
    """Прибор-черновик (без модели). Возвращает полный JSON."""
    resp = client.post("/api/devices", json={
        "project_id": project.id,
        "tag": "PT-DRAFT",
    })
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()
