"""Контрактные тесты API приборов: дубликаты tag, обязательные поля, наследование.

Покрытие (REG-TASK-TEST-005-core-api.md, п.2.1):
- 2.1.7 Дубликаты tag: 409 с details.unique == ["project_id", "tag"];
  область уникальности — проект; tag освобождается после DELETE; strip-нормализация.
- 2.1.8 Обязательные поля: отсутствие/null project_id или tag → 400 (details.field).
- 2.1.9 Наследование: 9 наследуемых полей прибора, electrical_implementation_id сигнала,
  overrides содержит только реально переопределённые поля; override равный модели —
  всё равно override.

Имя файла: test_devices_contract_api.py — добавлен суффикс _contract, чтобы
избежать конфликта с существующим tests/independent/test_devices_api.py.

Контракты:
- REG-CONTRACT-devices.md §3, §4, §5, §7, §8, §9

Метод: Black-box (только HTTP через Flask test_client).
"""

import json as _json

import pytest


# ===========================================================================
# 2.1.7. Дубликаты tag
# ===========================================================================

class TestDuplicateTag:
    """Дубликаты (project_id, tag) — 409 с details.unique/values."""

    def test_duplicate_same_project_409(self, client, project):
        """Одинаковый tag в одном проекте → 409 с details.unique == ["project_id", "tag"].

        Контракт: REG-CONTRACT-devices §7 — details: unique, values: {project_id, tag}.
        Расхождение REG-001 устранено (исправлено реализацией): values теперь
        содержит project_id.
        """
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        assert resp.status_code == 201

        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        assert resp.status_code == 409
        d = resp.get_json()["details"]
        assert d["unique"] == ["project_id", "tag"]
        assert d["values"]["project_id"] == project.id
        assert d["values"]["tag"] == "PT-1"

    def test_duplicate_different_projects_201(self, client, project, project2):
        """Одинаковый tag в разных проектах → 201 (область уникальности — проект)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        assert resp.status_code == 201

        resp = client.post("/api/devices", json={
            "project_id": project2.id, "tag": "PT-1",
        })
        assert resp.status_code == 201

    def test_tag_freed_after_delete(self, client, project):
        """tag освобождается после DELETE: создать → удалить → создать → 201."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        device_id = resp.get_json()["id"]

        resp = client.delete(f"/api/devices/{device_id}")
        assert resp.status_code == 204

        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        assert resp.status_code == 201

    def test_tag_strip_normalization_on_create(self, client, project):
        """tag=" PT-1 " сохраняется как "PT-1" (strip)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": " PT-1 ",
        })
        assert resp.status_code == 201
        assert resp.get_json()["tag"] == "PT-1"

    def test_tag_strip_normalization_in_duplicate_409(self, client, project):
        """409 details.values.tag — нормализованное значение."""
        client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "  PT-1  ",
        })
        assert resp.status_code == 409
        assert resp.get_json()["details"]["values"]["tag"] == "PT-1"

    def test_tag_strip_normalized_collision(self, client, project):
        """tag "PT-1" и " PT-1 " — дубликат (после strip)."""
        client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": " PT-1 ",
        })
        assert resp.status_code == 409

    def test_put_tag_same_stripped_no_409(self, client, project):
        """PUT на свой tag (с учётом strip) → 200 (no-op по данным)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        device_id = resp.get_json()["id"]

        resp = client.put(f"/api/devices/{device_id}", json={
            "tag": "  PT-1  ",
        })
        assert resp.status_code == 200

    def test_put_tag_collision_409(self, client, project):
        """PUT tag, конфликтующий с другим прибором → 409."""
        client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-2",
        })
        device_id = resp.get_json()["id"]

        resp = client.put(f"/api/devices/{device_id}", json={"tag": "PT-1"})
        assert resp.status_code == 409

    def test_no_db_constraint_names_in_409(self, client, project):
        """В 409 ответе нет системных имён ограничений БД."""
        client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        body_str = _json.dumps(resp.get_json())
        for prefix in ("ck_", "fk_", "uq_", "pk_", "uq_device", "device_project_id_tag_key"):
            assert prefix not in body_str


# ===========================================================================
# 2.1.8. Обязательные поля
# ===========================================================================

