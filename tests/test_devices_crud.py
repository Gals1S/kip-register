"""Тесты CRUD и ошибок приборов Register."""

import pytest


def _create(client, standard_id: int, tag: str = "PT-101", **extra) -> dict:
    payload = {"tag": tag, "project_standard_id": standard_id, **extra}
    response = client.post("/api/devices", json=payload)
    assert response.status_code == 201, response.get_json()
    return response.get_json()


class TestCrud:
    def test_create_minimal(self, client, standard):
        device = _create(client, standard.id)
        assert device["id"] is not None
        assert device["tag"] == "PT-101"
        assert device["project_standard_id"] == standard.id
        assert device["created_by"] == "system"
        assert device["updated_by"] == "system"
        assert device["created_at"] is not None
        assert device["updated_at"] is not None

    def test_create_with_level3_fields(self, client, standard, refs_set):
        device = _create(
            client,
            standard.id,
            range_min=0,
            range_max=100,
            range_unit_id=refs_set["unit"],
            process_medium="вода",
            design_pressure=1.6,
            design_temperature=120,
            operating_pressure=1.0,
            operating_temperature=80,
            process_range="0..100",
            purchase_status_id=refs_set["purchase-status"],
            purchase_basis="заказ",
            room_id=refs_set["room"],
            mounting_type_id=refs_set["mounting-type"],
            mounting_drawing_ref="Чертёж-1",
        )
        assert device["range_min"] == 0
        assert device["range_max"] == 100
        assert device["process_medium"] == "вода"
        assert device["room_id"] == refs_set["room"]

    def test_get(self, client, standard):
        device = _create(client, standard.id)
        response = client.get(f"/api/devices/{device['id']}")
        assert response.status_code == 200
        assert response.get_json()["id"] == device["id"]

    def test_list(self, client, standard):
        _create(client, standard.id, tag="PT-1")
        _create(client, standard.id, tag="PT-2")
        _create(client, standard.id, tag="PT-3")
        response = client.get("/api/devices")
        assert response.status_code == 200
        body = response.get_json()
        assert body["total"] == 3
        assert len(body["items"]) == 3

    def test_list_pagination(self, client, standard):
        for i in range(5):
            _create(client, standard.id, tag=f"PT-{i}")
        response = client.get("/api/devices?limit=2&offset=1")
        body = response.get_json()
        assert body["total"] == 5
        assert len(body["items"]) == 2

    def test_update_fields(self, client, standard):
        device = _create(client, standard.id)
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

    def test_delete(self, client, standard):
        device = _create(client, standard.id)
        response = client.delete(f"/api/devices/{device['id']}")
        assert response.status_code == 204
        response = client.get(f"/api/devices/{device['id']}")
        assert response.status_code == 404

    def test_delete_twice_404(self, client, standard):
        device = _create(client, standard.id)
        client.delete(f"/api/devices/{device['id']}")
        response = client.delete(f"/api/devices/{device['id']}")
        assert response.status_code == 404


