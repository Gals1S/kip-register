"""Контрактные тесты API сигналов (CORE-TASK-009).

Покрытие (REG-TASK-TEST-005-core-api.md, п.2.1):
- 2.1.5 Уставки — только ручной ввод (NULL при автосоздании, не в overrides)
- 2.1.6 API сигналов без POST/DELETE (405); GET /signals; PUT /signals/<id>

Контракты:
- REG-CONTRACT-signals.md (полностью)
- REG-CONTRACT-devices.md §4 (POST создаёт сигналы из шаблона)
- REG-SPEC.md §4 (отсутствие POST/DELETE для сигналов)

Имя файла: test_signals_contract_api.py — добавлен суффикс _contract, чтобы
избежать конфликта с существующим tests/independent/test_signals_api.py.

Метод: Black-box (только HTTP через Flask test_client).
"""

import json as _json

import pytest


# ===========================================================================
# 2.1.5. Уставки — только ручной ввод
# ===========================================================================

class TestSetpointsManualOnly:
    """Уставки (setpoint_level_id, setpoint_value) не наследуются и не появляются в overrides."""

    def test_autocreated_signals_have_null_setpoints(self, client, project, model_with_signals):
        """При POST /devices с моделью автосозданные сигналы имеют уставки NULL."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        signals = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        for sig in signals:
            assert sig["setpoint_level_id"] is None
            assert sig["setpoint_value"] is None

    def test_autocreated_signals_setpoints_not_in_overrides(self, client, project, model_with_signals):
        """Уставки не попадают в overrides автосозданных сигналов."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        signals = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        for sig in signals:
            assert "setpoint_level_id" not in sig["overrides"]
            assert "setpoint_value" not in sig["overrides"]

    def test_change_model_new_signals_have_null_setpoints(
        self, client, project, model_with_signals, model_v2
    ):
        """При change-model новые сигналы создаются с уставками NULL."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_v2,
        })

        signals = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        ao1 = next(s for s in signals if s["position"] == "AO1")
        assert ao1["setpoint_level_id"] is None
        assert ao1["setpoint_value"] is None
        assert "setpoint_level_id" not in ao1["overrides"]
        assert "setpoint_value" not in ao1["overrides"]

    def test_put_setpoint_level_creates_value_not_override(
        self, client, project, model_with_signals, refs_set
    ):
        """PUT /signals с setpoint_level_id устанавливает значение, не override."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")

        resp = client.put(f"/api/signals/{ai1['id']}", json={
            "setpoint_level_id": refs_set["setpoint-level"],
        })
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["setpoint_level_id"] == refs_set["setpoint-level"]
        # Не в overrides
        assert "setpoint_level_id" not in data["overrides"]

    def test_put_setpoint_value_creates_value_not_override(self, client, project, model_with_signals):
        """PUT /signals с setpoint_value устанавливает значение, не override."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")

        resp = client.put(f"/api/signals/{ai1['id']}", json={
            "setpoint_value": 5.5,
        })
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["setpoint_value"] == 5.5
        assert "setpoint_value" not in data["overrides"]

    def test_setpoint_value_int_ok(self, client, project, model_with_signals):
        """setpoint_value int → 200."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")

        resp = client.put(f"/api/signals/{ai1['id']}", json={"setpoint_value": 5})
        assert resp.status_code == 200
        assert resp.get_json()["setpoint_value"] == 5

    def test_setpoint_value_null_resets(self, client, project, model_with_signals):
        """setpoint_value null → сброс в NULL (200)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")
        client.put(f"/api/signals/{ai1['id']}", json={"setpoint_value": 5.0})

        resp = client.put(f"/api/signals/{ai1['id']}", json={"setpoint_value": None})
        assert resp.status_code == 200
        assert resp.get_json()["setpoint_value"] is None


# ===========================================================================
# 2.1.6. API сигналов без POST/DELETE
# ===========================================================================

class TestSignalsNoPostDelete:
    """POST/DELETE для /api/signals не определены → 404/405.

    Контракт REG-CONTRACT-signals §2 явно допускает оба кода: «404/405 (маршрут не определён)».
    Реализация возвращает 404 (URL не зарегистрирован).
    """

    def test_post_signals_404_or_405(self, client):
        """POST /api/signals → 404 или 405 (контракт допускает оба)."""
        resp = client.post("/api/signals", json={"position": "AI1"})
        assert resp.status_code in (404, 405)

    def test_post_signals_no_body_404_or_405(self, client):
        """POST /api/signals без тела → 404 или 405."""
        resp = client.post("/api/signals")
        assert resp.status_code in (404, 405)

    def test_delete_signals_404_or_405(self, client):
        """DELETE /api/signals/<id> → 404 или 405 (маршрут не определён)."""
        resp = client.delete("/api/signals/1")
        assert resp.status_code in (404, 405)

    def test_delete_signals_noninteger_id_404_or_405(self, client):
        """DELETE /api/signals/abc → 404 или 405 (роутер не матчит)."""
        resp = client.delete("/api/signals/abc")
        assert resp.status_code in (404, 405)


# ===========================================================================
# GET /api/devices/<device_id>/signals
# ===========================================================================

class TestGetSignalsList:
    """GET /api/devices/<id>/signals — список сигналов прибора."""

    def test_get_signals_happy_path(self, client, project, model_with_signals):
        """Happy path: items/total, формат {items, total}."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/signals")
        assert resp.status_code == 200
        data = resp.get_json()
        assert "items" in data
        assert "total" in data
        assert data["total"] == 2
        assert len(data["items"]) == 2

    def test_get_signals_positions_as_set(self, client, project, model_with_signals):
        """Состав позиций проверяем через set (порядок не гарантирован)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/signals")
        positions = {s["position"] for s in resp.get_json()["items"]}
        assert positions == {"AI1", "DI1"}

    def test_get_signals_full_object_fields(self, client, project, model_with_signals):
        """Каждый сигнал — полный объект с эффективными значениями + overrides + аудит."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/signals")
        sig = resp.get_json()["items"][0]
        # Обязательные поля
        for field in ("id", "project_id", "device_id", "position",
                      "electrical_implementation_id", "setpoint_level_id",
                      "setpoint_value", "target_cabinet_id", "control_system_id",
                      "overrides", "created_by", "created_at",
                      "updated_by", "updated_at"):
            assert field in sig, f"Отсутствует поле {field}"

    def test_get_signals_draft_device_empty(self, client, project):
        """Черновик (без модели) → items=[], total=0, 200."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/signals")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["items"] == []
        assert data["total"] == 0

    def test_get_signals_empty_template_empty(self, client, project, model_empty_signals):
        """Прибор с моделью, у которой пустой шаблон → items=[], total=0, 200."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_empty_signals,
        })
        device_id = resp.get_json()["id"]

        resp = client.get(f"/api/devices/{device_id}/signals")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["items"] == []
        assert data["total"] == 0

    def test_get_signals_device_not_found_404(self, client):
        """Прибор не найден → 404 без details."""
        resp = client.get("/api/devices/999999/signals")
        assert resp.status_code == 404
        assert "details" not in resp.get_json()
        assert "error" in resp.get_json()

    def test_get_signals_noninteger_device_id_404(self, client):
        """Нецелый device_id в пути → 404."""
        for bad in ("abc", "1.5", "-1", "1e3"):
            resp = client.get(f"/api/devices/{bad}/signals")
            assert resp.status_code == 404, f"Ожидался 404 для device_id={bad!r}"


