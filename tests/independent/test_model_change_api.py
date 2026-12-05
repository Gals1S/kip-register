"""Контрактные тесты API смены модели прибора (CORE-TASK-009).

Покрытие (REG-TASK-TEST-005-core-api.md, п.2.1):
- 2.1.1 Смена модели по позиции (change-model): сохранение id, удаление, создание
- 2.1.2 reset_fields: допустимые/недопустимые значения, сброс
- 2.1.3 Сброс модели в NULL (через change-model и PUT) — два случая различаем явно
- 2.1.4 model-preview: to_delete/to_create/to_keep, ошибки

Контракты:
- REG-CONTRACT-devices.md §6
- REG-ARCH-db.md §7.3
- REG-SPEC.md §4

Метод: Black-box (только HTTP через Flask test_client).
"""

import json as _json

import pytest


# ===========================================================================
# 2.1.4. model-preview — GET /api/devices/<id>/model-preview
# ===========================================================================

class TestModelPreview:
    """§6.1 GET /api/devices/<id>/model-preview — превью смены модели."""

    def test_preview_basic_change(self, client, project, model_with_signals, model_v2):
        """Превью смены модели: to_delete/to_create/to_keep по позиции."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/model-preview?new_model_id={model_v2}")
        assert resp.status_code == 200
        data = resp.get_json()
        assert set(data["to_delete"]) == {"DI1"}
        assert set(data["to_create"]) == {"AO1"}
        assert set(data["to_keep"]) == {"AI1"}

    def test_preview_to_same_model(self, client, project, model_with_signals):
        """new_model_id равен текущей → все в to_keep."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(
            f"/api/devices/{device_id}/model-preview?new_model_id={model_with_signals}"
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert set(data["to_delete"]) == set()
        assert set(data["to_create"]) == set()
        assert set(data["to_keep"]) == {"AI1", "DI1"}

    def test_preview_to_null(self, client, project, model_with_signals):
        """new_model_id=null → все текущие позиции в to_delete."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/model-preview?new_model_id=null")
        assert resp.status_code == 200
        data = resp.get_json()
        assert set(data["to_delete"]) == {"AI1", "DI1"}
        assert set(data["to_create"]) == set()
        assert set(data["to_keep"]) == set()

    def test_preview_to_empty_template(self, client, project, model_with_signals, model_empty_signals):
        """Новая модель с пустым шаблоном → все текущие позиции в to_delete."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(
            f"/api/devices/{device_id}/model-preview?new_model_id={model_empty_signals}"
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert set(data["to_delete"]) == {"AI1", "DI1"}
        assert set(data["to_create"]) == set()
        assert set(data["to_keep"]) == set()

    def test_preview_missing_param(self, client, project, model_with_signals):
        """new_model_id не передан → 400."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/model-preview")
        assert resp.status_code == 400

    def test_preview_nonexistent_model(self, client, project, model_with_signals):
        """new_model_id несуществующий → 400 с field/ref/id.

        Примечание: контракт REG-CONTRACT-devices §6.1 требует (field, ref, id),
        но не уточняет имя field. §7 упоминает ref_device_model_id для FK not found,
        §6.1 описывает new_model_id как параметр. Реализация возвращает field='new_model_id'.
        Принимаем оба варианта — неоднозначность контракта.
        """
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/model-preview?new_model_id=999999")
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        # Контракт неоднозначен: field может быть new_model_id (имя параметра)
        # или ref_device_model_id (имя FK-поля). Принимаем оба.
        assert d["field"] in ("new_model_id", "ref_device_model_id")
        assert d["ref"] == "device-model"
        assert d["id"] == 999999

    def test_preview_bool_model_id(self, client, project, model_with_signals):
        """new_model_id=true (bool) → 400."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/model-preview?new_model_id=true")
        assert resp.status_code == 400

    def test_preview_string_model_id(self, client, project, model_with_signals):
        """new_model_id='abc' (строка) → 400."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/model-preview?new_model_id=abc")
        assert resp.status_code == 400

    def test_preview_float_model_id(self, client, project, model_with_signals):
        """new_model_id=1.5 (float) → 400."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/model-preview?new_model_id=1.5")
        assert resp.status_code == 400

    def test_preview_device_not_found(self, client):
        """Прибор не найден → 404."""
        resp = client.get("/api/devices/999999/model-preview?new_model_id=1")
        assert resp.status_code == 404

    def test_preview_noninteger_device_id(self, client):
        """Нецелый device_id в пути → 404 (роутер не матчит)."""
        resp = client.get("/api/devices/abc/model-preview?new_model_id=1")
        assert resp.status_code == 404

    def test_preview_no_db_constraint_names(self, client, project, model_with_signals, model_v2):
        """В ответе нет системных имён ограничений БД (ck_/fk_/uq_/pk_)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/model-preview?new_model_id={model_v2}")
        body_str = _json.dumps(resp.get_json())
        for prefix in ("ck_", "fk_", "uq_", "pk_"):
            assert prefix not in body_str, f"Найдено системное имя ограничения: {prefix}"


# ===========================================================================
# 2.1.1. Смена модели по позиции — POST /api/devices/<id>/change-model
# ===========================================================================

class TestChangeModelBasic:
    """§6.2 POST /api/devices/<id>/change-model — сверка по позиции."""

    def test_change_keeps_matched_positions_with_same_id(
        self, client, project, model_with_signals, model_v2
    ):
        """Совпавшие позиции сохраняются с прежними id."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        before = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        ai1_id_before = next(s["id"] for s in before if s["position"] == "AI1")

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
        })
        assert resp.status_code == 200

        after = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        ai1_after = next(s for s in after if s["position"] == "AI1")
        assert ai1_after["id"] == ai1_id_before

    def test_change_deleted_signals_removed(self, client, project, model_with_signals, model_v2):
        """Отсутствующие в новом шаблоне позиции удаляются."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
        })

        positions = {s["position"] for s in
                     client.get(f"/api/devices/{device_id}/signals").get_json()["items"]}
        assert "DI1" not in positions

    def test_change_new_signals_created_from_template(
        self, client, project, model_with_signals, model_v2, refs_set
    ):
        """Новые сигналы создаются со значениями из шаблона; уставки/CS/cabinet = NULL."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
        })

        signals = {s["position"]: s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]}
        ao1 = signals["AO1"]
        # electrical_implementation_id из шаблона
        assert ao1["electrical_implementation_id"] == refs_set["electrical-implementation"]
        # уставки и CS/cabinet = NULL
        assert ao1["setpoint_level_id"] is None
        assert ao1["setpoint_value"] is None
        assert ao1["control_system_id"] is None
        assert ao1["target_cabinet_id"] is None
        # overrides пуст (значения из шаблона, переопределений нет)
        assert ao1["overrides"] == []

    def test_change_to_empty_template(self, client, project, model_with_signals, model_empty_signals):
        """Смена на модель с пустым шаблоном → все сигналы удалены."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_empty_signals,
        })
        assert resp.status_code == 200

        data = client.get(f"/api/devices/{device_id}/signals").get_json()
        assert data["items"] == []
        assert data["total"] == 0

    def test_change_updates_device_model_id(self, client, project, model_with_signals, model_v2):
        """После смены ref_device_model_id прибора обновляется."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
        })
        assert resp.status_code == 200
        assert resp.get_json()["ref_device_model_id"] == model_v2

    def test_change_response_contains_effective_values_and_overrides(
        self, client, project, model_with_signals, model_v2
    ):
        """Ответ change-model содержит эффективные значения + overrides."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
        })
        data = resp.get_json()
        assert "ref_device_model_id" in data
        assert "overrides" in data
        assert "id" in data
        assert isinstance(data["overrides"], list)

    def test_change_signal_invariants_preserved(
        self, client, project, model_with_signals, model_v2
    ):
        """position/device_id/project_id сохранённого сигнала не меняются."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        before = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        ai1_before = next(s for s in before if s["position"] == "AI1")

        client.post(f"/api/devices/{device_id}/change-model", json={"new_model_id": model_v2})

        after = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        ai1_after = next(s for s in after if s["position"] == "AI1")

        assert ai1_after["position"] == "AI1"
        assert ai1_after["device_id"] == device_id
        assert ai1_after["project_id"] == project.id


