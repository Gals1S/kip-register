"""Контрактные тесты новых справочников (CORE-TASK-009).

Покрытие (REG-TASK-TEST-005-core-api.md, п.2.1.10, часть про новые справочники):
- document-type
- cable-mark (CHECK core_count > 0, core_section > 0; bool shield/armor)
- cabinet-type (FK defaults)
- junction-box-type (FK defaults)

Контракты:
- REG-CONTRACT-refs.md §5 (таблица 20 справочников)
- REG-ARCH-db.md §4 (CHECK и FK)

Метод: Black-box (только HTTP через Flask test_client).
"""

import json as _json

import pytest


# ===========================================================================
# document-type
# ===========================================================================

class TestDocumentType:
    """document-type: name (str, 100), UNIQUE name."""

    def test_create_happy_path(self, client):
        """Создание записи document-type."""
        resp = client.post("/api/refs/document-type", json={"name": "Схема соединений"})
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["name"] == "Схема соединений"
        assert "id" in data
        assert "created_by" in data
        assert "created_at" in data
        assert "updated_by" in data
        assert "updated_at" in data

    def test_create_duplicate_409(self, client):
        """Дубликат name → 409 с unique/values."""
        client.post("/api/refs/document-type", json={"name": "Опросный лист"})
        resp = client.post("/api/refs/document-type", json={"name": "Опросный лист"})
        assert resp.status_code == 409
        d = resp.get_json()["details"]
        assert d["unique"] == ["name"]
        assert d["values"]["name"] == "Опросный лист"

    def test_create_empty_name_400(self, client):
        """Пустое name → 400 field='name'."""
        resp = client.post("/api/refs/document-type", json={"name": ""})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "name"

    def test_create_whitespace_name_400(self, client):
        """name='   ' → 400 field='name'."""
        resp = client.post("/api/refs/document-type", json={"name": "   "})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "name"

    def test_create_strip_name(self, client):
        """name='  X  ' сохраняется как 'X'."""
        resp = client.post("/api/refs/document-type", json={"name": "  X  "})
        assert resp.status_code == 201
        assert resp.get_json()["name"] == "X"

    def test_create_too_long_name_400(self, client):
        """name длиннее 100 → 400 field='name'."""
        resp = client.post("/api/refs/document-type", json={"name": "X" * 101})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "name"

    def test_create_name_not_string_400(self, client):
        """name=123 → 400 field='name'."""
        resp = client.post("/api/refs/document-type", json={"name": 123})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "name"

    def test_create_missing_name_400(self, client):
        """name отсутствует → 400 field='name'."""
        resp = client.post("/api/refs/document-type", json={})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "name"


# ===========================================================================
# cable-mark — CHECK core_count > 0, core_section > 0; bool shield/armor
# ===========================================================================

