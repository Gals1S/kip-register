"""Контрактные тесты общих правил справочников (CORE-TASK-009).

Покрытие (REG-TASK-TEST-005-core-api.md, п.2.1.10, часть про общее поведение):
- Валидация типов str/int/float/bool/FK
- 409 UNIQUE: details.unique, details.values (при частичном PUT — текущие значения)
- 409 in_use при DELETE используемой записи
- Поля аудита в теле → 400 (для refs, devices, signals)
- strip-нормализация строк
- limit/offset граничные случаи
- id вне диапазона INTEGER → 404
- ISO 8601 UTC в аудит-полях
- Отсутствие системных имён ограничений БД
- Список справочников GET /api/refs — 20 штук

Контракты:
- REG-CONTRACT-refs.md (полностью)
- REG-CONTRACT-devices.md §7, §9
- REG-CONTRACT-signals.md §6

Метод: Black-box (только HTTP через Flask test_client).
"""

import json as _json

import pytest


# ===========================================================================
# GET /api/refs — список всех 20 справочников
# ===========================================================================

class TestRefsList:
    """GET /api/refs — метаданные всех 20 справочников."""

    def test_get_refs_returns_all_20(self, client):
        """GET /api/refs возвращает 20 справочников."""
        resp = client.get("/api/refs")
        assert resp.status_code == 200
        data = resp.get_json()
        assert "refs" in data
        urls = {r["url"] for r in data["refs"]}
        expected_20 = {
            "device-type", "manufacturer", "device-model",
            "electrical-implementation", "setpoint-level", "ip-rating",
            "ex-marking", "climate-rating", "wetted-material", "body-material",
            "process-connection-type", "cable-entry-type", "unit",
            "purchase-status", "control-system", "mounting-type",
            "document-type", "cable-mark", "cabinet-type", "junction-box-type",
        }
        assert urls == expected_20, f"Ожидались {expected_20}, получено {urls}"

    def test_get_refs_metadata_format(self, client):
        """Метаданные содержат url/table/fields/unique."""
        resp = client.get("/api/refs")
        for ref in resp.get_json()["refs"]:
            assert "url" in ref
            assert "table" in ref
            assert "fields" in ref
            assert "unique" in ref


# ===========================================================================
# limit / offset — граничные случаи
# ===========================================================================

class TestLimitOffset:
    """limit/offset граничные случаи для всех справочников."""

    def test_limit_zero_returns_empty_items(self, client, refs_set):
        """limit=0 → items=[], но total = полное число."""
        resp = client.get("/api/refs/device-type?limit=0")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["items"] == []
        assert data["total"] >= 1  # refs_set создал запись

    def test_limit_max_10000(self, client, refs_set):
        """limit=10000 → 200."""
        resp = client.get("/api/refs/device-type?limit=10000")
        assert resp.status_code == 200

    def test_limit_above_max_400(self, client):
        """limit=10001 → 400."""
        resp = client.get("/api/refs/device-type?limit=10001")
        assert resp.status_code == 400

    def test_limit_negative_400(self, client):
        """limit=-1 → 400."""
        resp = client.get("/api/refs/device-type?limit=-1")
        assert resp.status_code == 400

    def test_limit_noninteger_400(self, client):
        """limit не целое → 400."""
        for bad in ("abc", "1.5", "1e3"):
            resp = client.get(f"/api/refs/device-type?limit={bad}")
            assert resp.status_code == 400, f"Ожидался 400 для limit={bad!r}"

    def test_offset_zero(self, client, refs_set):
        """offset=0 → 200."""
        resp = client.get("/api/refs/device-type?offset=0")
        assert resp.status_code == 200

    def test_offset_negative_400(self, client):
        """offset=-1 → 400."""
        resp = client.get("/api/refs/device-type?offset=-1")
        assert resp.status_code == 400

    def test_offset_noninteger_400(self, client):
        """offset не целое → 400."""
        for bad in ("abc", "1.5"):
            resp = client.get(f"/api/refs/device-type?offset={bad}")
            assert resp.status_code == 400, f"Ожидался 400 для offset={bad!r}"

    def test_offset_skips_records(self, client, refs_set):
        """offset=N пропускает первые N записей."""
        # refs_set создаёт одну запись device-type
        resp = client.get("/api/refs/device-type?offset=1")
        assert resp.status_code == 200
        # После offset=1 — пусто (всего 1 запись)
        data = resp.get_json()
        assert len(data["items"]) == 0
        # total остался
        assert data["total"] >= 1


