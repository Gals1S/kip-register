"""Тесты CRUD и ошибок приборов Register."""

import pytest

def _create(client, project_id: int, model_id: int | None, tag: str = "PT-101", **extra) -> dict:
    payload = {"project_id": project_id, "tag": tag, **extra}
    if model_id is not None:
        payload["ref_device_model_id"] = model_id
    response = client.post("/api/devices", json=payload)
    assert response.status_code == 201, response.get_json()
    return response.get_json()

class TestCrud:
    def test_create_minimal(self, client, project, model_with_signals):
        device = _create(client, project.id, model_with_signals)
        assert device["id"] is not None
        assert device["tag"] == "PT-101"
        assert device["project_id"] == project.id
        assert device["ref_device_model_id"] == model_with_signals
        assert device["created_by"] == "system"
        assert device["updated_by"] == "system"
        assert device["created_at"] is not None
        assert device["updated_at"] is not None

    def test_create_with_level3_fields(self, client, project, model_with_signals, room, refs_set):
        device = _create(
            client,
            project.id,
            model_with_signals,
            range_min=0,
            range_max=100,
            range_unit_id=refs_set["unit"],
            process_medium="вода",
            design_pressure=1.6,
            design_pressure_unit_id=refs_set["unit"],
            design_temperature=120,
            design_temperature_unit_id=refs_set["unit"],
            operating_pressure=1.0,
            operating_pressure_unit_id=refs_set["unit"],
            operating_temperature=80,
            operating_temperature_unit_id=refs_set["unit"],
            process_range_min=0,
            process_range_max=100,
            process_range_unit_id=refs_set["unit"],
            purchase_status_id=refs_set["purchase-status"],
            purchase_basis="заказ",
            room_id=room.id,
            mounting_type_id=refs_set["mounting-type"],
            mounting_drawing_ref="Чертёж-1",
        )
        assert device["range_min"] == 0
        assert device["range_max"] == 100
        assert device["process_medium"] == "вода"
        assert device["room_id"] == room.id

    def test_get(self, client, project, model_with_signals):
        device = _create(client, project.id, model_with_signals)
        response = client.get(f"/api/devices/{device['id']}")
        assert response.status_code == 200
        assert response.get_json()["id"] == device["id"]

    def test_list(self, client, project, model_with_signals):
        _create(client, project.id, model_with_signals, tag="PT-1")
        _create(client, project.id, model_with_signals, tag="PT-2")
        _create(client, project.id, model_with_signals, tag="PT-3")
        response = client.get("/api/devices")
        assert response.status_code == 200
        body = response.get_json()
        assert body["total"] == 3
        assert len(body["items"]) == 3

    def test_list_pagination(self, client, project, model_with_signals):
        for i in range(5):
            _create(client, project.id, model_with_signals, tag=f"PT-{i}")
        response = client.get("/api/devices?limit=2&offset=1")
        body = response.get_json()
        assert body["total"] == 5
        assert len(body["items"]) == 2

    def test_update_fields(self, client, project, model_with_signals):
        device = _create(client, project.id, model_with_signals)
        response = client.put(
            f"/api/devices/{device['id']}",
            json={"process_medium": "пар", "range_min": 10, "range_max": 20},
        )
        assert response.status_code == 200
        updated = response.get_json()
        assert updated["process_medium"] == "пар"
        assert updated["range_min"] == 10
        assert updated["range_max"] == 20
        assert updated["updated_by"] == "system"

    def test_delete(self, client, project, model_with_signals):
        device = _create(client, project.id, model_with_signals)
        response = client.delete(f"/api/devices/{device['id']}")
        assert response.status_code == 204
        response = client.get(f"/api/devices/{device['id']}")
        assert response.status_code == 404

    def test_delete_twice_404(self, client, project, model_with_signals):
        device = _create(client, project.id, model_with_signals)
        client.delete(f"/api/devices/{device['id']}")
        response = client.delete(f"/api/devices/{device['id']}")
        assert response.status_code == 404