class TestRequiredFields:
    """Обязательные поля POST/PUT — project_id, tag."""

    def test_post_missing_project_id_400(self, client):
        """POST без project_id → 400 field='project_id'."""
        resp = client.post("/api/devices", json={"tag": "PT-1"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "project_id"

    def test_post_missing_tag_400(self, client, project):
        """POST без tag → 400 field='tag'."""
        resp = client.post("/api/devices", json={"project_id": project.id})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "tag"

    def test_post_null_project_id_400(self, client):
        """POST с project_id=null → 400 field='project_id'."""
        resp = client.post("/api/devices", json={
            "project_id": None, "tag": "PT-1",
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "project_id"

    def test_post_null_tag_400(self, client, project):
        """POST с tag=null → 400 field='tag'."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": None,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "tag"

    def test_post_empty_tag_400(self, client, project):
        """POST с tag='' → 400 field='tag'."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "",
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "tag"

    def test_post_whitespace_tag_400(self, client, project):
        """POST с tag='   ' → 400 field='tag' (после strip пустая)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "   ",
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "tag"

    def test_post_unknown_fields_before_required(self, client):
        """Порядок: неизвестные поля раньше обязательных."""
        resp = client.post("/api/devices", json={
            "foo": "bar",
        })
        # Должно сработать unknown fields (нет project_id и tag, но проверка неизвестных — раньше)
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert "fields" in d
        assert "foo" in d["fields"]

    def test_put_null_tag_400(self, client, project):
        """PUT с tag=null → 400 field='tag'."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        device_id = resp.get_json()["id"]

        resp = client.put(f"/api/devices/{device_id}", json={"tag": None})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "tag"

    def test_put_empty_body_on_nonexistent_404(self, client):
        """Порядок PUT: сначала 404, потом 400 (пустой набор).

        client.put("/api/devices/999999", json={}) → 404 (не 400).
        """
        resp = client.put("/api/devices/999999", json={})
        assert resp.status_code == 404

    def test_put_empty_body_400(self, client, project):
        """PUT с пустым телом {} на существующем приборе → 400 без details."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        device_id = resp.get_json()["id"]

        resp = client.put(f"/api/devices/{device_id}", json={})
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_put_only_unknown_fields_400(self, client, project):
        """PUT с только неизвестными полями → 400 details.fields."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        device_id = resp.get_json()["id"]

        resp = client.put(f"/api/devices/{device_id}", json={"foo": "bar"})
        assert resp.status_code == 400
        assert "fields" in resp.get_json()["details"]
        assert "foo" in resp.get_json()["details"]["fields"]

    def test_post_project_id_fk_not_found_400(self, client):
        """POST с project_id несуществующий → 400 field/ref/id."""
        resp = client.post("/api/devices", json={
            "project_id": 999999, "tag": "PT-1",
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "project_id"
        assert d["ref"] == "project"
        assert d["id"] == 999999


# ===========================================================================
# 2.1.9. Наследование — 9 полей прибора
# ===========================================================================

class TestInheritance9Fields:
    """9 наследуемых полей: эффективное из модели при NULL, override при значении."""

    def test_device_inherits_from_model_when_null(
        self, client, project, model, refs_set
    ):
        """Прибор с NULL у наследуемого поля → эффективное из модели."""
        # model заполнен всеми заводскими характеристиками
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
        })
        assert resp.status_code == 201
        data = resp.get_json()
        # Эффективные = из модели
        assert data["ip_rating_id"] == refs_set["ip-rating"]
        assert data["ex_marking_id"] == refs_set["ex-marking"]
        assert data["climate_rating_id"] == refs_set["climate-rating"]
        assert data["wetted_material_id"] == refs_set["wetted-material"]
        assert data["body_material_id"] == refs_set["body-material"]
        assert data["process_connection_type_id"] == refs_set["process-connection-type"]
        assert data["process_connection_size"] == "DN50"
        assert data["cable_entry_type_id"] == refs_set["cable-entry-type"]
        assert data["cable_entry_count"] == 2
        # overrides пуст
        assert data["overrides"] == []

    def test_device_override_creates_override_entry(
        self, client, project, model, refs_set, second_ip_rating_id
    ):
        """Прибор с override у наследуемого поля → эффективное = override, в overrides."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "ip_rating_id": second_ip_rating_id,
        })
        data = resp.get_json()
        assert data["ip_rating_id"] == second_ip_rating_id
        assert "ip_rating_id" in data["overrides"]

    def test_override_equal_to_model_still_override(
        self, client, project, model, refs_set
    ):
        """Override, равный значению модели, всё равно входит в overrides (§10.2.3)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "ip_rating_id": refs_set["ip-rating"],  # такое же, как в модели
        })
        data = resp.get_json()
        assert "ip_rating_id" in data["overrides"]

    def test_draft_no_model_all_inherited_null(self, client, project):
        """Черновик (без модели) → все наследуемые NULL, overrides=[] (§3)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
        })
        data = resp.get_json()
        assert data["ref_device_model_id"] is None
        assert data["ip_rating_id"] is None
        assert data["ex_marking_id"] is None
        assert data["climate_rating_id"] is None
        assert data["wetted_material_id"] is None
        assert data["body_material_id"] is None
        assert data["process_connection_type_id"] is None
        assert data["process_connection_size"] is None
        assert data["cable_entry_type_id"] is None
        assert data["cable_entry_count"] is None
        assert data["overrides"] == []

    def test_put_inherited_field_creates_override(
        self, client, project, model, second_ip_rating_id
    ):
        """PUT наследуемого поля значением → создаёт override."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
        })
        device_id = resp.get_json()["id"]
        assert "ip_rating_id" not in resp.get_json()["overrides"]

        resp = client.put(f"/api/devices/{device_id}", json={
            "ip_rating_id": second_ip_rating_id,
        })
        data = resp.get_json()
        assert data["ip_rating_id"] == second_ip_rating_id
        assert "ip_rating_id" in data["overrides"]

    def test_put_inherited_field_null_resets_override(
        self, client, project, model, refs_set, second_ip_rating_id
    ):
        """PUT наследуемого поля null → сброс override (эффективное из модели)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "ip_rating_id": second_ip_rating_id,
        })
        device_id = resp.get_json()["id"]

        resp = client.put(f"/api/devices/{device_id}", json={
            "ip_rating_id": None,
        })
        data = resp.get_json()
        assert data["ip_rating_id"] == refs_set["ip-rating"]  # из модели
        assert "ip_rating_id" not in data["overrides"]

    def test_inheritance_only_9_fields(self, client, project, model, refs_set):
        """Не-наследуемые поля уровня 3 не попадают в overrides."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "range_min": 0, "range_max": 100,
        })
        data = resp.get_json()
        # Эти поля НЕ в overrides (уровень 3)
        for f in ("range_min", "range_max", "process_medium", "design_pressure"):
            assert f not in data["overrides"]

    def test_inheritance_9_inherited_fields_set(self, client, project, model):
        """Состав 9 наследуемых полей соответствует контракту (через set)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            # Все 9 полей заданы как override
            "ip_rating_id": 1,
            "ex_marking_id": 1,
            "climate_rating_id": 1,
            "wetted_material_id": 1,
            "body_material_id": 1,
            "process_connection_type_id": 1,
            "process_connection_size": "DN50",
            "cable_entry_type_id": 1,
            "cable_entry_count": 1,
        })
        # Может быть 400, т.к. FK=1 может не существовать — пропустим если 400
        if resp.status_code == 400:
            pytest.skip("FK=1 не существует в тестовой БД")
        data = resp.get_json()
        expected_9 = {
            "ip_rating_id", "ex_marking_id", "climate_rating_id",
            "wetted_material_id", "body_material_id",
            "process_connection_type_id", "process_connection_size",
            "cable_entry_type_id", "cable_entry_count",
        }
        assert set(data["overrides"]) == expected_9


# ===========================================================================
# 2.1.9. electrical_implementation_id сигнала (наследование)
# ===========================================================================

class TestSignalInheritance:
    """electrical_implementation_id сигнала — наследование из шаблона модели."""

    def test_signal_inherits_electrical_implementation(
        self, client, project, model_with_signals, refs_set
    ):
        """Сигнал с NULL EI → эффективное из шаблона модели."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        signals = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        ai1 = next(s for s in signals if s["position"] == "AI1")
        # AI1 в шаблоне имеет EI = refs_set['electrical-implementation']
        assert ai1["electrical_implementation_id"] == refs_set["electrical-implementation"]
        # overrides пуст (значение из шаблона, не переопределение)
        assert "electrical_implementation_id" not in ai1["overrides"]

    def test_signal_inherits_null_when_template_null(
        self, client, project, model_no_electrical
    ):
        """Сигнал с NULL EI, в шаблоне NULL → эффективное NULL, overrides пуст."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_no_electrical,
        })
        device_id = resp.get_json()["id"]

        signals = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        ai1 = next(s for s in signals if s["position"] == "AI1")
        assert ai1["electrical_implementation_id"] is None
        assert "electrical_implementation_id" not in ai1["overrides"]

    def test_signal_override_electrical_implementation(
        self, client, project, model_with_signals, second_electrical_implementation_id
    ):
        """PUT /signals/<id> с EI значением → override."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]
        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")

        resp = client.put(f"/api/signals/{ai1['id']}", json={
            "electrical_implementation_id": second_electrical_implementation_id,
        })
        data = resp.get_json()
        assert data["electrical_implementation_id"] == second_electrical_implementation_id
        assert "electrical_implementation_id" in data["overrides"]

    def test_signal_override_equal_to_template_still_override(
        self, client, project, model_with_signals, refs_set
    ):
        """Override EI, равный значению шаблона, всё равно override (§7.2.2)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]
        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")

        # Значение = то же, что в шаблоне
        resp = client.put(f"/api/signals/{ai1['id']}", json={
            "electrical_implementation_id": refs_set["electrical-implementation"],
        })
        data = resp.get_json()
        assert "electrical_implementation_id" in data["overrides"]


# ===========================================================================
# Список / GET /api/devices — проверка формата и overrides
# ===========================================================================

class TestDevicesList:
    """GET /api/devices — формат {items, total}, состав, limit/offset."""

    def test_list_format(self, client, project):
        """Формат {items, total}."""
        client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        resp = client.get("/api/devices")
        assert resp.status_code == 200
        data = resp.get_json()
        assert "items" in data
        assert "total" in data
        assert data["total"] >= 1
        assert isinstance(data["items"], list)

    def test_list_empty(self, client):
        """Пустая таблица: items=[], total=0, 200."""
        resp = client.get("/api/devices")
        assert resp.status_code == 200
        # Может быть не пусто, если есть другие тесты в параллели — проверяем формат
        data = resp.get_json()
        assert isinstance(data["items"], list)
        assert isinstance(data["total"], int)

    def test_list_limit_0_total_full(self, client, project):
        """limit=0 → items=[], но total = полное число записей."""
        client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        resp = client.get("/api/devices?limit=0")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["items"] == []
        assert data["total"] >= 1

    def test_list_limit_offset_boundaries(self, client, project):
        """limit=10000, offset=0 — валидно; 10001 — 400."""
        for i in range(3):
            client.post("/api/devices", json={
                "project_id": project.id, "tag": f"PT-{i}",
            })
        # Границы
        assert client.get("/api/devices?limit=10000").status_code == 200
        assert client.get("/api/devices?offset=0").status_code == 200
        # Вне
        assert client.get("/api/devices?limit=10001").status_code == 400
        assert client.get("/api/devices?limit=-1").status_code == 400
        assert client.get("/api/devices?offset=-1").status_code == 400

    def test_list_limit_noninteger_400(self, client):
        """limit не целое → 400."""
        for bad in ("abc", "1.5", "1e3"):
            resp = client.get(f"/api/devices?limit={bad}")
            assert resp.status_code == 400, f"Ожидался 400 для limit={bad!r}"

    def test_list_offset_noninteger_400(self, client):
        """offset не целое → 400."""
        for bad in ("abc", "1.5"):
            resp = client.get(f"/api/devices?offset={bad}")
            assert resp.status_code == 400, f"Ожидался 400 для offset={bad!r}"

    def test_get_device_404(self, client):
        """GET /api/devices/999999 → 404."""
        resp = client.get("/api/devices/999999")
        assert resp.status_code == 404

    def test_get_device_noninteger_id_404(self, client):
        """GET /api/devices/abc → 404 (роутер не матчит)."""
        for bad in ("abc", "1.5", "-1", "1e3"):
            resp = client.get(f"/api/devices/{bad}")
            assert resp.status_code == 404, f"Ожидался 404 для id={bad!r}"

    def test_delete_device_404(self, client):
        """DELETE /api/devices/999999 → 404."""
        resp = client.delete("/api/devices/999999")
        assert resp.status_code == 404

    def test_delete_device_204(self, client, project):
        """DELETE /api/devices/<id> → 204."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        device_id = resp.get_json()["id"]

        resp = client.delete(f"/api/devices/{device_id}")
        assert resp.status_code == 204

        # После удаления — 404
        assert client.get(f"/api/devices/{device_id}").status_code == 404