# ===========================================================================
# strip-нормализация
# ===========================================================================

class TestStripNormalization:
    """Strip-нормализация строк до валидации и записи."""

    def test_strip_on_create(self, client):
        """name с пробелами сохраняется после strip."""
        resp = client.post("/api/refs/device-type", json={"name": "  Датчик  "})
        assert resp.get_json()["name"] == "Датчик"

    def test_whitespace_only_400(self, client):
        """name='   ' → 400."""
        resp = client.post("/api/refs/device-type", json={"name": "   "})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "name"

    def test_strip_before_unique_check(self, client):
        """strip до проверки уникальности."""
        client.post("/api/refs/device-type", json={"name": "Датчик"})
        resp = client.post("/api/refs/device-type", json={"name": "  Датчик  "})
        assert resp.status_code == 409
        assert resp.get_json()["details"]["values"]["name"] == "Датчик"


# ===========================================================================
# Аудит-поля в теле POST/PUT → 400 (для refs, devices, signals)
# ===========================================================================

class TestAuditFieldsRejected:
    """Аудит-поля в теле POST/PUT → 400 details.fields (сортированный список)."""

    def test_refs_audit_in_post_400(self, client):
        """Аудит-поля в POST /api/refs/<ref> → 400."""
        resp = client.post("/api/refs/device-type", json={
            "name": "X",
            "created_by": "system",
            "created_at": "2026-01-01T00:00:00+00:00",
            "updated_by": "system",
            "updated_at": "2026-01-01T00:00:00+00:00",
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert "fields" in d
        assert d["fields"] == sorted(d["fields"])
        for f in ("created_by", "created_at", "updated_by", "updated_at"):
            assert f in d["fields"]

    def test_refs_audit_in_put_400(self, client):
        """Аудит-поля в PUT /api/refs/<ref>/<id> → 400."""
        resp = client.post("/api/refs/device-type", json={"name": "X"})
        ref_id = resp.get_json()["id"]

        resp = client.put(f"/api/refs/device-type/{ref_id}", json={
            "created_by": "system",
            "updated_by": "system",
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert "fields" in d
        assert "created_by" in d["fields"]
        assert "updated_by" in d["fields"]

    def test_refs_id_in_body_unknown_400(self, client):
        """Поле id в теле POST → 400 unknown."""
        resp = client.post("/api/refs/device-type", json={
            "id": 1, "name": "X",
        })
        assert resp.status_code == 400
        assert "id" in resp.get_json()["details"]["fields"]


# ===========================================================================
# 404 — id вне диапазона INTEGER
# ===========================================================================

class TestIdOutOfRange:
    """id вне диапазона INTEGER → 404."""

    def test_get_id_zero_404(self, client):
        """id=0 → 404 (id < 1)."""
        resp = client.get("/api/refs/device-type/0")
        assert resp.status_code == 404

    def test_get_id_negative_404(self, client):
        """id=-1 → 404 (роутер не матчит)."""
        resp = client.get("/api/refs/device-type/-1")
        assert resp.status_code == 404

    def test_get_id_too_big_404(self, client):
        """id=2147483648 → 404 (вне INTEGER)."""
        resp = client.get("/api/refs/device-type/2147483648")
        assert resp.status_code == 404

    def test_put_id_noninteger_404(self, client):
        """PUT id=abc → 404."""
        resp = client.put("/api/refs/device-type/abc", json={"name": "X"})
        assert resp.status_code == 404

    def test_delete_id_noninteger_404(self, client):
        """DELETE id=abc → 404."""
        resp = client.delete("/api/refs/device-type/abc")
        assert resp.status_code == 404


# ===========================================================================
# 404 — неизвестный справочник
# ===========================================================================

class TestUnknownRef:
    """Неизвестный <ref> → 400."""

    def test_get_unknown_ref_400(self, client):
        """GET /api/refs/unknown → 400."""
        resp = client.get("/api/refs/unknown-ref")
        assert resp.status_code == 400

    def test_post_unknown_ref_400(self, client):
        """POST /api/refs/unknown → 400."""
        resp = client.post("/api/refs/unknown-ref", json={"name": "X"})
        assert resp.status_code == 400


# ===========================================================================
# 409 UNIQUE — формат и значения
# ===========================================================================

class TestUnique409:
    """409 UNIQUE — формат details.unique/values."""

    def test_unique_single_field(self, client):
        """UNIQUE по одному полю (name) → 409."""
        client.post("/api/refs/device-type", json={"name": "A"})
        resp = client.post("/api/refs/device-type", json={"name": "A"})
        assert resp.status_code == 409
        d = resp.get_json()["details"]
        assert d["unique"] == ["name"]
        assert d["values"]["name"] == "A"

    def test_unique_compound_device_model(self, client, refs_set):
        """UNIQUE (name, manufacturer_id) для device-model."""
        # Создаём вторую запись manufacturer
        from kip_register.refs.registry import REFS_BY_URL
        # Используем сессию для прямого создания
        # — нет, POST /api/refs/manufacturer
        resp = client.post("/api/refs/manufacturer", json={"name": "Завод2"})
        m2_id = resp.get_json()["id"]

        # Теперь создаём device-model с тем же name, но другим manufacturer_id → 201
        resp = client.post("/api/refs/device-model", json={
            "name": "Модель",
            "device_type_id": refs_set["device-type"],
            "manufacturer_id": m2_id,
        })
        assert resp.status_code == 201

        # Та же пара (name, manufacturer_id=refs_set['manufacturer']) — дубликат
        # refs_set уже создал device-model с name="Модель" и manufacturer=refs_set['manufacturer']
        resp = client.post("/api/refs/device-model", json={
            "name": "Модель",
            "device_type_id": refs_set["device-type"],
            "manufacturer_id": refs_set["manufacturer"],
        })
        assert resp.status_code == 409
        d = resp.get_json()["details"]
        assert set(d["unique"]) == {"name", "manufacturer_id"}
        assert d["values"]["name"] == "Модель"
        assert d["values"]["manufacturer_id"] == refs_set["manufacturer"]

    def test_unique_partial_put_keeps_unset_values(self, client, refs_set):
        """При частичном PUT values содержит все поля группы (включая непереданные)."""
        # Создаём device-model
        resp = client.post("/api/refs/device-model", json={
            "name": "Model-X",
            "device_type_id": refs_set["device-type"],
            "manufacturer_id": refs_set["manufacturer"],
        })
        model_id = resp.get_json()["id"]

        # Создаём вторую модель с тем же manufacturer, но другим name
        resp = client.post("/api/refs/device-model", json={
            "name": "Model-Y",
            "device_type_id": refs_set["device-type"],
            "manufacturer_id": refs_set["manufacturer"],
        })
        second_id = resp.get_json()["id"]

        # PUT второй модели — меняем только name на "Model-X" → дубликат по (name, manufacturer_id)
        resp = client.put(f"/api/refs/device-model/{second_id}", json={
            "name": "Model-X",
        })
        assert resp.status_code == 409
        d = resp.get_json()["details"]
        assert set(d["unique"]) == {"name", "manufacturer_id"}
        # values.manufacturer_id = текущий (refs_set['manufacturer']), не передан в PUT
        assert d["values"]["manufacturer_id"] == refs_set["manufacturer"]
        assert d["values"]["name"] == "Model-X"

    def test_unique_no_db_constraint_names(self, client):
        """В 409 нет системных имён ограничений БД."""
        client.post("/api/refs/device-type", json={"name": "A"})
        resp = client.post("/api/refs/device-type", json={"name": "A"})
        body_str = _json.dumps(resp.get_json())
        for prefix in ("ck_", "fk_", "uq_", "pk_"):
            assert prefix not in body_str


# ===========================================================================
# 409 in_use — DELETE используемой записи
# ===========================================================================

class TestInUse409:
    """409 in_use при DELETE записи, на которую ссылаются."""

    def test_delete_device_model_in_use_by_device(self, client, project, refs_set):
        """DELETE device-model, на который ссылается прибор → 409 in_use."""
        # refs_set['device-model'] — это ID модели. Создаём прибор, ссылающийся на неё.
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": refs_set["device-model"],
        })
        assert resp.status_code == 201

        # Пытаемся удалить модель
        resp = client.delete(f"/api/refs/device-model/{refs_set['device-model']}")
        assert resp.status_code == 409
        d = resp.get_json()["details"]
        assert d["code"] == "in_use"

    def test_delete_electrical_implementation_in_use_by_signal(
        self, client, project, model_with_signals, refs_set
    ):
        """DELETE electrical-implementation, на который ссылается сигнал → 409."""
        # Создаём прибор с моделью, у которой AI1.EI = refs_set['electrical-implementation']
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        # Сигнал AI1 ссылается на refs_set['electrical-implementation']
        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")

        resp = client.delete(f"/api/refs/electrical-implementation/{refs_set['electrical-implementation']}")
        assert resp.status_code == 409
        assert resp.get_json()["details"]["code"] == "in_use"

    def test_delete_device_type_in_use(self, client, refs_set):
        """DELETE device-type, на который ссылается device-model → 409."""
        resp = client.delete(f"/api/refs/device-type/{refs_set['device-type']}")
        assert resp.status_code == 409
        assert resp.get_json()["details"]["code"] == "in_use"

    def test_delete_manufacturer_in_use(self, client, refs_set):
        """DELETE manufacturer, на который ссылается device-model → 409."""
        resp = client.delete(f"/api/refs/manufacturer/{refs_set['manufacturer']}")
        assert resp.status_code == 409
        assert resp.get_json()["details"]["code"] == "in_use"

    def test_delete_control_system_in_use_by_cabinet_type(self, client, refs_set):
        """DELETE control-system, на который ссылается cabinet-type → 409."""
        # Создаём cabinet-type со ссылкой на control-system
        client.post("/api/refs/cabinet-type", json={
            "name": "Шкаф-X",
            "default_control_system_id": refs_set["control-system"],
        })

        resp = client.delete(f"/api/refs/control-system/{refs_set['control-system']}")
        assert resp.status_code == 409
        assert resp.get_json()["details"]["code"] == "in_use"

    def test_delete_ip_rating_in_use_by_cabinet_type(self, client, refs_set):
        """DELETE ip-rating, на который ссылается cabinet-type → 409."""
        client.post("/api/refs/cabinet-type", json={
            "name": "Шкаф-Y",
            "default_ip_rating_id": refs_set["ip-rating"],
        })

        resp = client.delete(f"/api/refs/ip-rating/{refs_set['ip-rating']}")
        assert resp.status_code == 409
        assert resp.get_json()["details"]["code"] == "in_use"

    def test_delete_ex_marking_in_use_by_junction_box_type(self, client, refs_set):
        """DELETE ex-marking, на который ссылается junction-box-type → 409."""
        client.post("/api/refs/junction-box-type", json={
            "name": "Коробка-X",
            "default_ex_marking_id": refs_set["ex-marking"],
        })

        resp = client.delete(f"/api/refs/ex-marking/{refs_set['ex-marking']}")
        assert resp.status_code == 409
        assert resp.get_json()["details"]["code"] == "in_use"


# ===========================================================================
# ISO 8601 UTC в аудит-полях
# ===========================================================================

class TestAuditISO8601:
    """Аудит-поля — ISO 8601 UTC."""

    def test_create_returns_iso8601_audit(self, client):
        """POST возвращает created_at/updated_at в ISO 8601 UTC."""
        import re
        resp = client.post("/api/refs/device-type", json={"name": "X"})
        data = resp.get_json()
        iso_re = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?\+00:00$")
        assert iso_re.match(data["created_at"]), data["created_at"]
        assert iso_re.match(data["updated_at"]), data["updated_at"]

    def test_created_at_equals_updated_at_on_create(self, client):
        """created_at == updated_at при POST (характеризационный)."""
        resp = client.post("/api/refs/device-type", json={"name": "X"})
        data = resp.get_json()
        assert data["created_at"] == data["updated_at"]

    def test_updated_at_changes_on_no_op_put(self, client):
        """PUT no-op меняет updated_at (но не created_at)."""
        resp = client.post("/api/refs/device-type", json={"name": "X"})
        ref_id = resp.get_json()["id"]
        before_created = resp.get_json()["created_at"]
        before_updated = resp.get_json()["updated_at"]

        import time
        time.sleep(0.01)

        resp = client.put(f"/api/refs/device-type/{ref_id}", json={"name": "X"})
        data = resp.get_json()
        assert data["created_at"] == before_created  # не меняется
        assert data["updated_at"] != before_updated  # меняется

    def test_audit_by_string(self, client):
        """created_by/updated_by — строка 'system' (характеризационно)."""
        resp = client.post("/api/refs/device-type", json={"name": "X"})
        data = resp.get_json()
        assert isinstance(data["created_by"], str)
        assert isinstance(data["updated_by"], str)
        # 'system' — характеризационно, не строго
        assert data["created_by"]  # не пустая
        assert data["updated_by"]


# ===========================================================================
# Тип-валидация
# ===========================================================================

class TestTypeValidation:
    """Валидация типов в справочниках."""

    def test_string_type_validation(self, client):
        """name=123 (int) → 400 field='name'."""
        resp = client.post("/api/refs/device-type", json={"name": 123})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "name"

    def test_string_too_long_400(self, client):
        """name длиннее max_length → 400."""
        resp = client.post("/api/refs/device-type", json={"name": "X" * 201})
        assert resp.status_code == 400

    def test_int_type_validation(self, client):
        """core_count='abc' → 400 field='core_count'."""
        resp = client.post("/api/refs/electrical-implementation", json={
            "name": "X", "core_count": "abc",
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "core_count"

    def test_int_bool_rejected(self, client):
        """core_count=true → 400 field='core_count'."""
        resp = client.post("/api/refs/electrical-implementation", json={
            "name": "X", "core_count": True,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "core_count"

    def test_fk_type_validation(self, client):
        """FK='abc' → 400 field."""
        resp = client.post("/api/refs/device-model", json={
            "name": "X", "device_type_id": "abc", "manufacturer_id": 1,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "device_type_id"

    def test_fk_bool_rejected(self, client):
        """FK=true → 400 field."""
        resp = client.post("/api/refs/device-model", json={
            "name": "X", "device_type_id": True, "manufacturer_id": 1,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "device_type_id"

    def test_fk_not_found(self, client, refs_set):
        """FK запись не найдена → 400 field/ref/id."""
        resp = client.post("/api/refs/device-model", json={
            "name": "X",
            "device_type_id": 999999,
            "manufacturer_id": refs_set["manufacturer"],
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "device_type_id"
        assert d["ref"] == "device-type"
        assert d["id"] == 999999

    def test_fk_ref_kebab_case(self, client, refs_set):
        """ref в kebab-case (device-type, не device_type)."""
        resp = client.post("/api/refs/device-model", json={
            "name": "X",
            "device_type_id": 999999,
            "manufacturer_id": refs_set["manufacturer"],
        })
        d = resp.get_json()["details"]
        assert d["ref"] == "device-type"  # kebab-case

    def test_array_body_400_no_details(self, client):
        """POST с телом массив → 400 без details."""
        resp = client.post(
            "/api/refs/device-type",
            data=_json.dumps([1, 2, 3]),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_null_body_400_no_details(self, client):
        """POST с телом null → 400 без details."""
        resp = client.post(
            "/api/refs/device-type",
            data=_json.dumps(None),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_scalar_body_400_no_details(self, client):
        """POST со скалярным телом → 400 без details."""
        resp = client.post(
            "/api/refs/device-type",
            data=_json.dumps(42),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_empty_body_400_no_details(self, client):
        """POST с пустым телом → 400 без details."""
        resp = client.post("/api/refs/device-type", data="")
        assert resp.status_code == 400
        assert "details" not in resp.get_json()


# ===========================================================================
# CRUD общее поведение
# ===========================================================================

class TestRefsCRUD:
    """Базовый CRUD для всех справочников (репрезентативная выборка)."""

    @pytest.mark.parametrize("url,payload", [
        ("device-type", {"name": "X1"}),
        ("manufacturer", {"name": "Завод-X"}),
        ("unit", {"name": "м"}),
        ("control-system", {"name": "РСУ-X"}),
        ("mounting-type", {"name": "Тип монтажа"}),
        ("document-type", {"name": "Чертёж"}),
    ])
    def test_crud_simple_ref(self, client, url, payload):
        """POST → GET → PUT → DELETE для простого справочника (UNIQUE name)."""
        # POST
        resp = client.post(f"/api/refs/{url}", json=payload)
        assert resp.status_code == 201
        ref_id = resp.get_json()["id"]
        # GET one
        resp = client.get(f"/api/refs/{url}/{ref_id}")
        assert resp.status_code == 200
        # PUT
        updated = dict(payload)
        for k, v in updated.items():
            updated[k] = v + "-X" if isinstance(v, str) else v + 1
        resp = client.put(f"/api/refs/{url}/{ref_id}", json=updated)
        assert resp.status_code == 200
        # DELETE
        resp = client.delete(f"/api/refs/{url}/{ref_id}")
        assert resp.status_code == 204
        # GET after delete
        resp = client.get(f"/api/refs/{url}/{ref_id}")
        assert resp.status_code == 404

    def test_put_empty_body_400_no_details(self, client):
        """PUT с пустым телом {} → 400 без details."""
        resp = client.post("/api/refs/device-type", json={"name": "X"})
        ref_id = resp.get_json()["id"]

        resp = client.put(f"/api/refs/device-type/{ref_id}", json={})
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_put_unknown_fields_400(self, client):
        """PUT с неизвестными полями → 400 details.fields."""
        resp = client.post("/api/refs/device-type", json={"name": "X"})
        ref_id = resp.get_json()["id"]

        resp = client.put(f"/api/refs/device-type/{ref_id}", json={"foo": "bar"})
        assert resp.status_code == 400
        assert "fields" in resp.get_json()["details"]
        assert "foo" in resp.get_json()["details"]["fields"]

    def test_put_partial_no_required_change_200(self, client):
        """PUT с одним полем (без required) → 200."""
        resp = client.post("/api/refs/electrical-implementation", json={
            "name": "X", "core_count": 2,
        })
        ref_id = resp.get_json()["id"]

        resp = client.put(f"/api/refs/electrical-implementation/{ref_id}", json={
            "core_count": 3,
        })
        assert resp.status_code == 200
        assert resp.get_json()["core_count"] == 3

    def test_get_one_not_found_404(self, client):
        """GET /api/refs/<ref>/999999 → 404."""
        resp = client.get("/api/refs/device-type/999999")
        assert resp.status_code == 404

    def test_put_not_found_404(self, client):
        """PUT /api/refs/<ref>/999999 → 404."""
        resp = client.put("/api/refs/device-type/999999", json={"name": "X"})
        assert resp.status_code == 404

    def test_delete_not_found_404(self, client):
        """DELETE /api/refs/<ref>/999999 → 404."""
        resp = client.delete("/api/refs/device-type/999999")
        assert resp.status_code == 404


# ===========================================================================
# Валидация FK на разных уровнях
# ===========================================================================

class TestFkValidationMultiple:
    """FK валидация для разных ссылок."""

    def test_device_model_two_fks_first_violated(self, client, refs_set):
        """При нескольких FK сообщается первый нарушенный (по порядку полей)."""
        resp = client.post("/api/refs/device-model", json={
            "name": "X",
            "device_type_id": 999999,
            "manufacturer_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        # device_type_id идёт раньше manufacturer_id в контракте
        assert d["field"] == "device_type_id"

    def test_device_model_second_fk_when_first_ok(self, client, refs_set):
        """Если первый FK валиден, второй нарушен → второй в ответе."""
        resp = client.post("/api/refs/device-model", json={
            "name": "X",
            "device_type_id": refs_set["device-type"],
            "manufacturer_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "manufacturer_id"
        assert d["ref"] == "manufacturer"
        assert d["id"] == 999999
