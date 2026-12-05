"""Контрактные тесты наследования: граничные случаи (CORE-TASK-009).

Покрытие (REG-TASK-TEST-005-core-api.md, п.2.1.9 + раздел 3 «Граничные значения»):
- Override, равный значению модели, всё равно входит в overrides.
- Прибор-черновик без модели.
- Пустой шаблон сигналов модели.
- Наследование по нескольким полям одновременно.
- overrides порядок проверки через set.
- Сброс всех override через PUT.
- Сигнал, наследуемый из шаблона при первой модели, оставшейся после PUT модели.

Контракты:
- REG-CONTRACT-devices.md §3, §10.2.3 (override равный модели)
- REG-CONTRACT-signals.md §3, §7.2.2

Метод: Black-box (только HTTP через Flask test_client).
"""

import pytest


# ===========================================================================
# Override, равный модели, всё равно override
# ===========================================================================

class TestOverrideEqualToModel:
    """§10.2.3: Override, равный значению модели, всё равно входит в overrides."""

    def test_create_with_override_equal_to_model(self, client, project, model, refs_set):
        """POST с ip_rating_id = значению из модели → в overrides."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "ip_rating_id": refs_set["ip-rating"],
        })
        data = resp.get_json()
        assert "ip_rating_id" in data["overrides"]
        assert data["ip_rating_id"] == refs_set["ip-rating"]

    def test_put_override_equal_to_model(self, client, project, model, refs_set):
        """PUT с ip_rating_id = значению из модели → в overrides."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
        })
        device_id = resp.get_json()["id"]
        assert "ip_rating_id" not in resp.get_json()["overrides"]

        resp = client.put(f"/api/devices/{device_id}", json={
            "ip_rating_id": refs_set["ip-rating"],
        })
        data = resp.get_json()
        assert "ip_rating_id" in data["overrides"]

    def test_signal_override_equal_to_template(self, client, project, model_with_signals, refs_set):
        """§7.2.2: Signal override, равный значению шаблона, всё равно в overrides."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]
        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")

        resp = client.put(f"/api/signals/{ai1['id']}", json={
            "electrical_implementation_id": refs_set["electrical-implementation"],
        })
        data = resp.get_json()
        # AI1 в шаблоне имеет EI = refs_set['electrical-implementation']
        assert "electrical_implementation_id" in data["overrides"]


# ===========================================================================
# Прибор-черновик
# ===========================================================================

class TestDraftDevice:
    """Прибор без модели — все наследуемые NULL, overrides=[]."""

    def test_draft_create_minimal(self, client, project):
        """Минимальный черновик: только project_id и tag."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
        })
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["ref_device_model_id"] is None
        assert data["overrides"] == []

    def test_draft_signals_empty(self, client, project):
        """GET /signals для черновика → items=[], total=0."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
        })
        device_id = resp.get_json()["id"]

        signals = client.get(f"/api/devices/{device_id}/signals").get_json()
        assert signals["items"] == []
        assert signals["total"] == 0

    def test_draft_to_model_creates_signals(self, client, project, model_with_signals):
        """Назначение модели через change-model черновику создаёт сигналы."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
        })
        device_id = resp.get_json()["id"]
        assert client.get(f"/api/devices/{device_id}/signals").get_json()["total"] == 0

        client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_with_signals,
        })

        signals = client.get(f"/api/devices/{device_id}/signals").get_json()
        assert signals["total"] == 2
        assert {s["position"] for s in signals["items"]} == {"AI1", "DI1"}

    def test_draft_to_model_via_put_no_signals(self, client, project, model_with_signals):
        """Назначение модели через PUT не создаёт сигналы (§5)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
        })
        device_id = resp.get_json()["id"]

        client.put(f"/api/devices/{device_id}", json={
            "ref_device_model_id": model_with_signals,
        })

        # Сигналов НЕТ — PUT не пересоздаёт
        signals = client.get(f"/api/devices/{device_id}/signals").get_json()
        assert signals["total"] == 0


# ===========================================================================
# Пустой шаблон сигналов
# ===========================================================================

class TestEmptySignalTemplate:
    """Модель с пустым шаблоном сигналов."""

    def test_create_device_no_signals(self, client, project, model_empty_signals):
        """POST устройства с моделью с пустым шаблоном → сигналов нет."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_empty_signals,
        })
        device_id = resp.get_json()["id"]

        signals = client.get(f"/api/devices/{device_id}/signals").get_json()
        assert signals["items"] == []
        assert signals["total"] == 0

    def test_change_model_to_empty(self, client, project, model_with_signals, model_empty_signals):
        """Смена на модель с пустым шаблоном → все сигналы удалены."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]
        assert client.get(f"/api/devices/{device_id}/signals").get_json()["total"] == 2

        client.post(f"/api/devices/{device_id}/change-model", json={
            "new_model_id": model_empty_signals,
        })

        signals = client.get(f"/api/devices/{device_id}/signals").get_json()
        assert signals["items"] == []
        assert signals["total"] == 0


# ===========================================================================
# Множественные override
# ===========================================================================

class TestMultipleOverrides:
    """Несколько override одновременно — состав overrides проверяем через set."""

    def test_create_with_multiple_overrides(
        self, client, project, model, refs_set, second_ip_rating_id
    ):
        """POST с двумя override — оба в overrides."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "ip_rating_id": second_ip_rating_id,
            "climate_rating_id": refs_set["climate-rating"],
        })
        data = resp.get_json()
        assert set(data["overrides"]) >= {"ip_rating_id", "climate_rating_id"}

    def test_reset_all_overrides_via_put(
        self, client, project, model, refs_set, second_ip_rating_id
    ):
        """Сброс всех override через PUT с null → overrides пуст."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "ip_rating_id": second_ip_rating_id,
        })
        device_id = resp.get_json()["id"]
        assert "ip_rating_id" in resp.get_json()["overrides"]

        resp = client.put(f"/api/devices/{device_id}", json={
            "ip_rating_id": None,
        })
        data = resp.get_json()
        assert "ip_rating_id" not in data["overrides"]
        # Эффективное = из модели
        assert data["ip_rating_id"] == refs_set["ip-rating"]


# ===========================================================================
# Сигнал — позиция и инварианты
# ===========================================================================

class TestSignalInvariants:
    """Инварианты сигнала: position/device_id/project_id неизменяемы."""

    def test_signal_position_immutable(self, client, project, model_with_signals):
        """Попытка PUT signal с position → 400."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]
        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")

        resp = client.put(f"/api/signals/{ai1['id']}", json={"position": "AI2"})
        assert resp.status_code == 400
        assert "position" in resp.get_json()["details"]["fields"]

    def test_signal_device_id_immutable(self, client, project, model_with_signals):
        """Попытка PUT signal с device_id → 400."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]
        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")

        resp = client.put(f"/api/signals/{ai1['id']}", json={"device_id": 999})
        assert resp.status_code == 400
        assert "device_id" in resp.get_json()["details"]["fields"]

    def test_signal_project_id_immutable(self, client, project, model_with_signals):
        """Попытка PUT signal с project_id → 400."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model_with_signals,
        })
        device_id = resp.get_json()["id"]
        ai1 = next(s for s in
                   client.get(f"/api/devices/{device_id}/signals").get_json()["items"]
                   if s["position"] == "AI1")

        resp = client.put(f"/api/signals/{ai1['id']}", json={"project_id": 999})
        assert resp.status_code == 400
        assert "project_id" in resp.get_json()["details"]["fields"]