class TestValidation:
    def test_missing_required_tag(self, client, standard):
        response = client.post(
            "/api/devices", json={"project_standard_id": standard.id}
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["field"] == "tag"

    def test_create_without_standard_is_draft(self, client):
        """POST без project_standard_id → 201, прибор-черновик (CORE-ADR-014)."""
        response = client.post("/api/devices", json={"tag": "PT-1"})
        assert response.status_code == 201
        body = response.get_json()
        assert body["project_standard_id"] is None
        assert body["overrides"] == []

    def test_unknown_field(self, client, standard):
        response = client.post(
            "/api/devices",
            json={"tag": "PT-1", "project_standard_id": standard.id, "bogus": 1},
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["fields"] == ["bogus"]

    def test_null_in_required_tag(self, client, standard):
        response = client.post(
            "/api/devices",
            json={"tag": None, "project_standard_id": standard.id},
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["field"] == "tag"

    def test_empty_tag(self, client, standard):
        response = client.post(
            "/api/devices",
            json={"tag": "   ", "project_standard_id": standard.id},
        )
        assert response.status_code == 400

    def test_wrong_type_range(self, client, standard):
        response = client.post(
            "/api/devices",
            json={
                "tag": "PT-1",
                "project_standard_id": standard.id,
                "range_min": "не число",
            },
        )
        assert response.status_code == 400
        assert "числом" in response.get_json()["error"]

    def test_put_empty_body(self, client, standard):
        device = _create(client, standard.id)
        response = client.put(f"/api/devices/{device['id']}", json={})
        assert response.status_code == 400
        assert "Нет полей" in response.get_json()["error"]

    def test_audit_field_rejected(self, client, standard):
        response = client.post(
            "/api/devices",
            json={
                "tag": "PT-1",
                "project_standard_id": standard.id,
                "created_by": "hacker",
            },
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["fields"] == ["created_by"]


class TestFK:
    def test_standard_not_found(self, client):
        response = client.post(
            "/api/devices",
            json={"tag": "PT-1", "project_standard_id": 999999},
        )
        assert response.status_code == 400
        body = response.get_json()
        assert body["details"]["field"] == "project_standard_id"
        assert body["details"]["id"] == 999999

    def test_fk_refs_not_found(self, client, standard):
        response = client.post(
            "/api/devices",
            json={
                "tag": "PT-1",
                "project_standard_id": standard.id,
                "ip_rating_id": 999999,
            },
        )
        assert response.status_code == 400
        assert response.get_json()["details"]["id"] == 999999

    def test_fk_wrong_type(self, client, standard):
        response = client.post(
            "/api/devices",
            json={
                "tag": "PT-1",
                "project_standard_id": standard.id,
                "ip_rating_id": "1",
            },
        )
        assert response.status_code == 400


class TestUnique:
    def test_duplicate_tag(self, client, standard):
        _create(client, standard.id, tag="PT-1")
        response = client.post(
            "/api/devices",
            json={"tag": "PT-1", "project_standard_id": standard.id},
        )
        assert response.status_code == 409
        body = response.get_json()
        assert body["details"]["unique"] == ["tag"]
        assert body["details"]["values"] == {"tag": "PT-1"}

    def test_duplicate_tag_on_update(self, client, standard):
        d1 = _create(client, standard.id, tag="PT-1")
        _create(client, standard.id, tag="PT-2")
        response = client.put(
            f"/api/devices/{d1['id']}", json={"tag": "PT-2"}
        )
        assert response.status_code == 409

    def test_update_same_tag_allowed(self, client, standard):
        device = _create(client, standard.id, tag="PT-1")
        response = client.put(
            f"/api/devices/{device['id']}", json={"tag": "PT-1"}
        )
        assert response.status_code == 200


class TestCheck:
    def test_range_max_less_than_min(self, client, standard):
        response = client.post(
            "/api/devices",
            json={
                "tag": "PT-1",
                "project_standard_id": standard.id,
                "range_min": 100,
                "range_max": 0,
            },
        )
        assert response.status_code == 400
        body = response.get_json()
        assert body["details"]["code"] == "range_error"
        assert "message" in body["details"]

    def test_range_only_max(self, client, standard):
        """Только range_max, range_min NULL — CHECK пропускает."""
        device = _create(client, standard.id, range_max=100)
        assert device["range_max"] == 100
        assert device["range_min"] is None

    def test_range_equal(self, client, standard):
        device = _create(client, standard.id, range_min=50, range_max=50)
        assert device["range_min"] == 50
        assert device["range_max"] == 50

    def test_put_range_min_conflicts_with_existing_max(self, client, standard):
        """PUT range_min=5 при существующем range_max=4 → 400 range_error.

        CHECK применяется к итоговой строке БД (REG-REPORT-003, Q5):
        после UPDATE строка противоречива → range_error.
        """
        device = _create(client, standard.id, range_min=0, range_max=4)
        response = client.put(
            f"/api/devices/{device['id']}", json={"range_min": 5}
        )
        assert response.status_code == 400
        body = response.get_json()
        assert body["details"]["code"] == "range_error"

    def test_put_range_max_conflicts_with_existing_min(self, client, standard):
        """PUT range_max=3 при существующем range_min=5 → 400 range_error."""
        device = _create(client, standard.id, range_min=5, range_max=10)
        response = client.put(
            f"/api/devices/{device['id']}", json={"range_max": 3}
        )
        assert response.status_code == 400
        body = response.get_json()
        assert body["details"]["code"] == "range_error"

    def test_post_range_min_only_passes(self, client, standard):
        """POST только range_min, range_max NULL → 201 (CHECK проходит на NULL)."""
        device = _create(client, standard.id, range_min=5)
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
    def test_noop_put_updates_updated_at(self, client, standard):
        """PUT с тем же значением меняет updated_at (контракт 2.5)."""
        device = _create(client, standard.id, process_medium="вода")
        response = client.put(
            f"/api/devices/{device['id']}", json={"process_medium": "вода"}
        )
        assert response.status_code == 200
        updated = response.get_json()
        # Строки ISO 8601 с микросекундами — различаются
        assert updated["updated_at"] != device["updated_at"]