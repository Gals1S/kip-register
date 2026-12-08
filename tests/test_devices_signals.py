"""Тесты автосоздания и каскадного удаления сигналов прибора."""

import pytest

def _create(client, project_id: int, tag: str = "PT-101", model_id: int | None = None, **extra) -> dict:
    payload = {"project_id": project_id, "tag": tag, **extra}
    if model_id is not None:
        payload["ref_device_model_id"] = model_id
    response = client.post("/api/devices", json=payload)
    assert response.status_code == 201, response.get_json()
    return response.get_json()

class TestAutoCreate:
    def test_post_with_model_creates_signals(self, client, project, model_with_signals):
        """POST с назначенной моделью → 201, сигналы созданы автоматически."""
        device = _create(client, project.id, "PT-1", model_with_signals)
        response = client.get(f"/api/devices/{device['id']}/signals")
        assert response.status_code == 200
        body = response.get_json()
        assert body["total"] == 2
        positions = {s["position"] for s in body["items"]}
        assert positions == {"AI1", "DI1"}

    def test_post_with_empty_model_creates_no_signals(self, client, project, empty_model):
        """POST с пустой моделью → 201, сигналов нет."""
        device = _create(client, project.id, "PT-1", empty_model)
        response = client.get(f"/api/devices/{device['id']}/signals")
        assert response.status_code == 200
        assert response.get_json()["total"] == 0

    def test_draft_has_no_signals(self, client, project):
        """POST без модели (черновик) → 201, сигналов нет."""
        device = _create(client, project.id, "PT-1")
        response = client.get(f"/api/devices/{device['id']}/signals")
        assert response.status_code == 200
        assert response.get_json()["total"] == 0

class TestRecreate:
    def test_put_change_non_null_model_forbidden(self, client, project, model_with_signals, empty_model):
        """Попытка смены модели с одной непустой на другую через PUT возвращает 400 (CORE-TASK-010)."""
        device = _create(client, project.id, "PT-1", model_with_signals)
        assert client.get(f"/api/devices/{device['id']}/signals").get_json()["total"] == 2
        
        # Попытка изменить модель через PUT
        response = client.put(
            f"/api/devices/{device['id']}",
            json={"ref_device_model_id": empty_model}
        )
        assert response.status_code == 400
        body = response.get_json()
        assert body["details"]["field"] == "ref_device_model_id"
        assert "change-model" in body["error"]
        
        # Сигналы остаются нетронутыми, так как операция отклонена
        signals_resp = client.get(f"/api/devices/{device['id']}/signals")
        assert signals_resp.get_json()["total"] == 2

    def test_change_model_to_empty_deletes_signals(self, client, project, model_with_signals, empty_model):
        """POST /change-model с пустой моделью → удаление всех сигналов."""
        device = _create(client, project.id, "PT-1", model_with_signals)
        assert client.get(f"/api/devices/{device['id']}/signals").get_json()["total"] == 2
        
        response = client.post(
            f"/api/devices/{device['id']}/change-model",
            json={"new_model_id": empty_model}
        )
        assert response.status_code == 200
        
        signals_resp = client.get(f"/api/devices/{device['id']}/signals")
        assert signals_resp.get_json()["total"] == 0

    def test_change_model_to_null_deletes_signals(self, client, project, model_with_signals):
        """POST /change-model с null → удаление всех сигналов (сброс в черновик)."""
        device = _create(client, project.id, "PT-1", model_with_signals)
        assert client.get(f"/api/devices/{device['id']}/signals").get_json()["total"] == 2
        
        response = client.post(
            f"/api/devices/{device['id']}/change-model",
            json={"new_model_id": None}
        )
        assert response.status_code == 200
        assert response.get_json()["ref_device_model_id"] is None
        
        signals_resp = client.get(f"/api/devices/{device['id']}/signals")
        assert signals_resp.get_json()["total"] == 0

class TestCascade:
    def test_delete_device_with_signals(self, client, project, model_with_signals):
        """DELETE прибора с сигналами → 204, сигналы каскадно удалены."""
        device = _create(client, project.id, "PT-1", model_with_signals)
        signals_resp = client.get(f"/api/devices/{device['id']}/signals")
        signal_ids = [s["id"] for s in signals_resp.get_json()["items"]]
        assert len(signal_ids) == 2

        assert client.delete(f"/api/devices/{device['id']}").status_code == 204

        for sid in signal_ids:
            assert client.put(f"/api/signals/{sid}", json={"control_system_id": None}).status_code == 404

    def test_delete_draft(self, client, project):
        """DELETE прибора-черновика → 204."""
        device = _create(client, project.id, "PT-1")
        assert client.delete(f"/api/devices/{device['id']}").status_code == 204