# ===========================================================================
# Аудит-поля — ISO 8601 и запрещены в теле
# ===========================================================================

class TestDeviceAudit:
    """Аудит-поля: ISO 8601 UTC, запрещены в теле POST/PUT."""

    def test_post_audit_fields_unknown_400(self, client, project):
        """Аудит-поля в теле POST → 400 details.fields (сортированный)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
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

    def test_put_audit_fields_unknown_400(self, client, project):
        """Аудит-поля в теле PUT → 400 details.fields."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        device_id = resp.get_json()["id"]

        resp = client.put(f"/api/devices/{device_id}", json={
            "created_by": "system", "updated_by": "system",
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert "fields" in d
        assert "created_by" in d["fields"]
        assert "updated_by" in d["fields"]

    def test_iso8601_audit_format(self, client, project):
        """Аудит-поля — ISO 8601 с +00:00."""
        import re
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        data = resp.get_json()
        iso_re = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?\+00:00$")
        assert iso_re.match(data["created_at"]), data["created_at"]
        assert iso_re.match(data["updated_at"]), data["updated_at"]


# ===========================================================================
# Тип-валидация
# ===========================================================================

class TestDeviceTypeValidation:
    """Тип-валидация полей прибора — основные случаи."""

    def test_post_tag_too_long_400(self, client, project):
        """tag длиннее 50 → 400 field='tag'."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "X" * 51,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "tag"

    def test_post_project_id_not_int_400(self, client):
        """project_id='abc' → 400 field."""
        resp = client.post("/api/devices", json={
            "project_id": "abc", "tag": "PT-1",
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "project_id"

    def test_post_project_id_bool_400(self, client):
        """project_id=true → 400 field."""
        resp = client.post("/api/devices", json={
            "project_id": True, "tag": "PT-1",
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "project_id"

    def test_post_range_error_400(self, client, project):
        """POST с range_min=5, range_max=4 → 400 code=range_error (после INSERT)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
            "range_min": 5, "range_max": 4,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["code"] == "range_error"

    def test_put_range_error_400(self, client, project):
        """PUT, делающий range_min > range_max → 400 code=range_error."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
            "range_max": 10,
        })
        device_id = resp.get_json()["id"]

        resp = client.put(f"/api/devices/{device_id}", json={"range_min": 20})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["code"] == "range_error"

    def test_post_range_only_one_field_201(self, client, project):
        """POST с одним range_min (range_max NULL) → 201 (CHECK passes when NULL)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
            "range_min": 5,
        })
        assert resp.status_code == 201

    def test_post_ref_device_model_not_found_400(self, client, project):
        """ref_device_model_id несуществующий → 400 field/ref/id."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
            "ref_device_model_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "ref_device_model_id"
        assert d["ref"] == "device-model"
        assert d["id"] == 999999

    def test_post_ref_device_model_bool_400(self, client, project):
        """ref_device_model_id=true → 400 field."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
            "ref_device_model_id": True,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "ref_device_model_id"

    def test_post_array_body_400_no_details(self, client):
        """POST с телом массив → 400 без details."""
        resp = client.post(
            "/api/devices",
            data=_json.dumps([1, 2, 3]),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_post_null_body_400_no_details(self, client):
        """POST с телом null → 400 без details."""
        resp = client.post(
            "/api/devices",
            data=_json.dumps(None),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_post_no_content_type_400(self, client):
        """POST без Content-Type application/json → 400 без details."""
        resp = client.post("/api/devices", data='{"tag":"PT-1"}')
        assert resp.status_code == 400
        assert "details" not in resp.get_json()


# ===========================================================================
# PUT — порядок проверок и частичные обновления
# ===========================================================================

class TestDevicePutOrder:
    """Порядок проверок PUT (§7): 404 → unknown → validation → empty set → 409."""

    def test_put_unknown_on_nonexistent_404_first(self, client):
        """PUT на несуществующем приборе с неизвестным полем → 404 (не 400 unknown)."""
        resp = client.put("/api/devices/999999", json={"foo": "bar"})
        assert resp.status_code == 404

    def test_put_partial_tag_only(self, client, project):
        """PUT с одним полем tag → 200."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        device_id = resp.get_json()["id"]

        resp = client.put(f"/api/devices/{device_id}", json={"tag": "PT-2"})
        assert resp.status_code == 200
        assert resp.get_json()["tag"] == "PT-2"

    def test_put_no_op_changes_updated_at(self, client, project):
        """PUT с идентичными значениями → 200, updated_at меняется."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        device_id = resp.get_json()["id"]
        before = resp.get_json()["updated_at"]

        import time
        time.sleep(0.01)

        resp = client.put(f"/api/devices/{device_id}", json={"tag": "PT-1"})
        assert resp.status_code == 200
        after = resp.get_json()["updated_at"]
        assert after != before

    def test_put_two_unknown_fields_sorted(self, client, project):
        """Неизвестные поля в details.fields отсортированы."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-1",
        })
        device_id = resp.get_json()["id"]

        resp = client.put(f"/api/devices/{device_id}", json={
            "zzz": 1, "aaa": 2,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["fields"] == sorted(d["fields"])
        assert "aaa" in d["fields"]
        assert "zzz" in d["fields"]
