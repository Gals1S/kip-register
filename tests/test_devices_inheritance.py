"""Тесты наследования значений прибора от библиотечной модели.

Проверяют логику devices.service.device_to_dict:
NULL в device → значение из модели; значение → override.
overrides — список переопределённых наследуемых полей.
"""

import pytest

INHERITED_FIELDS = (
    "ip_rating_id",
    "ex_marking_id",
    "climate_rating_id",
    "wetted_material_id",
    "body_material_id",
    "process_connection_type_id",
    "process_connection_size",
    "cable_entry_type_id",
    "cable_entry_count",
)

def _create_device(client, project_id: int, model_id: int | None, tag: str = "PT-101", **extra) -> dict:
    payload = {"project_id": project_id, "tag": tag, **extra}
    if model_id is not None:
        payload["ref_device_model_id"] = model_id
    response = client.post("/api/devices", json=payload)
    assert response.status_code == 201, response.get_json()
    return response.get_json()

class TestInheritance:
    def test_all_from_model(self, client, project, model, refs_set):
        """Все наследуемые NULL в приборе → все из модели."""
        device = _create_device(client, project.id, model)

        assert device["ip_rating_id"] == refs_set["ip-rating"]
        assert device["ex_marking_id"] == refs_set["ex-marking"]
        assert device["climate_rating_id"] == refs_set["climate-rating"]
        assert device["wetted_material_id"] == refs_set["wetted-material"]
        assert device["body_material_id"] == refs_set["body-material"]
        assert device["process_connection_type_id"] == refs_set["process-connection-type"]
        assert device["process_connection_size"] == "DN50"
        assert device["cable_entry_type_id"] == refs_set["cable-entry-type"]
        assert device["cable_entry_count"] == 2
        assert device["overrides"] == []

    def test_empty_model_gives_nulls(self, client, project, empty_model):
        """Пустая модель (все NULL) + нет переопределений → все NULL."""
        device = _create_device(client, project.id, empty_model)

        for name in INHERITED_FIELDS:
            assert device[name] is None, name
        assert device["overrides"] == []

    def test_override_one_field(self, client, project, model, refs_set):
        """Одно переопределение: эффективное = override, остальные из модели."""
        response = client.post("/api/refs/ip-rating", json={"code": "IP68"})
        assert response.status_code == 201
        override_ip = response.get_json()["id"]

        device = _create_device(client, project.id, model, ip_rating_id=override_ip)

        assert device["ip_rating_id"] == override_ip
        assert device["overrides"] == ["ip_rating_id"]
        # Остальные — из модели
        assert device["ex_marking_id"] == refs_set["ex-marking"]

    def test_override_all_inherited(self, client, project, model, refs_set):
        """Переопределены все 9 наследуемых полей."""
        ip2 = client.post("/api/refs/ip-rating", json={"code": "IP68"}).get_json()["id"]
        ex2 = client.post("/api/refs/ex-marking", json={"code": "Ex d"}).get_json()["id"]
        cl2 = client.post("/api/refs/climate-rating", json={"code": "У3"}).get_json()["id"]
        wm2 = client.post("/api/refs/wetted-material", json={"name": "Титан"}).get_json()["id"]
        bm2 = client.post("/api/refs/body-material", json={"name": "Сталь"}).get_json()["id"]
        pc2 = client.post("/api/refs/process-connection-type", json={"name": "Резьба"}).get_json()["id"]
        ce2 = client.post("/api/refs/cable-entry-type", json={"name": "M25"}).get_json()["id"]

        device = _create_device(
            client,
            project.id,
            model,
            ip_rating_id=ip2,
            ex_marking_id=ex2,
            climate_rating_id=cl2,
            wetted_material_id=wm2,
            body_material_id=bm2,
            process_connection_type_id=pc2,
            process_connection_size="DN80",
            cable_entry_type_id=ce2,
            cable_entry_count=3,
        )

        assert device["ip_rating_id"] == ip2
        assert device["process_connection_size"] == "DN80"
        assert device["cable_entry_count"] == 3
        assert set(device["overrides"]) == set(INHERITED_FIELDS)

    def test_reset_override_to_null(self, client, project, model, refs_set):
        """PUT null на наследуемое поле → сброс override, значение из модели."""
        device = _create_device(client, project.id, model, ip_rating_id=refs_set["ip-rating"])
        assert "ip_rating_id" in device["overrides"]

        response = client.put(
            f"/api/devices/{device['id']}", json={"ip_rating_id": None}
        )
        assert response.status_code == 200
        updated = response.get_json()

        assert "ip_rating_id" not in updated["overrides"]
        assert updated["ip_rating_id"] == refs_set["ip-rating"]

    def test_put_absent_field_keeps_override(self, client, project, model, refs_set):
        """PUT без наследуемого поля → override сохраняется."""
        device = _create_device(client, project.id, model, ip_rating_id=refs_set["ip-rating"])
        response = client.put(
            f"/api/devices/{device['id']}", json={"purchase_basis": "основание"}
        )
        assert response.status_code == 200
        updated = response.get_json()
        assert updated["ip_rating_id"] == refs_set["ip-rating"]
        assert "ip_rating_id" in updated["overrides"]

    def test_change_model_recalculates(self, client, project, model, empty_model, refs_set):
        """Смена ref_device_model_id → эффективные пересчитываются от новой модели."""
        device = _create_device(client, project.id, model)
        assert device["ip_rating_id"] == refs_set["ip-rating"]

        response = client.put(
            f"/api/devices/{device['id']}",
            json={"ref_device_model_id": empty_model},
        )
        assert response.status_code == 200
        updated = response.get_json()
        # Новая модель пустая, override нет → NULL
        assert updated["ip_rating_id"] is None
        assert updated["overrides"] == []

    def test_change_model_keeps_overrides(self, client, project, model, empty_model):
        """Смена модели: переопределения сохраняются."""
        device = _create_device(client, project.id, model, process_connection_size="DN100")
        assert "process_connection_size" in device["overrides"]

        response = client.put(
            f"/api/devices/{device['id']}",
            json={"ref_device_model_id": empty_model},
        )
        updated = response.get_json()
        # Override сохранился
        assert updated["process_connection_size"] == "DN100"
        assert "process_connection_size" in updated["overrides"]
        # Наследуемое без override — из новой модели (NULL)
        assert updated["ip_rating_id"] is None

    def test_non_inherited_null_is_empty(self, client, project, model):
        """Поле уровня 3: null = пусто, не наследуется."""
        device = _create_device(client, project.id, model, process_medium="вода", range_min=0, range_max=100)
        assert device["process_medium"] == "вода"

        response = client.put(
            f"/api/devices/{device['id']}", json={"process_medium": None}
        )
        updated = response.get_json()
        assert updated["process_medium"] is None
        # Не появилось в overrides (не наследуемое)
        assert "process_medium" not in updated["overrides"]

class TestReadInheritance:
    def test_get_returns_effective(self, client, project, model, refs_set):
        """GET по id возвращает эффективные значения."""
        device = _create_device(client, project.id, model)
        response = client.get(f"/api/devices/{device['id']}")
        assert response.status_code == 200
        body = response.get_json()
        assert body["ip_rating_id"] == refs_set["ip-rating"]
        assert body["overrides"] == []

    def test_list_returns_effective(self, client, project, model, refs_set):
        """Список возвращает эффективные значения."""
        _create_device(client, project.id, model, tag="PT-1")
        _create_device(client, project.id, model, tag="PT-2")
        response = client.get("/api/devices")
        assert response.status_code == 200
        body = response.get_json()
        assert body["total"] == 2
        for item in body["items"]:
            assert item["ip_rating_id"] == refs_set["ip-rating"]
            assert item["overrides"] == []