# ===========================================================================
# Граничные значения — strip, max_length, nullable
# ===========================================================================

class TestStripAndBoundaries:
    """Граничные значения: strip-нормализация, max_length, nullable."""

    def test_tag_strip_on_create(self, client, project):
        """tag с пробелами по краям сохраняется после strip."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "  PT-001  ",
        })
        assert resp.get_json()["tag"] == "PT-001"

    def test_process_connection_size_strip(self, client, project, model):
        """process_connection_size с пробелами сохраняется после strip."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "process_connection_size": "  DN50  ",
        })
        data = resp.get_json()
        assert data["process_connection_size"] == "DN50"
        assert "process_connection_size" in data["overrides"]

    def test_process_connection_size_empty_400(self, client, project, model):
        """process_connection_size='' → 400 (override пустой строкой невозможен)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "process_connection_size": "",
        })
        assert resp.status_code == 400

    def test_process_connection_size_whitespace_400(self, client, project, model):
        """process_connection_size='   ' → 400."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "process_connection_size": "   ",
        })
        assert resp.status_code == 400

    def test_process_connection_size_null_resets_override(
        self, client, project, model, refs_set
    ):
        """process_connection_size=null → сброс override."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "process_connection_size": "DN100",
        })
        device_id = resp.get_json()["id"]

        resp = client.put(f"/api/devices/{device_id}", json={
            "process_connection_size": None,
        })
        data = resp.get_json()
        # Эффективное = из модели
        assert data["process_connection_size"] == "DN50"
        assert "process_connection_size" not in data["overrides"]

    def test_process_connection_size_too_long_400(self, client, project, model):
        """process_connection_size длиннее 20 → 400."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "process_connection_size": "X" * 21,
        })
        assert resp.status_code == 400

    def test_cable_entry_count_null_inherits_from_model(self, client, project, model):
        """cable_entry_count=null → наследуется из модели (= 2)."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "cable_entry_count": None,
        })
        data = resp.get_json()
        assert data["cable_entry_count"] == 2
        assert "cable_entry_count" not in data["overrides"]

    def test_cable_entry_count_override(self, client, project, model):
        """cable_entry_count=4 → override."""
        resp = client.post("/api/devices", json={
            "project_id": project.id, "tag": "PT-001",
            "ref_device_model_id": model,
            "cable_entry_count": 4,
        })
        data = resp.get_json()
        assert data["cable_entry_count"] == 4
        assert "cable_entry_count" in data["overrides"]