class TestCableMark:
    """cable-mark: name (str, 200), core_count int>0, core_section float>0,
    shield bool (обяз.), armor bool (обяз.), UNIQUE name."""

    def test_create_happy_path(self, client):
        """Создание записи cable-mark."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "КВВГ", "core_count": 4, "core_section": 1.5,
            "shield": True, "armor": False,
        })
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["name"] == "КВВГ"
        assert data["core_count"] == 4
        assert data["core_section"] == 1.5
        assert data["shield"] is True
        assert data["armor"] is False

    def test_create_duplicate_409(self, client):
        """Дубликат name → 409."""
        client.post("/api/refs/cable-mark", json={
            "name": "КВВГ", "core_count": 4, "core_section": 1.5,
            "shield": True, "armor": False,
        })
        resp = client.post("/api/refs/cable-mark", json={
            "name": "КВВГ", "core_count": 5, "core_section": 2.5,
            "shield": False, "armor": True,
        })
        assert resp.status_code == 409
        d = resp.get_json()["details"]
        assert d["unique"] == ["name"]

    def test_create_core_count_zero_400_check(self, client):
        """core_count=0 → 400 code=value_error (CHECK > 0)."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X", "core_count": 0, "core_section": 1.5,
            "shield": True, "armor": False,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["code"] == "value_error"

    def test_create_core_count_negative_400(self, client):
        """core_count=-1 → 400 code=value_error."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X", "core_count": -1, "core_section": 1.5,
            "shield": True, "armor": False,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["code"] == "value_error"

    def test_create_core_section_zero_400_check(self, client):
        """core_section=0 → 400 code=value_error (CHECK > 0)."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X", "core_count": 4, "core_section": 0,
            "shield": True, "armor": False,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["code"] == "value_error"

    def test_create_core_section_negative_400(self, client):
        """core_section=-1.5 → 400."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X", "core_count": 4, "core_section": -1.5,
            "shield": True, "armor": False,
        })
        assert resp.status_code == 400

    def test_create_shield_null_400(self, client):
        """shield=null → 400 field='shield' (обязательное bool)."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X", "core_count": 4, "core_section": 1.5,
            "shield": None, "armor": False,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "shield"

    def test_create_armor_null_400(self, client):
        """armor=null → 400 field='armor'."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X", "core_count": 4, "core_section": 1.5,
            "shield": True, "armor": None,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "armor"

    def test_create_shield_not_bool_400(self, client):
        """shield='yes' (строка) → 400 field='shield'."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X", "core_count": 4, "core_section": 1.5,
            "shield": "yes", "armor": False,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "shield"

    def test_create_shield_int_400(self, client):
        """shield=1 (int вместо bool) → 400 field='shield'."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X", "core_count": 4, "core_section": 1.5,
            "shield": 1, "armor": False,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "shield"

    def test_create_core_count_not_int_400(self, client):
        """core_count='abc' → 400 field='core_count'."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X", "core_count": "abc", "core_section": 1.5,
            "shield": True, "armor": False,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "core_count"

    def test_create_core_count_bool_400(self, client):
        """core_count=true (bool) → 400 field='core_count'."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X", "core_count": True, "core_section": 1.5,
            "shield": True, "armor": False,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "core_count"

    def test_create_core_section_int_ok(self, client):
        """core_section=int (1) → 201 (numeric принимает int)."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X", "core_count": 4, "core_section": 1,
            "shield": True, "armor": False,
        })
        assert resp.status_code == 201

    def test_create_missing_required_400(self, client):
        """Отсутствие обязательного поля → 400 field."""
        # name отсутствует
        resp = client.post("/api/refs/cable-mark", json={
            "core_count": 4, "core_section": 1.5, "shield": True, "armor": False,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "name"

    def test_create_too_long_name_400(self, client):
        """name длиннее 200 → 400."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "X" * 201, "core_count": 4, "core_section": 1.5,
            "shield": True, "armor": False,
        })
        assert resp.status_code == 400

    def test_put_partial_update(self, client):
        """PUT cable-mark с одним полем → 200."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "КВВГ", "core_count": 4, "core_section": 1.5,
            "shield": True, "armor": False,
        })
        cable_id = resp.get_json()["id"]

        resp = client.put(f"/api/refs/cable-mark/{cable_id}", json={"core_count": 5})
        assert resp.status_code == 200
        assert resp.get_json()["core_count"] == 5

    def test_put_check_violation_400(self, client):
        """PUT, нарушающий CHECK core_count > 0 → 400 code=value_error."""
        resp = client.post("/api/refs/cable-mark", json={
            "name": "КВВГ", "core_count": 4, "core_section": 1.5,
            "shield": True, "armor": False,
        })
        cable_id = resp.get_json()["id"]

        resp = client.put(f"/api/refs/cable-mark/{cable_id}", json={"core_count": 0})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["code"] == "value_error"

    def test_no_db_constraint_names_in_errors(self, client):
        """В ошибках нет системных имён ограничений БД."""
        client.post("/api/refs/cable-mark", json={
            "name": "КВВГ", "core_count": 4, "core_section": 1.5,
            "shield": True, "armor": False,
        })
        resp = client.post("/api/refs/cable-mark", json={
            "name": "КВВГ", "core_count": 4, "core_section": 1.5,
            "shield": True, "armor": False,
        })
        body_str = _json.dumps(resp.get_json())
        for prefix in ("ck_", "fk_", "uq_", "pk_"):
            assert prefix not in body_str


# ===========================================================================
# cabinet-type — FK defaults
# ===========================================================================

