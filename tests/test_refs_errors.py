"""Тесты обработки ошибок CRUD справочников.

Проверяют ветки api/errors.py и refs/service.py:
400 — валидация, FK, CHECK, неизвестный справочник/поле;
404 — запись не найдена;
409 — дубликат, удаление используемой записи.
"""

import pytest


def _make(client, url: str, payload: dict) -> dict:
    response = client.post(f"/api/refs/{url}", json=payload)
    assert response.status_code == 201, response.get_json()
    return response.get_json()


class TestValidation:
    def test_missing_required_field(self, client):
        response = client.post("/api/refs/device-type", json={})
        assert response.status_code == 400
        body = response.get_json()
        assert "обязательное" in body["error"]
        assert body["details"]["field"] == "name"

    def test_unknown_field(self, client):
        response = client.post(
            "/api/refs/device-type", json={"name": "X", "bogus": 1}
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["fields"] == ["bogus"]

    def test_wrong_type_string(self, client):
        response = client.post("/api/refs/device-type", json={"name": 123})
        assert response.status_code == 400
        assert "строкой" in response.get_json()["error"]

    def test_wrong_type_int(self, client):
        response = client.post(
            "/api/refs/electrical-implementation",
            json={"name": "X", "core_count": "два"},
        )
        assert response.status_code == 400
        assert "целым числом" in response.get_json()["error"]

    def test_empty_string(self, client):
        response = client.post("/api/refs/device-type", json={"name": "   "})
        assert response.status_code == 400

    def test_max_length(self, client):
        response = client.post("/api/refs/setpoint-level", json={"code": "X" * 11})
        assert response.status_code == 400
        assert "длиннее" in response.get_json()["error"]

    def test_unknown_ref(self, client):
        response = client.get("/api/refs/no-such-ref")
        assert response.status_code == 400
        assert "Неизвестный справочник" in response.get_json()["error"]

    def test_update_without_fields(self, client):
        created = _make(client, "device-type", {"name": "X"})
        response = client.put(f"/api/refs/device-type/{created['id']}", json={})
        assert response.status_code == 400
        assert "Нет полей" in response.get_json()["error"]


class TestFK:
    def test_fk_missing_target(self, client):
        response = client.post(
            "/api/refs/device-model",
            json={"name": "M", "device_type_id": 999999, "manufacturer_id": 999999},
        )
        assert response.status_code == 400
        body = response.get_json()
        assert "не найдена" in body["error"]
        assert body["details"]["id"] == 999999

    def test_fk_wrong_type(self, client):
        response = client.post(
            "/api/refs/device-model",
            json={"name": "M", "device_type_id": "1", "manufacturer_id": 1},
        )
        assert response.status_code == 400
        assert "id" in response.get_json()["error"]


class TestUnique:
    def test_duplicate_simple(self, client):
        _make(client, "device-type", {"name": "Датчик"})
        response = client.post("/api/refs/device-type", json={"name": "Датчик"})
        assert response.status_code == 409
        body = response.get_json()
        assert "уже существует" in body["error"]
        assert body["details"]["unique"] == ["name"]

    def test_duplicate_composite(self, client):
        dt = _make(client, "device-type", {"name": "Тип"})
        mf = _make(client, "manufacturer", {"name": "Завод"})
        payload = {
            "name": "Модель",
            "device_type_id": dt["id"],
            "manufacturer_id": mf["id"],
        }
        _make(client, "device-model", payload)
        response = client.post("/api/refs/device-model", json=payload)
        assert response.status_code == 409
        assert set(response.get_json()["details"]["unique"]) == {
            "name",
            "manufacturer_id",
        }

    def test_duplicate_on_update(self, client):
        a = _make(client, "device-type", {"name": "A"})
        _make(client, "device-type", {"name": "B"})
        response = client.put(f"/api/refs/device-type/{a['id']}", json={"name": "B"})
        assert response.status_code == 409

    def test_update_same_value_allowed(self, client):
        created = _make(client, "device-type", {"name": "A"})
        response = client.put(
            f"/api/refs/device-type/{created['id']}", json={"name": "A"}
        )
        assert response.status_code == 200


class TestCheck:
    def test_core_count_positive(self, client):
        response = client.post(
            "/api/refs/electrical-implementation",
            json={"name": "X", "core_count": 0},
        )
        assert response.status_code == 400
        body = response.get_json()
        assert "ограничение" in body["error"]
        assert body["details"]["constraint"].startswith("ck_")


class TestDeleteInUse:
    def test_delete_referenced(self, client):
        dt = _make(client, "device-type", {"name": "Тип"})
        mf = _make(client, "manufacturer", {"name": "Завод"})
        _make(
            client,
            "device-model",
            {
                "name": "Модель",
                "device_type_id": dt["id"],
                "manufacturer_id": mf["id"],
            },
        )
        response = client.delete(f"/api/refs/device-type/{dt['id']}")
        assert response.status_code == 409
        body = response.get_json()
        assert "используется" in body["error"]
        assert body["details"]["constraint"].startswith("fk_")


class TestNotFound:
    def test_delete_missing(self, client):
        response = client.delete("/api/refs/device-type/999999")
        assert response.status_code == 404

    def test_update_missing(self, client):
        response = client.put("/api/refs/device-type/999999", json={"name": "X"})
        assert response.status_code == 404


class TestListArgs:
    def test_negative_offset(self, client):
        response = client.get("/api/refs/device-type?offset=-1")
        assert response.status_code == 400

    def test_non_integer_limit(self, client):
        response = client.get("/api/refs/device-type?limit=abc")
        assert response.status_code == 400
        assert "целым числом" in response.get_json()["error"]

    def test_limit_too_large(self, client):
        response = client.get("/api/refs/device-type?limit=999999")
        assert response.status_code == 400