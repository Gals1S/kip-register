"""Тесты GET/PUT сигналов (CORE-TASK-006).

GET /api/devices/<id>/signals — список с наследованием от стандарта.
PUT /api/signals/<id> — редактирование переопределяемых полей.
POST/DELETE нет (CORE-ADR-014).
"""

import pytest


def _create_device(client, tag: str = "PT-1", **extra) -> dict:
    payload = {"tag": tag, **extra}
    response = client.post("/api/devices", json=payload)
    assert response.status_code == 201, response.get_json()
    return response.get_json()


def _device_with_signals(client, standard_with_signals) -> dict:
    return _create_device(
        client, "PT-1", project_standard_id=standard_with_signals.id
    )


def _signal_by_position(client, device_id: int, position: str) -> dict:
    body = client.get(f"/api/devices/{device_id}/signals").get_json()
    return next(s for s in body["items"] if s["position"] == position)


class TestGet:
    def test_no_standard_empty(self, client):
        """Прибор без стандарта → пустой список, 200."""
        device = _create_device(client, "PT-1")
        response = client.get(f"/api/devices/{device['id']}/signals")
        assert response.status_code == 200
        assert response.get_json() == {"items": [], "total": 0}

    def test_device_not_found(self, client):
        assert client.get("/api/devices/999999/signals").status_code == 404

    def test_non_integer_device_id(self, client):
        response = client.get("/api/devices/abc/signals")
        assert response.status_code == 404
        assert "application/json" in response.content_type

    def test_inheritance_from_template(
        self, client, standard_with_signals, refs_set
    ):
        """AI1: переопределений нет → значения из шаблона, overrides пуст."""
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")

        assert ai1["electrical_implementation_id"] == refs_set["electrical-implementation"]
        assert ai1["setpoint_level_id"] == refs_set["setpoint-level"]
        assert float(ai1["setpoint_value"]) == 50.0
        assert ai1["control_system_id"] is None
        assert ai1["overrides"] == []

    def test_template_without_values(self, client, standard_with_signals):
        """DI1: шаблон без значений → эффективные NULL, overrides пуст."""
        device = _device_with_signals(client, standard_with_signals)
        di1 = _signal_by_position(client, device["id"], "DI1")
        assert di1["electrical_implementation_id"] is None
        assert di1["setpoint_level_id"] is None
        assert di1["setpoint_value"] is None
        assert di1["overrides"] == []


class TestPut:
    def test_set_control_system(self, client, standard_with_signals, refs_set):
        """PUT control_system_id → 200, значение обновлено."""
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")

        response = client.put(
            f"/api/signals/{ai1['id']}",
            json={"control_system_id": refs_set["control-system"]},
        )
        assert response.status_code == 200
        assert response.get_json()["control_system_id"] == refs_set["control-system"]

    def test_reset_control_system_to_null(
        self, client, standard_with_signals, refs_set
    ):
        """PUT control_system_id = null → сброс в NULL."""
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")
        client.put(
            f"/api/signals/{ai1['id']}",
            json={"control_system_id": refs_set["control-system"]},
        )
        response = client.put(
            f"/api/signals/{ai1['id']}", json={"control_system_id": None}
        )
        assert response.status_code == 200
        assert response.get_json()["control_system_id"] is None

    def test_override_electrical_implementation(
        self, client, standard_with_signals, refs_set
    ):
        """PUT electrical_implementation_id → override."""
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")

        response = client.put(
            f"/api/signals/{ai1['id']}",
            json={"electrical_implementation_id": refs_set["electrical-implementation"]},
        )
        assert response.status_code == 200
        body = response.get_json()
        assert "electrical_implementation_id" in body["overrides"]

    def test_reset_override_to_null(
        self, client, standard_with_signals, refs_set
    ):
        """PUT null на наследуемое → сброс override, значение из шаблона."""
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")
        # Ставим override (значение = шаблону, но override)
        client.put(
            f"/api/signals/{ai1['id']}",
            json={"electrical_implementation_id": refs_set["electrical-implementation"]},
        )
        response = client.put(
            f"/api/signals/{ai1['id']}",
            json={"electrical_implementation_id": None},
        )
        assert response.status_code == 200
        body = response.get_json()
        assert "electrical_implementation_id" not in body["overrides"]
        assert body["electrical_implementation_id"] == refs_set["electrical-implementation"]

    def test_noop_put_updates_updated_at(self, client, standard_with_signals):
        """PUT с тем же значением → updated_at меняется."""
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")
        response = client.put(
            f"/api/signals/{ai1['id']}",
            json={"setpoint_value": ai1["setpoint_value"]},
        )
        assert response.status_code == 200
        assert response.get_json()["updated_at"] != ai1["updated_at"]


class TestErrors:
    def test_signal_not_found(self, client):
        assert client.put("/api/signals/999999", json={"control_system_id": 1}).status_code == 404

    def test_empty_body(self, client, standard_with_signals):
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")
        response = client.put(f"/api/signals/{ai1['id']}", json={})
        assert response.status_code == 400
        assert "Нет полей" in response.get_json()["error"]

    def test_position_immutable(self, client, standard_with_signals):
        """PUT position → unknown (400 fields)."""
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")
        response = client.put(
            f"/api/signals/{ai1['id']}", json={"position": "AI9"}
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["fields"] == ["position"]

    def test_device_id_immutable(self, client, standard_with_signals):
        """PUT device_id → unknown (400 fields)."""
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")
        response = client.put(
            f"/api/signals/{ai1['id']}", json={"device_id": 999}
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["fields"] == ["device_id"]

    def test_fk_not_found(self, client, standard_with_signals):
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")
        response = client.put(
            f"/api/signals/{ai1['id']}", json={"control_system_id": 999999}
        )
        assert response.status_code == 400
        body = response.get_json()
        assert body["details"]["field"] == "control_system_id"
        assert body["details"]["ref"] == "control-system"
        assert body["details"]["id"] == 999999

    def test_fk_wrong_type(self, client, standard_with_signals):
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")
        response = client.put(
            f"/api/signals/{ai1['id']}", json={"control_system_id": "1"}
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["field"] == "control_system_id"

    def test_numeric_wrong_type(self, client, standard_with_signals):
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")
        response = client.put(
            f"/api/signals/{ai1['id']}", json={"setpoint_value": "abc"}
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["field"] == "setpoint_value"

    def test_audit_field_rejected(self, client, standard_with_signals):
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")
        response = client.put(
            f"/api/signals/{ai1['id']}", json={"created_by": "hacker"}
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["fields"] == ["created_by"]

    def test_body_not_json_object(self, client, standard_with_signals):
        device = _device_with_signals(client, standard_with_signals)
        ai1 = _signal_by_position(client, device["id"], "AI1")
        response = client.put(f"/api/signals/{ai1['id']}", json=[1, 2])
        assert response.status_code == 400
        assert "details" not in response.get_json()