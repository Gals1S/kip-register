"""CRUD-тесты справочников Register.

Параметризованы по реестру (registry.REFS): один набор тестов
на все 18 справочников. Зависимости по FK создаются автоматически
из sample (маркер <ref:url> заменяется на id созданной записи).
"""

import pytest

from kip_register.refs.registry import REFS, REFS_BY_URL, RefSpec

FK_PREFIX = "<ref:"
FK_SUFFIX = ">"


def _is_fk_marker(value) -> bool:
    return (
        isinstance(value, str)
        and value.startswith(FK_PREFIX)
        and value.endswith(FK_SUFFIX)
    )


def _ensure_ref(client, url: str, cache: dict) -> int:
    """Создаёт запись справочника url (если ещё нет) и возвращает id."""
    if url in cache:
        return cache[url]
    spec = REFS_BY_URL[url]
    payload = _resolve_sample(client, spec, cache)
    response = client.post(f"/api/refs/{url}", json=payload)
    assert response.status_code == 201, response.get_json()
    cache[url] = response.get_json()["id"]
    return cache[url]


def _resolve_sample(client, spec: RefSpec, cache: dict) -> dict:
    """Заменяет маркеры FK в sample на реальные id."""
    payload = {}
    for key, value in spec.sample.items():
        if _is_fk_marker(value):
            ref_url = value[len(FK_PREFIX):-len(FK_SUFFIX)]
            payload[key] = _ensure_ref(client, ref_url, cache)
        else:
            payload[key] = value
    return payload


@pytest.fixture()
def cache() -> dict:
    """Кэш созданных зависимостей (url → id) в рамках теста."""
    return {}


def _updated_value(spec: RefSpec) -> tuple[str, object]:
    """Возвращает (поле, новое значение) для теста обновления.

    Берём первое не-FK поле: str → 'upd', int → значение+1.
    """
    for field_spec in spec.fields:
        if field_spec.kind == "fk":
            continue
        if field_spec.kind == "str":
            return field_spec.name, "upd"
        if field_spec.kind == "int":
            return field_spec.name, 2
    raise AssertionError(f"Нет поля для обновления в {spec.url}")


@pytest.mark.parametrize("spec", REFS, ids=[spec.url for spec in REFS])
def test_create_read_update_delete(client, cache, spec: RefSpec):
    """Полный цикл CRUD для справочника."""
    payload = _resolve_sample(client, spec, cache)

    # Create
    response = client.post(f"/api/refs/{spec.url}", json=payload)
    assert response.status_code == 201, response.get_json()
    created = response.get_json()
    item_id = created["id"]
    assert item_id is not None

    # Аудит: поля заполнены заглушкой system
    assert created["created_by"] == "system"
    assert created["updated_by"] == "system"
    assert created["created_at"] is not None
    assert created["updated_at"] is not None

    # Read (одна запись)
    response = client.get(f"/api/refs/{spec.url}/{item_id}")
    assert response.status_code == 200
    assert response.get_json()["id"] == item_id

    # Read (список)
    response = client.get(f"/api/refs/{spec.url}")
    assert response.status_code == 200
    body = response.get_json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == item_id

    # Update
    field_name, new_value = _updated_value(spec)
    response = client.put(
        f"/api/refs/{spec.url}/{item_id}", json={field_name: new_value}
    )
    assert response.status_code == 200, response.get_json()
    updated = response.get_json()
    assert updated[field_name] == new_value
    assert updated["updated_by"] == "system"

    # Delete
    response = client.delete(f"/api/refs/{spec.url}/{item_id}")
    assert response.status_code == 204

    # После удаления — 404
    response = client.get(f"/api/refs/{spec.url}/{item_id}")
    assert response.status_code == 404
    assert "error" in response.get_json()


@pytest.mark.parametrize("spec", REFS, ids=[spec.url for spec in REFS])
def test_get_missing_returns_404(client, spec: RefSpec):
    """GET несуществующей записи — 404."""
    response = client.get(f"/api/refs/{spec.url}/999999")
    assert response.status_code == 404
    assert "error" in response.get_json()


@pytest.mark.parametrize("spec", REFS, ids=[spec.url for spec in REFS])
def test_list_pagination(client, cache, spec: RefSpec):
    """Список с limit и offset."""
    payload = _resolve_sample(client, spec, cache)
    for i in range(3):
        variant = dict(payload)
        field_name, _ = _updated_value(spec)
        base = payload[field_name]
        variant[field_name] = f"{base}{i}" if isinstance(base, str) else base + i
        response = client.post(f"/api/refs/{spec.url}", json=variant)
        assert response.status_code == 201, response.get_json()