class TestCabinetType:
    """cabinet-type: name (str, 200),
    default_control_system_id (FK, null), default_ip_rating_id (FK, null),
    default_ex_marking_id (FK, null), UNIQUE name."""

    def test_create_with_defaults(self, client, refs_set):
        """Создание cabinet-type со всеми FK."""
        resp = client.post("/api/refs/cabinet-type", json={
            "name": "Шкаф-Т1",
            "default_control_system_id": refs_set["control-system"],
            "default_ip_rating_id": refs_set["ip-rating"],
            "default_ex_marking_id": refs_set["ex-marking"],
        })
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["name"] == "Шкаф-Т1"
        assert data["default_control_system_id"] == refs_set["control-system"]
        assert data["default_ip_rating_id"] == refs_set["ip-rating"]
        assert data["default_ex_marking_id"] == refs_set["ex-marking"]

    def test_create_defaults_null_ok(self, client):
        """Все defaults nullable → 201."""
        resp = client.post("/api/refs/cabinet-type", json={
            "name": "Шкаф-Пустой",
            "default_control_system_id": None,
            "default_ip_rating_id": None,
            "default_ex_marking_id": None,
        })
        assert resp.status_code == 201

    def test_create_minimal_just_name(self, client):
        """Минимальное тело — только name → 201."""
        resp = client.post("/api/refs/cabinet-type", json={"name": "Минимал"})
        assert resp.status_code == 201

    def test_create_default_control_system_fk_not_found_400(self, client):
        """default_control_system_id несуществующий → 400 field/ref/id."""
        resp = client.post("/api/refs/cabinet-type", json={
            "name": "Шкаф",
            "default_control_system_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "default_control_system_id"
        assert d["ref"] == "control-system"
        assert d["id"] == 999999

    def test_create_default_ip_rating_fk_not_found_400(self, client):
        """default_ip_rating_id несуществующий → 400 field/ref/id."""
        resp = client.post("/api/refs/cabinet-type", json={
            "name": "Шкаф",
            "default_ip_rating_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "default_ip_rating_id"
        assert d["ref"] == "ip-rating"
        assert d["id"] == 999999

    def test_create_default_ex_marking_fk_not_found_400(self, client):
        """default_ex_marking_id несуществующий → 400 field/ref/id."""
        resp = client.post("/api/refs/cabinet-type", json={
            "name": "Шкаф",
            "default_ex_marking_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "default_ex_marking_id"
        assert d["ref"] == "ex-marking"
        assert d["id"] == 999999

    def test_create_fk_bool_400(self, client):
        """default_control_system_id=true (bool) → 400 field."""
        resp = client.post("/api/refs/cabinet-type", json={
            "name": "Шкаф",
            "default_control_system_id": True,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "default_control_system_id"

    def test_create_duplicate_name_409(self, client):
        """Дубликат name → 409."""
        client.post("/api/refs/cabinet-type", json={"name": "Шкаф-X"})
        resp = client.post("/api/refs/cabinet-type", json={"name": "Шкаф-X"})
        assert resp.status_code == 409
        d = resp.get_json()["details"]
        assert d["unique"] == ["name"]
        assert d["values"]["name"] == "Шкаф-X"

    def test_put_partial_update(self, client, refs_set):
        """PUT cabinet-type с одним полем → 200."""
        resp = client.post("/api/refs/cabinet-type", json={
            "name": "Шкаф-Т1",
            "default_control_system_id": refs_set["control-system"],
        })
        cab_id = resp.get_json()["id"]

        resp = client.put(f"/api/refs/cabinet-type/{cab_id}", json={
            "default_ip_rating_id": refs_set["ip-rating"],
        })
        assert resp.status_code == 200
        assert resp.get_json()["default_ip_rating_id"] == refs_set["ip-rating"]

    def test_put_check_no_db_constraint_names(self, client):
        """В ошибках PUT нет системных имён ограничений БД."""
        resp = client.post("/api/refs/cabinet-type", json={"name": "Шкаф-X"})
        cab_id = resp.get_json()["id"]

        client.post("/api/refs/cabinet-type", json={"name": "Шкаф-Y"})
        # Дубликат name
        resp = client.put(f"/api/refs/cabinet-type/{cab_id}", json={"name": "Шкаф-Y"})
        body_str = _json.dumps(resp.get_json())
        for prefix in ("ck_", "fk_", "uq_", "pk_"):
            assert prefix not in body_str


# ===========================================================================
# junction-box-type — FK defaults
# ===========================================================================

class TestJunctionBoxType:
    """junction-box-type: name (str, 200),
    default_ip_rating_id (FK, null), default_ex_marking_id (FK, null), UNIQUE name."""

    def test_create_with_defaults(self, client, refs_set):
        """Создание junction-box-type со всеми FK."""
        resp = client.post("/api/refs/junction-box-type", json={
            "name": "Коробка-Т1",
            "default_ip_rating_id": refs_set["ip-rating"],
            "default_ex_marking_id": refs_set["ex-marking"],
        })
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["name"] == "Коробка-Т1"
        assert data["default_ip_rating_id"] == refs_set["ip-rating"]
        assert data["default_ex_marking_id"] == refs_set["ex-marking"]

    def test_create_defaults_null_ok(self, client):
        """Все defaults nullable → 201."""
        resp = client.post("/api/refs/junction-box-type", json={
            "name": "Коробка-Пустая",
            "default_ip_rating_id": None,
            "default_ex_marking_id": None,
        })
        assert resp.status_code == 201

    def test_create_minimal_just_name(self, client):
        """Минимальное тело — только name → 201."""
        resp = client.post("/api/refs/junction-box-type", json={"name": "Коробка-М"})
        assert resp.status_code == 201

    def test_create_default_ip_rating_fk_not_found_400(self, client):
        """default_ip_rating_id несуществующий → 400 field/ref/id."""
        resp = client.post("/api/refs/junction-box-type", json={
            "name": "Коробка",
            "default_ip_rating_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "default_ip_rating_id"
        assert d["ref"] == "ip-rating"
        assert d["id"] == 999999

    def test_create_default_ex_marking_fk_not_found_400(self, client):
        """default_ex_marking_id несуществующий → 400 field/ref/id."""
        resp = client.post("/api/refs/junction-box-type", json={
            "name": "Коробка",
            "default_ex_marking_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "default_ex_marking_id"
        assert d["ref"] == "ex-marking"
        assert d["id"] == 999999

    def test_create_duplicate_name_409(self, client):
        """Дубликат name → 409."""
        client.post("/api/refs/junction-box-type", json={"name": "Коробка-X"})
        resp = client.post("/api/refs/junction-box-type", json={"name": "Коробка-X"})
        assert resp.status_code == 409
        d = resp.get_json()["details"]
        assert d["unique"] == ["name"]
        assert d["values"]["name"] == "Коробка-X"


# ===========================================================================
# device-model — CHECK cable_entry_count > 0
# ===========================================================================

class TestDeviceModelCheck:
    """device-model: CHECK cable_entry_count > 0 (только при непустом)."""

    def test_create_with_cable_entry_count(self, client, refs_set):
        """cable_entry_count=4 → 201."""
        resp = client.post("/api/refs/device-model", json={
            "name": "Модель-А",
            "device_type_id": refs_set["device-type"],
            "manufacturer_id": refs_set["manufacturer"],
            "cable_entry_count": 4,
        })
        assert resp.status_code == 201

    def test_create_cable_entry_count_null_ok(self, client, refs_set):
        """cable_entry_count=null → 201 (NULL проходит CHECK)."""
        resp = client.post("/api/refs/device-model", json={
            "name": "Модель-Б",
            "device_type_id": refs_set["device-type"],
            "manufacturer_id": refs_set["manufacturer"],
            "cable_entry_count": None,
        })
        assert resp.status_code == 201

    def test_create_cable_entry_count_zero_400(self, client, refs_set):
        """cable_entry_count=0 → 400 code=value_error."""
        resp = client.post("/api/refs/device-model", json={
            "name": "Модель-В",
            "device_type_id": refs_set["device-type"],
            "manufacturer_id": refs_set["manufacturer"],
            "cable_entry_count": 0,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["code"] == "value_error"

    def test_create_cable_entry_count_negative_400(self, client, refs_set):
        """cable_entry_count=-1 → 400."""
        resp = client.post("/api/refs/device-model", json={
            "name": "Модель-Г",
            "device_type_id": refs_set["device-type"],
            "manufacturer_id": refs_set["manufacturer"],
            "cable_entry_count": -1,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["code"] == "value_error"


# ===========================================================================
# electrical-implementation — CHECK core_count > 0
# ===========================================================================

class TestElectricalImplementationCheck:
    """electrical-implementation: CHECK core_count > 0."""

    def test_create_core_count_zero_400(self, client):
        """core_count=0 → 400 code=value_error."""
        resp = client.post("/api/refs/electrical-implementation", json={
            "name": "X", "core_count": 0,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["code"] == "value_error"

    def test_create_core_count_negative_400(self, client):
        """core_count=-1 → 400."""
        resp = client.post("/api/refs/electrical-implementation", json={
            "name": "X", "core_count": -1,
        })
        assert resp.status_code == 400

    def test_create_core_count_positive_201(self, client):
        """core_count=2 → 201."""
        resp = client.post("/api/refs/electrical-implementation", json={
            "name": "X", "core_count": 2,
        })
        assert resp.status_code == 201