# ===========================================================================
# PUT /api/signals/<signal_id>
# ===========================================================================

class TestPutSignalHappyPath:
    """PUT /signals/<id> — happy path для 5 изменяемых полей."""

    def _get_ai1_id(self, client, device_id):
        items = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        return next(s for s in items if s["position"] == "AI1")["id"]

    def test_put_electrical_implementation_override(
        self, client, project, model_with_signals, second_electrical_implementation_id
    ):
        """PUT electrical_implementation_id = значение → override."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={
            "electrical_implementation_id": second_electrical_implementation_id,
        })
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["electrical_implementation_id"] == second_electrical_implementation_id
        assert "electrical_implementation_id" in data["overrides"]

    def test_put_electrical_implementation_null_resets_override(
        self, client, project, model_with_signals, refs_set,
        second_electrical_implementation_id
    ):
        """PUT electrical_implementation_id = null → сброс override (эффективное из шаблона)."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        # Создаём override
        client.put(f"/api/signals/{sig_id}", json={
            "electrical_implementation_id": second_electrical_implementation_id,
        })
        # Сбрасываем
        resp = client.put(f"/api/signals/{sig_id}", json={
            "electrical_implementation_id": None,
        })
        assert resp.status_code == 200
        data = resp.get_json()
        # Эффективное = из шаблона (refs_set['electrical-implementation'])
        assert data["electrical_implementation_id"] == refs_set["electrical-implementation"]
        assert "electrical_implementation_id" not in data["overrides"]

    def test_put_setpoint_level_id_null(self, client, project, model_with_signals, refs_set):
        """PUT setpoint_level_id = null → 200, NULL."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        client.put(f"/api/signals/{sig_id}", json={
            "setpoint_level_id": refs_set["setpoint-level"],
        })
        resp = client.put(f"/api/signals/{sig_id}", json={
            "setpoint_level_id": None,
        })
        assert resp.status_code == 200
        assert resp.get_json()["setpoint_level_id"] is None

    def test_put_setpoint_value_null(self, client, project, model_with_signals):
        """PUT setpoint_value = null → 200, NULL."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        client.put(f"/api/signals/{sig_id}", json={"setpoint_value": 5.0})
        resp = client.put(f"/api/signals/{sig_id}", json={"setpoint_value": None})
        assert resp.status_code == 200
        assert resp.get_json()["setpoint_value"] is None

    def test_put_control_system_id(self, client, project, model_with_signals, refs_set):
        """PUT control_system_id = значение → 200."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={
            "control_system_id": refs_set["control-system"],
        })
        assert resp.status_code == 200
        assert resp.get_json()["control_system_id"] == refs_set["control-system"]
        assert "control_system_id" not in resp.get_json()["overrides"]

    def test_put_control_system_id_null(self, client, project, model_with_signals, refs_set):
        """PUT control_system_id = null → 200, NULL."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        client.put(f"/api/signals/{sig_id}", json={
            "control_system_id": refs_set["control-system"],
        })
        resp = client.put(f"/api/signals/{sig_id}", json={
            "control_system_id": None,
        })
        assert resp.status_code == 200
        assert resp.get_json()["control_system_id"] is None

    def test_put_target_cabinet_id(self, client, project, model_with_signals, cabinet_id):
        """PUT target_cabinet_id = значение → 200."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={
            "target_cabinet_id": cabinet_id,
        })
        assert resp.status_code == 200
        assert resp.get_json()["target_cabinet_id"] == cabinet_id
        assert "target_cabinet_id" not in resp.get_json()["overrides"]

    def test_put_target_cabinet_id_null(self, client, project, model_with_signals, cabinet_id):
        """PUT target_cabinet_id = null → 200, NULL."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        client.put(f"/api/signals/{sig_id}", json={"target_cabinet_id": cabinet_id})
        resp = client.put(f"/api/signals/{sig_id}", json={"target_cabinet_id": None})
        assert resp.status_code == 200
        assert resp.get_json()["target_cabinet_id"] is None