# ===========================================================================
# 2.1.2. reset_fields
# ===========================================================================

class TestChangeModelResetFields:
    """§6.2 reset_fields — допустимые значения и поведение."""

    def test_reset_setpoint_level_to_null(
        self, client, project, model_with_signals, model_v2, refs_set
    ):
        """reset_fields=['setpoint_level_id'] → сброс уставки в NULL для to_keep."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        # Задаём уставку вручную
        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        client.put(f"/api/signals/{ai1['id']}", json={
            "setpoint_level_id": refs_set["setpoint-level"],
        })

        # Меняем модель с сбросом
        client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": ["setpoint_level_id"],
        })

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        assert ai1["setpoint_level_id"] is None

    def test_reset_setpoint_value_to_null(self, client, project, model_with_signals, model_v2):
        """reset_fields=['setpoint_value'] → сброс значения уставки в NULL."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        client.put(f"/api/signals/{ai1['id']}", json={"setpoint_value": 5.0})

        client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": ["setpoint_value"],
        })

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        assert ai1["setpoint_value"] is None

    def test_reset_control_system_to_null(
        self, client, project, model_with_signals, model_v2, refs_set
    ):
        """reset_fields=['control_system_id'] → сброс CS в NULL для to_keep."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        client.put(f"/api/signals/{ai1['id']}", json={
            "control_system_id": refs_set["control-system"],
        })

        client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": ["control_system_id"],
        })

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        assert ai1["control_system_id"] is None

    def test_reset_electrical_implementation_to_template_value(
        self, client, project, model_with_signals, model_v2, refs_set,
        second_electrical_implementation_id
    ):
        """reset_fields=['electrical_implementation_id'] → сброс к значению из нового шаблона.

        Контракт: REG-ARCH-db §7.3 — сброс реализации = значение из нового шаблона;
        REG-CONTRACT-devices §6.2 — поле сбрасывается к значению из нового шаблона.
        Ожидание: после сброса override снят (NULL в строке), эффективное = из шаблона,
        overrides не содержит electrical_implementation_id.

        Расхождение REG-002 устранено (исправлено реализацией): reset_fields
        теперь снимает override (NULL в строке сигнала, значение наследуется из шаблона).
        """
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        # Создаём override
        client.put(f"/api/signals/{ai1['id']}", json={
            "electrical_implementation_id": second_electrical_implementation_id,
        })
        # Проверяем, что override создан
        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        assert "electrical_implementation_id" in ai1["overrides"]
        assert ai1["electrical_implementation_id"] == second_electrical_implementation_id

        # Сброс через change-model
        client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": ["electrical_implementation_id"],
        })

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        # Эффективное = из шаблона model_v2 (refs_set['electrical-implementation'])
        assert ai1["electrical_implementation_id"] == refs_set["electrical-implementation"]
        # Override снят
        assert "electrical_implementation_id" not in ai1["overrides"]

    def test_reset_electrical_implementation_when_template_null(
        self, client, project, model_no_electrical, model_v2, refs_set,
        second_electrical_implementation_id
    ):
        """reset electrical_implementation_id → NULL, если в новом шаблоне NULL.

        Используем model_no_electrical (AI1 с EI=NULL в шаблоне) и меняем на model_v2
        (AI1 с EI != NULL). Но логика: reset_fields сбрасывает к значению нового шаблона.
        Создаём override EI, меняем на model_v2 (где AI1.EI != NULL), reset → из шаблона.
        Здесь проверяем обратное: меняем на модель с EI=NULL в шаблоне → сброс в NULL.
        """
        # Прибор с model_v2 (AI1.EI = refs_set['electrical-implementation'])
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_v2,
        })
        device_id = resp.get_json()["id"]

        # Override AI1.EI на другое значение
        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        client.put(f"/api/signals/{ai1['id']}", json={
            "electrical_implementation_id": second_electrical_implementation_id,
        })

        # Меняем на model_no_electrical (где AI1.EI = NULL) с reset_fields
        client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_no_electrical,
            "reset_fields": ["electrical_implementation_id"],
        })

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        assert ai1["electrical_implementation_id"] is None
        assert "electrical_implementation_id" not in ai1["overrides"]

    def test_reset_unknown_field_400(self, client, project, model_with_signals, model_v2):
        """Недопустимое reset_fields → 400 details.field='reset_fields'."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": ["foo"],
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "reset_fields"

    def test_reset_empty_array_200(self, client, project, model_with_signals, model_v2):
        """reset_fields=[] → 200 (валидный no-op)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": [],
        })
        assert resp.status_code == 200

    def test_reset_null_array_200(self, client, project, model_with_signals, model_v2):
        """reset_fields=null → 200 (трактуется как [])."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": None,
        })
        assert resp.status_code == 200

    def test_reset_string_instead_of_array_400(self, client, project, model_with_signals, model_v2):
        """reset_fields='строка' → 400 details.field='reset_fields'."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": "electrical_implementation_id",
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "reset_fields"

    def test_reset_number_instead_of_array_400(self, client, project, model_with_signals, model_v2):
        """reset_fields=123 (число) → 400 details.field='reset_fields'."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": 123,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "reset_fields"

    def test_reset_object_instead_of_array_400(self, client, project, model_with_signals, model_v2):
        """reset_fields={} (объект) → 400 details.field='reset_fields'."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": {"field": "value"},
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "reset_fields"

    def test_reset_duplicates_idempotent(self, client, project, model_with_signals, model_v2):
        """Дубликаты в reset_fields → 200 (идемпотентно)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": ["electrical_implementation_id", "electrical_implementation_id"],
        })
        assert resp.status_code == 200

    def test_reset_all_four_valid_fields(self, client, project, model_with_signals, model_v2):
        """Все четыре допустимых reset_fields одновременно → 200."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
            "reset_fields": [
                "electrical_implementation_id",
                "setpoint_level_id",
                "setpoint_value",
                "control_system_id",
            ],
        })
        assert resp.status_code == 200


# ===========================================================================
# 2.1.3. Сброс модели в NULL — два случая различаем явно
# ===========================================================================

class TestChangeModelResetToNull:
    """Сброс модели в NULL через change-model и PUT.

    Два случая различаем явно:
    1. POST change-model с new_model_id=null → сигналы удаляются (§7.3).
    2. PUT /api/devices/<id> с ref_device_model_id=null → сигналы удаляются (§7.3).
    При этом PUT с непустым ref_device_model_id сигналы НЕ пересоздаёт (§5).
    """

    def test_change_model_to_null_deletes_signals(self, client, project, model_with_signals):
        """Случай 1: POST change-model с new_model_id=null → все сигналы удалены."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        assert client.get(f"/api/devices/{device_id}/signals").get_json()["total"] > 0

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": None,
        })
        assert resp.status_code == 200

        data = client.get(f"/api/devices/{device_id}/signals").get_json()
        assert data["items"] == []
        assert data["total"] == 0

    def test_change_model_to_null_ignores_reset_fields(self, client, project, model_with_signals):
        """new_model_id=null + непустой reset_fields → 200, reset_fields игнорируется."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": None,
            "reset_fields": ["electrical_implementation_id", "setpoint_level_id"],
        })
        assert resp.status_code == 200
        assert client.get(f"/api/devices/{device_id}/signals").get_json()["total"] == 0

    def test_change_model_to_null_sets_model_null(self, client, project, model_with_signals):
        """После сброса ref_device_model_id = null."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": None,
        })
        assert resp.get_json()["ref_device_model_id"] is None

    def test_put_model_to_null_deletes_signals(self, client, project, model_with_signals):
        """Случай 2: PUT /api/devices/<id> с ref_device_model_id=null → сигналы удалены (§7.3)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        assert client.get(f"/api/devices/{device_id}/signals").get_json()["total"] > 0

        resp = client.put(f"/api/devices/{device_id}", json={
            "ref_device_model_id": None,
        })
        assert resp.status_code == 200
        assert resp.get_json()["ref_device_model_id"] is None

        data = client.get(f"/api/devices/{device_id}/signals").get_json()
        assert data["items"] == []
        assert data["total"] == 0

    def test_put_nonnull_model_does_not_recreate_signals(
        self, client, project, model_with_signals, model_v2
    ):
        """Случай 3 (отличие): PUT с непустым ref_device_model_id НЕ пересоздаёт сигналы.

        Контракт §5: PUT с непустой моделью не синхронизирует сигналы.
        Состав и id сигналов сохраняются, даже если шаблон новой модели отличается.
        """
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        before = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        before_ids = {s["id"] for s in before}
        before_positions = {s["position"] for s in before}
        assert before_positions == {"AI1", "DI1"}

        resp = client.put(f"/api/devices/{device_id}", json={
            "ref_device_model_id": model_v2,
        })
        assert resp.status_code == 200
        assert resp.get_json()["ref_device_model_id"] == model_v2

        after = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        # Состав не изменился
        assert {s["id"] for s in after} == before_ids
        assert {s["position"] for s in after} == before_positions

    def test_put_nonnull_model_preserves_overrides(
        self, client, project, model_with_signals, model_v2, refs_set
    ):
        """PUT с непустой моделью не трогает overrides прибора."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
            "ip_rating_id": refs_set["ip-rating"],
        })
        device_id = resp.get_json()["id"]
        assert "ip_rating_id" in resp.get_json()["overrides"]

        resp = client.put(f"/api/devices/{device_id}", json={
            "ref_device_model_id": model_v2,
        })
        assert "ip_rating_id" in resp.get_json()["overrides"]


