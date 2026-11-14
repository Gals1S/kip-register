"""Тесты наследования значений прибора от проектного стандарта.

Проверяют логику devices.service.device_to_dict:
NULL в device → значение из стандарта; значение → override.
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


def _create_device(client, standard_id: int, tag: str = "PT-101", **extra) -> dict:
    payload = {"tag": tag, "project_standard_id": standard_id, **extra}
    response = client.post("/api/devices", json=payload)
    assert response.status_code == 201, response.get_json()
    return response.get_json()


class TestInheritance:
    def test_all_from_standard(self, client, standard):
        """Все наследуемые NULL в приборе → все из стандарта."""
        device = _create_device(client, standard.id)

        assert device["ip_rating_id"] == standard.ip_rating_id
        assert device["ex_marking_id"] == standard.ex_marking_id
        assert device["climate_rating_id"] == standard.climate_rating_id
        assert device["wetted_material_id"] == standard.wetted_material_id
        assert device["body_material_id"] == standard.body_material_id
        assert (
            device["process_connection_type_id"]
            == standard.process_connection_type_id
        )
        assert device["process_connection_size"] == standard.process_connection_size
        assert device["cable_entry_type_id"] == standard.cable_entry_type_id
        assert device["cable_entry_count"] == standard.cable_entry_count
        assert device["overrides"] == []

    def test_empty_standard_gives_nulls(self, client, empty_standard):
        """Пустой стандарт (все NULL) + нет переопределений → все NULL."""
        device = _create_device(client, empty_standard.id)

        for name in INHERITED_FIELDS:
            assert device[name] is None, name
        assert device["overrides"] == []

    def test_override_one_field(self, client, standard, refs_set):
        """Одно переопределение: эффективное = override, остальные из стандарта."""
        new_ip = refs_set["ip-rating"]
        # Создаём второй IP-рейтинг, чтобы override отличался от стандарта.
        response = client.post("/api/refs/ip-rating", json={"code": "IP68"})
        assert response.status_code == 201
        override_ip = response.get_json()["id"]

        device = _create_device(client, standard.id, ip_rating_id=override_ip)

        assert device["ip_rating_id"] == override_ip
        assert device["ip_rating_id"] != standard.ip_rating_id
        assert device["overrides"] == ["ip_rating_id"]
        # Остальные — из стандарта
        assert device["ex_marking_id"] == standard.ex_marking_id

    def test_override_all_inherited(self, client, standard, refs_set):
        """Переопределены все 9 наследуемых полей."""
        # Вторые записи справочников для override
        ip2 = client.post("/api/refs/ip-rating", json={"code": "IP68"}).get_json()["id"]
        ex2 = client.post("/api/refs/ex-marking", json={"code": "Ex d"}).get_json()["id"]
        cl2 = client.post("/api/refs/climate-rating", json={"code": "У3"}).get_json()["id"]
        wm2 = client.post("/api/refs/wetted-material", json={"name": "Титан"}).get_json()["id"]
        bm2 = client.post("/api/refs/body-material", json={"name": "Сталь"}).get_json()["id"]
        pc2 = client.post(
            "/api/refs/process-connection-type", json={"name": "Резьба"}
        ).get_json()["id"]
        ce2 = client.post(
            "/api/refs/cable-entry-type", json={"name": "M25"}
        ).get_json()["id"]

        device = _create_device(
            client,
            standard.id,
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

    def test_reset_override_to_null(self, client, standard, refs_set):
        """PUT null на наследуемое поле → сброс override, значение из стандарта."""
        device = _create_device(
            client, standard.id, ip_rating_id=refs_set["ip-rating"]
        )
        # override стоит, хотя совпадает со стандартом — проверим сброс
        assert "ip_rating_id" in device["overrides"]

        response = client.put(
            f"/api/devices/{device['id']}", json={"ip_rating_id": None}
        )
        assert response.status_code == 200
        updated = response.get_json()

        assert "ip_rating_id" not in updated["overrides"]
        assert updated["ip_rating_id"] == standard.ip_rating_id

    def test_put_absent_field_keeps_override(
        self, client, standard, refs_set
    ):
        """PUT без наследуемого поля → override сохраняется."""
        device = _create_device(
            client, standard.id, ip_rating_id=refs_set["ip-rating"]
        )
        response = client.put(
            f"/api/devices/{device['id']}", json={"purchase_basis": "основание"}
        )
        assert response.status_code == 200
        updated = response.get_json()
        assert updated["ip_rating_id"] == refs_set["ip-rating"]
        assert "ip_rating_id" in updated["overrides"]

    def test_change_standard_recalculates(self, client, standard, empty_standard):
        """Смена project_standard_id → эффективные пересчитываются от нового."""
        device = _create_device(client, standard.id)
        assert device["ip_rating_id"] == standard.ip_rating_id

        response = client.put(
            f"/api/devices/{device['id']}",
            json={"project_standard_id": empty_standard.id},
        )
        assert response.status_code == 200
        updated = response.get_json()
        # Новый стандарт пустой, override нет → NULL
        assert updated["ip_rating_id"] is None
        assert updated["overrides"] == []

    def test_change_standard_keeps_overrides(self, client, standard, empty_standard):
        """Смена стандарта: переопределения сохраняются."""
        device = _create_device(
            client, standard.id, process_connection_size="DN100"
        )
        assert "process_connection_size" in device["overrides"]

        response = client.put(
            f"/api/devices/{device['id']}",
            json={"project_standard_id": empty_standard.id},
        )
        updated = response.get_json()
        # Override сохранился
        assert updated["process_connection_size"] == "DN100"
        assert "process_connection_size" in updated["overrides"]
        # Наследуемое без override — из нового стандарта (NULL)
        assert updated["ip_rating_id"] is None

    def test_non_inherited_null_is_empty(self, client, standard):
        """Поле уровня 3: null = пусто, не наследуется."""
        device = _create_device(
            client, standard.id, process_medium="вода", range_min=0, range_max=100
        )
        assert device["process_medium"] == "вода"

        response = client.put(
            f"/api/devices/{device['id']}", json={"process_medium": None}
        )
        updated = response.get_json()
        assert updated["process_medium"] is None
        # Не появилось в overrides (не наследуемое)
        assert "process_medium" not in updated["overrides"]


class TestReadInheritance:
    def test_get_returns_effective(self, client, standard):
        """GET по id возвращает эффективные значения."""
        device = _create_device(client, standard.id)
        response = client.get(f"/api/devices/{device['id']}")
        assert response.status_code == 200
        body = response.get_json()
        assert body["ip_rating_id"] == standard.ip_rating_id
        assert body["overrides"] == []

    def test_list_returns_effective(self, client, standard):
        """Список возвращает эффективные значения."""
        _create_device(client, standard.id, tag="PT-1")
        _create_device(client, standard.id, tag="PT-2")
        response = client.get("/api/devices")
        assert response.status_code == 200
        body = response.get_json()
        assert body["total"] == 2
        for item in body["items"]:
            assert item["ip_rating_id"] == standard.ip_rating_id
            assert item["overrides"] == []