class TestValidation:
    def test_missing_required_tag(self, client, project):
        response = client.post(
            "/api/devices", json={"project_id": project.id}
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["field"] == "tag"

    def test_missing_required_project_id(self, client, model_with_signals):
        response = client.post(
            "/api/devices", json={"tag": "PT-1", "ref_device_model_id": model_with_signals}
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["field"] == "project_id"

    def test_create_without_model_is_draft(self, client, project):
        """POST без ref_device_model_id → 201, прибор-черновик (CORE-ADR-014)."""
        response = client.post("/api/devices", json={"project_id": project.id, "tag": "PT-1"})
        assert response.status_code == 201
        body = response.get_json()
        assert body["ref_device_model_id"] is None
        assert body["overrides"] == []

    def test_unknown_field(self, client, project, model_with_signals):
        response = client.post(
            "/api/devices",
            json={"project_id": project.id, "tag": "PT-1", "ref_device_model_id": model_with_signals, "bogus": 1},
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["fields"] == ["bogus"]

    def test_null_in_required_tag(self, client, project):
        response = client.post(
            "/api/devices",
            json={"project_id": project.id, "tag": None},
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["field"] == "tag"

    def test_empty_tag(self, client, project):
        response = client.post(
            "/api/devices",
            json={"project_id": project.id, "tag": "   "},
        )
        assert response.status_code == 400

    def test_wrong_type_range(self, client, project, model_with_signals):
        response = client.post(
            "/api/devices",
            json={
                "project_id": project.id,
                "tag": "PT-1",
                "ref_device_model_id": model_with_signals,
                "range_min": "не число",
            },
        )
        assert response.status_code == 400
        assert "числом" in response.get_json()["error"]

    def test_put_empty_body(self, client, project, model_with_signals):
        device = _create(client, project.id, model_with_signals)
        response = client.put(f"/api/devices/{device['id']}", json={})
        assert response.status_code == 400
        assert "Нет полей" in response.get_json()["error"]

    def test_audit_field_rejected(self, client, project, model_with_signals):
        response = client.post(
            "/api/devices",
            json={
                "project_id": project.id,
                "tag": "PT-1",
                "ref_device_model_id": model_with_signals,
                "created_by": "hacker",
            },
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["fields"] == ["created_by"]

class TestFK:
    def test_model_not_found(self, client, project):
        response = client.post(
            "/api/devices",
            json={"project_id": project.id, "tag": "PT-1", "ref_device_model_id": 999999},
        )
        assert response.status_code == 400
        body = response.get_json()
        assert body["details"]["field"] == "ref_device_model_id"
        assert body["details"]["id"] == 999999

    def test_fk_refs_not_found(self, client, project, model_with_signals):
        response = client.post(
            "/api/devices",
            json={
                "project_id": project.id,
                "tag": "PT-1",
                "ref_device_model_id": model_with_signals,
                "ip_rating_id": 999999,
            },
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["id"] == 999999

    def test_fk_wrong_type(self, client, project, model_with_signals):
        response = client.post(
            "/api/devices",
            json={
                "project_id": project.id,
                "tag": "PT-1",
                "ref_device_model_id": model_with_signals,
                "ip_rating_id": "1",
            },
        )
        assert response.status_code == 400

class TestUnique:
    def test_duplicate_tag_same_project(self, client, project, model_with_signals):
        _create(client, project.id, model_with_signals, tag="PT-1")
        response = client.post(
            "/api/devices",
            json={"project_id": project.id, "tag": "PT-1", "ref_device_model_id": model_with_signals},
        )
        assert response.status_code == 409
        body = response.get_json()
        assert body["details"]["unique"] == ["project_id", "tag"]
        assert body["details"]["values"]["tag"] == "PT-1"

    def test_duplicate_tag_different_project(self, client, project, model_with_signals, session):
        """Одинаковый tag в разных проектах допустим."""
        _create(client, project.id, model_with_signals, tag="PT-1")
        
        from kip_register.db.project import Project
        proj2 = Project(code="TEST-02", name="Второй проект", tag_prefix="T2")
        session.add(proj2)
        session.commit()

        response = client.post(
            "/api/devices",
            json={"project_id": proj2.id, "tag": "PT-1", "ref_device_model_id": model_with_signals},
        )
        assert response.status_code == 201

    def test_duplicate_tag_on_update(self, client, project, model_with_signals):
        d1 = _create(client, project.id, model_with_signals, tag="PT-1")
        _create(client, project.id, model_with_signals, tag="PT-2")
        response = client.put(
            f"/api/devices/{d1['id']}", json={"tag": "PT-2"}
        )
        assert response.status_code == 409

    def test_update_same_tag_allowed(self, client, project, model_with_signals):
        device = _create(client, project.id, model_with_signals, tag="PT-1")
        response = client.put(
            f"/api/devices/{device['id']}", json={"tag": "PT-1"}
        )
        assert response.status_code == 200

class TestCheck:
    def test_range_max_less_than_min(self, client, project, model_with_signals):
        response = client.post(
            "/api/devices",
            json={
                "project_id": project.id,
                "tag": "PT-1",
                "ref_device_model_id": model_with_signals,
                "range_min": 100,
                "range_max": 0,
            },
        )
        assert response.status_code == 400
        body = response.get_json()
        assert body["details"]["code"] == "range_error"
        assert "message" in body["details"]

    def test_range_only_max(self, client, project, model_with_signals):
        """Только range_max, range_min NULL — CHECK пропускает."""
        device = _create(client, project.id, model_with_signals, range_max=100)
        assert device["range_max"] == 100
        assert device["range_min"] is None

    def test_range_equal(self, client, project, model_with_signals):
        device = _create(client, project.id, model_with_signals, range_min=50, range_max=50)
        assert device["range_min"] == 50
        assert device["range_max"] == 50

    def test_put_range_min_conflicts_with_existing_max(self, client, project, model_with_signals):
        """PUT range_min=5 при существующем range_max=4 → 400 range_error."""
        device = _create(client, project.id, model_with_signals, range_min=0, range_max=4)
        response = client.put(
            f"/api/devices/{device['id']}", json={"range_min": 5}
        )
        assert response.status_code == 400
        body = response.get_json()
        assert body["details"]["code"] == "range_error"

    def test_put_range_max_conflicts_with_existing_min(self, client, project, model_with_signals):
        """PUT range_max=3 при существующем range_min=5 → 400 range_error."""
        device = _create(client, project.id, model_with_signals, range_min=5, range_max=10)
        response = client.put(
            f"/api/devices/{device['id']}", json={"range_max": 3}
        )
        assert response.status_code == 400
        body = response.get_json()
        assert body["details"]["code"] == "range_error"

    def test_post_range_min_only_passes(self, client, project, model_with_signals):
        """POST только range_min, range_max NULL → 201 (CHECK проходит на NULL)."""
        device = _create(client, project.id, model_with_signals, range_min=5)
        assert device["range_min"] == 5
        assert device["range_max"] is None

class TestNotFound:
    def test_get_missing(self, client):
        assert client.get("/api/devices/999999").status_code == 404

    def test_put_missing(self, client):
        response = client.put("/api/devices/999999", json={"tag": "X"})
        assert response.status_code == 404

    def test_delete_missing(self, client):
        assert client.delete("/api/devices/999999").status_code == 404

    def test_id_out_of_integer_range(self, client):
        assert client.get("/api/devices/2147483648").status_code == 404
        assert client.get("/api/devices/999999999999999999999").status_code == 404

class TestListArgs:
    def test_negative_offset(self, client):
        assert client.get("/api/devices?offset=-1").status_code == 400

    def test_non_integer_limit(self, client):
        assert client.get("/api/devices?limit=abc").status_code == 400

    def test_limit_too_large(self, client):
        assert client.get("/api/devices?limit=999999").status_code == 400

class TestNoop:
    def test_noop_put_updates_updated_at(self, client, project, model_with_signals):
        """PUT с тем же значением меняет updated_at (контракт 2.5)."""
        device = _create(client, project.id, model_with_signals, process_medium="вода")
        response = client.put(
            f"/api/devices/{device['id']}", json={"process_medium": "вода"}
        )
        assert response.status_code == 200
        updated = response.get_json()
        assert updated["updated_at"] != device["updated_at"]

class TestModelChange:
    def test_model_preview_to_null(self, client, project, model_with_signals):
        """Превью сброса модели в null возвращает все сигналы в to_delete."""
        device = _create(client, project.id, model_with_signals, tag="PT-1")
        
        response = client.get(f"/api/devices/{device['id']}/model-preview?new_model_id=null")
        assert response.status_code == 200
        body = response.get_json()
        assert "AI1" in body["to_delete"]
        assert "DI1" in body["to_delete"]
        assert body["to_create"] == []
        assert body["to_keep"] == []

    def test_change_model_to_null(self, client, project, model_with_signals):
        """Сброс модели в null удаляет все сигналы."""
        device = _create(client, project.id, model_with_signals, tag="PT-1")
        
        response = client.post(
            f"/api/devices/{device['id']}/change-model",
            json={"new_model_id": None}
        )
        assert response.status_code == 200
        updated = response.get_json()
        assert updated["ref_device_model_id"] is None
        
        # Проверяем, что сигналы удалены
        signals_resp = client.get(f"/api/devices/{device['id']}/signals")
        assert signals_resp.get_json()["total"] == 0

    def test_change_model_invalid_reset_fields(self, client, project, model_with_signals):
        """Недопустимые поля в reset_fields возвращают 400."""
        device = _create(client, project.id, model_with_signals, tag="PT-1")
        
        response = client.post(
            f"/api/devices/{device['id']}/change-model",
            json={"new_model_id": None, "reset_fields": ["invalid_field"]}
        )
        assert response.status_code == 400
        assert "invalid_field" in response.get_json()["error"]

class TestPutModelChange:
    def test_put_change_model_forbidden(self, client, project, model_with_signals, empty_model):
        """Смена модели с одной непустой на другую через PUT запрещена (CORE-TASK-010)."""
        device = _create(client, project.id, model_with_signals, tag="PT-1")
        response = client.put(
            f"/api/devices/{device['id']}",
            json={"ref_device_model_id": empty_model}
        )
        assert response.status_code == 400
        body = response.get_json()
        assert body["details"]["field"] == "ref_device_model_id"
        assert "change-model" in body["error"]

    def test_put_assign_model_to_draft_does_not_create_signals(self, client, project, model_with_signals):
        """Первичное назначение модели через PUT НЕ создаёт сигналы (CORE-TASK-010).
        Для создания сигналов требуется явный вызов POST /api/devices/<id>/change-model.
        """
        device = _create(client, project.id, None, tag="PT-1")
        assert device["ref_device_model_id"] is None
        
        response = client.put(
            f"/api/devices/{device['id']}",
            json={"ref_device_model_id": model_with_signals}
        )
        assert response.status_code == 200
        updated = response.get_json()
        assert updated["ref_device_model_id"] == model_with_signals
        
        signals_resp = client.get(f"/api/devices/{device['id']}/signals")
        assert signals_resp.get_json()["total"] == 0  # Сигналы создаются только через change-model

    def test_put_reset_model_to_null_deletes_signals(self, client, project, model_with_signals):
        """Сброс модели в null через PUT удаляет сигналы (§7.3 REG-ARCH-db.md, CORE-TASK-010)."""
        device = _create(client, project.id, model_with_signals, tag="PT-1")
        signals_resp = client.get(f"/api/devices/{device['id']}/signals")
        assert signals_resp.get_json()["total"] == 2
        
        response = client.put(
            f"/api/devices/{device['id']}",
            json={"ref_device_model_id": None}
        )
        assert response.status_code == 200
        updated = response.get_json()
        assert updated["ref_device_model_id"] is None
        
        signals_resp_after = client.get(f"/api/devices/{device['id']}/signals")
        assert signals_resp_after.get_json()["total"] == 0