"""Тесты автосоздания и пересоздания сигналов приборов (CORE-TASK-006).

Проверяют связку «прибор ↔ сигналы»: создание прибора без стандарта
(черновик), автосоздание при POST/PUT со стандартом, пересоздание при
смене, сброс при NULL, каскадное удаление.
"""


def _create(client, tag: str, **extra) -> dict:
    payload = {"tag": tag, **extra}
    response = client.post("/api/devices", json=payload)
    assert response.status_code == 201, response.get_json()
    return response.get_json()


def _signals(client, device_id: int) -> dict:
    response = client.get(f"/api/devices/{device_id}/signals")
    assert response.status_code == 200, response.get_json()
    return response.get_json()


class TestAutoCreate:
    def test_draft_has_no_signals(self, client):
        """POST без стандарта → 201, сигналов нет."""
        device = _create(client, "PT-1")
        assert device["project_standard_id"] is None
        body = _signals(client, device["id"])
        assert body == {"items": [], "total": 0}

    def test_post_with_standard_creates_signals(
        self, client, standard_with_signals
    ):
        """POST со стандартом → сигналы созданы по шаблону, control_system = None."""
        device = _create(
            client, "PT-1", project_standard_id=standard_with_signals.id
        )
        body = _signals(client, device["id"])
        assert body["total"] == 2
        positions = {s["position"] for s in body["items"]}
        assert positions == {"AI1", "DI1"}
        for s in body["items"]:
            assert s["control_system_id"] is None

    def test_post_with_empty_standard_creates_no_signals(
        self, client, empty_standard
    ):
        """Стандарт без состава сигналов → сигналов нет."""
        device = _create(client, "PT-1", project_standard_id=empty_standard.id)
        body = _signals(client, device["id"])
        assert body == {"items": [], "total": 0}


class TestRecreate:
    def test_put_assign_standard_creates_signals(
        self, client, standard_with_signals
    ):
        """PUT назначает стандарт черновику → сигналы созданы."""
        device = _create(client, "PT-1")
        assert device["project_standard_id"] is None

        response = client.put(
            f"/api/devices/{device['id']}",
            json={"project_standard_id": standard_with_signals.id},
        )
        assert response.status_code == 200
        body = _signals(client, device["id"])
        assert body["total"] == 2
        for s in body["items"]:
            assert s["control_system_id"] is None

    def test_put_change_standard_recreates(
        self, client, standard_with_signals, empty_standard
    ):
        """PUT смена стандарта → старые удалены, новые по шаблону (пустой → 0)."""
        device = _create(
            client, "PT-1", project_standard_id=standard_with_signals.id
        )
        assert _signals(client, device["id"])["total"] == 2

        response = client.put(
            f"/api/devices/{device['id']}",
            json={"project_standard_id": empty_standard.id},
        )
        assert response.status_code == 200
        assert _signals(client, device["id"]) == {"items": [], "total": 0}

    def test_put_change_standard_resets_overrides(
        self, client, standard_with_signals, empty_standard, refs_set
    ):
        """Смена стандарта сбрасывает override сигнала (control_system тоже)."""
        device = _create(
            client, "PT-1", project_standard_id=standard_with_signals.id
        )
        signals = _signals(client, device["id"])["items"]
        ai1 = next(s for s in signals if s["position"] == "AI1")

        # Ставим control_system вручную
        r = client.put(
            f"/api/signals/{ai1['id']}",
            json={"control_system_id": refs_set["control-system"]},
        )
        assert r.status_code == 200
        assert r.get_json()["control_system_id"] == refs_set["control-system"]

        # Смена на другой стандарт с тем же составом невозможна (один
        # standard_with_signals), поэтому — на empty и обратно.
        client.put(
            f"/api/devices/{device['id']}",
            json={"project_standard_id": empty_standard.id},
        )
        client.put(
            f"/api/devices/{device['id']}",
            json={"project_standard_id": standard_with_signals.id},
        )
        # После пересоздания — новый AI1 с control_system = None
        new_signals = _signals(client, device["id"])["items"]
        new_ai1 = next(s for s in new_signals if s["position"] == "AI1")
        assert new_ai1["control_system_id"] is None
        assert new_ai1["overrides"] == []

    def test_put_same_standard_keeps_overrides(
        self, client, standard_with_signals, refs_set
    ):
        """PUT с тем же стандартом (no-op) → сигналы не пересоздаются."""
        device = _create(
            client, "PT-1", project_standard_id=standard_with_signals.id
        )
        ai1 = next(
            s for s in _signals(client, device["id"])["items"]
            if s["position"] == "AI1"
        )
        client.put(
            f"/api/signals/{ai1['id']}",
            json={"control_system_id": refs_set["control-system"]},
        )

        # PUT прибора с тем же стандартом
        response = client.put(
            f"/api/devices/{device['id']}",
            json={"project_standard_id": standard_with_signals.id},
        )
        assert response.status_code == 200
        # Тот же сигнал, override сохранён
        after = next(
            s for s in _signals(client, device["id"])["items"]
            if s["position"] == "AI1"
        )
        assert after["id"] == ai1["id"]
        assert after["control_system_id"] == refs_set["control-system"]

    def test_put_reset_standard_deletes_signals(
        self, client, standard_with_signals
    ):
        """PUT сброс стандарта в NULL → сигналы удалены."""
        device = _create(
            client, "PT-1", project_standard_id=standard_with_signals.id
        )
        assert _signals(client, device["id"])["total"] == 2

        response = client.put(
            f"/api/devices/{device['id']}",
            json={"project_standard_id": None},
        )
        assert response.status_code == 200
        assert response.get_json()["project_standard_id"] is None
        assert _signals(client, device["id"]) == {"items": [], "total": 0}


class TestCascade:
    def test_delete_device_with_signals(self, client, standard_with_signals):
        """DELETE прибора с сигналами → 204 (CASCADE)."""
        device = _create(
            client, "PT-1", project_standard_id=standard_with_signals.id
        )
        assert _signals(client, device["id"])["total"] == 2

        response = client.delete(f"/api/devices/{device['id']}")
        assert response.status_code == 204

    def test_delete_draft(self, client):
        """DELETE прибора-черновика → 204."""
        device = _create(client, "PT-1")
        assert client.delete(f"/api/devices/{device['id']}").status_code == 204