# ===========================================================================
# Ошибки change-model
# ===========================================================================

class TestChangeModelErrors:
    """Ошибки change-model — 400/404 форматы."""

    def test_change_model_empty_body_400(self, client, project, model_with_signals):
        """Пустое тело {} → 400 field='new_model_id'."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "new_model_id"

    def test_change_model_array_body_400_no_details(self, client, project, model_with_signals):
        """Тело не JSON-объект (массив) → 400 без details."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(
            f"/api/devices/{device_id}/change-model",
            data=_json.dumps([1, 2, 3]),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_change_model_null_body_400_no_details(self, client, project, model_with_signals):
        """Тело null → 400 без details."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(
            f"/api/devices/{device_id}/change-model",
            data=_json.dumps(None),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_change_model_scalar_body_400_no_details(self, client, project, model_with_signals):
        """Тело скаляр (число) → 400 без details."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(
            f"/api/devices/{device_id}/change-model",
            data=_json.dumps(42),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_change_model_nonexistent_model_400(self, client, project, model_with_signals):
        """new_model_id несуществующий → 400 с field/ref/id.

        Примечание: контракт неоднозначен относительно имени field.
        Принимаем new_model_id (имя параметра) или ref_device_model_id (имя FK-поля).
        """
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] in ("new_model_id", "ref_device_model_id")
        assert d["ref"] == "device-model"
        assert d["id"] == 999999

    def test_change_model_device_not_found_404(self, client):
        """Прибор не найден → 404."""
        resp = client.post("/api/devices/999999/change-model", json={"new_model_id": 1})
        assert resp.status_code == 404

    def test_change_model_bool_model_id_400(self, client, project, model_with_signals):
        """new_model_id=true (bool) → 400."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": True,
        })
        assert resp.status_code == 400

    def test_change_model_string_model_id_400(self, client, project, model_with_signals):
        """new_model_id='10' (строка) → 400."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": "10",
        })
        assert resp.status_code == 400

    def test_change_model_no_db_constraint_names(self, client, project, model_with_signals, model_v2):
        """В ответе нет системных имён ограничений БД."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
        })
        body_str = _json.dumps(resp.get_json())
        for prefix in ("ck_", "fk_", "uq_", "pk_"):
            assert prefix not in body_str