class TestPutSignalErrors:
    """PUT /signals/<id> — негативные сценарии."""

    def _get_ai1_id(self, client, device_id):
        items = client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
        return next(s for s in items if s["position"] == "AI1")["id"]

    def test_put_signal_not_found_404(self, client):
        """Сигнал не найден → 404 без details."""
        resp = client.put("/api/signals/999999", json={"setpoint_value": 1.0})
        assert resp.status_code == 404
        assert "details" not in resp.get_json()

    def test_put_signal_noninteger_id_404(self, client):
        """Нецелый signal_id в пути → 404."""
        for bad in ("abc", "1.5", "-1", "1e3"):
            resp = client.put(f"/api/signals/{bad}", json={"setpoint_value": 1.0})
            assert resp.status_code == 404, f"Ожидался 404 для signal_id={bad!r}"

    def test_put_signal_position_unknown_400(self, client, project, model_with_signals):
        """Передача position → 400 fields (position неизменяем)."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={"position": "AI2"})
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert "fields" in d
        assert "position" in d["fields"]

    def test_put_signal_device_id_unknown_400(self, client, project, model_with_signals):
        """Передача device_id → 400 fields (device_id неизменяем)."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={"device_id": 999})
        assert resp.status_code == 400
        assert "device_id" in resp.get_json()["details"]["fields"]

    def test_put_signal_project_id_unknown_400(self, client, project, model_with_signals):
        """Передача project_id → 400 fields (project_id неизменяем)."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={"project_id": 999})
        assert resp.status_code == 400
        assert "project_id" in resp.get_json()["details"]["fields"]

    def test_put_signal_audit_fields_unknown_400(self, client, project, model_with_signals):
        """Аудит-поля в теле → 400 fields (сортированный список)."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={
            "created_by": "system", "created_at": "2026-01-01T00:00:00+00:00",
            "updated_by": "system", "updated_at": "2026-01-01T00:00:00+00:00",
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert "fields" in d
        # Список отсортированный
        assert d["fields"] == sorted(d["fields"])
        for f in ("created_by", "created_at", "updated_by", "updated_at"):
            assert f in d["fields"]

    def test_put_signal_empty_body_400_no_details(self, client, project, model_with_signals):
        """Пустое тело {} → 400 без details."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={})
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_put_signal_array_body_400_no_details(self, client, project, model_with_signals):
        """Тело массив → 400 без details."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(
            f"/api/signals/{sig_id}",
            data=_json.dumps([1, 2, 3]),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_put_signal_null_body_400_no_details(self, client, project, model_with_signals):
        """Тело null → 400 без details."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(
            f"/api/signals/{sig_id}",
            data=_json.dumps(None),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "details" not in resp.get_json()

    def test_put_signal_fk_not_int_400(self, client, project, model_with_signals):
        """FK не int → 400 field."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={
            "electrical_implementation_id": "abc",
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "electrical_implementation_id"

    def test_put_signal_fk_bool_400(self, client, project, model_with_signals):
        """FK bool → 400 field."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={
            "electrical_implementation_id": True,
        })
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "electrical_implementation_id"

    def test_put_signal_fk_not_found_400(self, client, project, model_with_signals):
        """FK запись не найдена → 400 field/ref/id."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={
            "electrical_implementation_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "electrical_implementation_id"
        assert d["ref"] == "electrical-implementation"
        assert d["id"] == 999999

    def test_put_signal_setpoint_value_bool_400(self, client, project, model_with_signals):
        """setpoint_value = bool → 400 field."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={"setpoint_value": True})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "setpoint_value"

    def test_put_signal_setpoint_value_string_400(self, client, project, model_with_signals):
        """setpoint_value = '5.0' (строка) → 400 field."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={"setpoint_value": "5.0"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "setpoint_value"

    def test_put_signal_setpoint_level_not_found_400(self, client, project, model_with_signals):
        """setpoint_level_id FK не найден → 400 field/ref/id."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={
            "setpoint_level_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "setpoint_level_id"
        assert d["ref"] == "setpoint-level"
        assert d["id"] == 999999

    def test_put_signal_control_system_not_found_400(self, client, project, model_with_signals):
        """control_system_id FK не найден → 400 field/ref/id."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={
            "control_system_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "control_system_id"
        assert d["ref"] == "control-system"
        assert d["id"] == 999999

    def test_put_signal_target_cabinet_not_found_400(self, client, project, model_with_signals):
        """target_cabinet_id FK не найден → 400 field/ref/id."""
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={
            "target_cabinet_id": 999999,
        })
        assert resp.status_code == 400
        d = resp.get_json()["details"]
        assert d["field"] == "target_cabinet_id"
        assert d["ref"] == "cabinet"
        assert d["id"] == 999999

    def test_put_signal_iso8601_audit(self, client, project, model_with_signals):
        """Аудит-поля — ISO 8601 с +00:00."""
        import re
        device_id = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        }).get_json()["id"]
        sig_id = self._get_ai1_id(client, device_id)

        resp = client.put(f"/api/signals/{sig_id}", json={"setpoint_value": 1.0})
        data = resp.get_json()
        iso_re = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?\+00:00$")
        assert iso_re.match(data["created_at"]), data["created_at"]
        assert iso_re.match(data["updated_at"]), data["updated_at"]
