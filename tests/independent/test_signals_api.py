"""Black-box тесты сигналов прибора: CORE-TASK-006 / CORE-ADR-014.

Независимый тестировщик. Код реализации не используется.
Покрывает: черновик, автосоздание/пересоздание сигналов, GET/PUT,
каскадное удаление, формат ошибок CORE-TASK-005.

Фикстуры: client, session, refs_set, standard, empty_standard,
standard_with_signals (AI1 с шаблоном, DI1 без значений).
Второй шаблон (_make_standard_with_signals_2) создаётся в файле —
нужен для сценария смены стандарта «с сигналами → с сигналами» (Q1).
session используется только для setup-данных (Q8).
"""
from datetime import datetime

import pytest

from kip_register.db.standard import ProjectStandard, ProjectStandardSignal


INHERITED_DEVICE_FIELDS = [
    "ip_rating_id", "ex_marking_id", "climate_rating_id",
    "wetted_material_id", "body_material_id",
    "process_connection_type_id", "process_connection_size",
    "cable_entry_type_id", "cable_entry_count",
]


# ---------------------------------------------------------------- helpers

def _check_no_constraint(obj):
    if isinstance(obj, dict):
        assert "constraint" not in obj, f"unexpected 'constraint' key: {obj}"
        for v in obj.values():
            _check_no_constraint(v)
    elif isinstance(obj, list):
        for v in obj:
            _check_no_constraint(v)


def assert_4xx(response, status):
    assert response.status_code == status, (
        f"expected {status}, got {response.status_code}: "
        f"{response.get_data(as_text=True)}"
    )
    body = response.get_json()
    assert body is not None, f"non-JSON body: {response.get_data(as_text=True)}"
    assert "error" in body, f"no 'error' key: {body}"
    _check_no_constraint(body)
    return body


def assert_400_no_details(response):
    body = assert_4xx(response, 400)
    assert "details" not in body, f"unexpected details: {body}"
    return body


def assert_404_json(response):
    assert response.status_code == 404, response.get_data(as_text=True)
    body = response.get_json()
    assert body is not None, "404 must be JSON"
    assert "error" in body, body
    assert "details" not in body, body
    assert "application/json" in response.content_type
    return body


def _create_device(client, tag, standard_id=None, **extra):
    payload = {"tag": tag, **extra}
    if standard_id is not None:
        payload["project_standard_id"] = standard_id
    r = client.post("/api/devices", json=payload)
    assert r.status_code == 201, r.get_data(as_text=True)
    return r.get_json()


def _get_signals(client, device_id):
    r = client.get(f"/api/devices/{device_id}/signals")
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


def _signal_by_position(client, device_id, position):
    body = _get_signals(client, device_id)
    for s in body["items"]:
        if s["position"] == position:
            return s
    raise AssertionError(
        f"signal at {position!r} not found in device {device_id}: "
        f"{[s['position'] for s in body['items']]}"
    )


def _assert_iso_utc(value):
    assert isinstance(value, str), value
    assert "T" in value, value
    assert value.endswith("+00:00"), value
    datetime.fromisoformat(value)


def _make_standard_with_signals_2(session, refs_set) -> ProjectStandard:
    """Второй стандарт с составом сигналов (AI1, DI1).

    Отличается от standard_with_signals шаблоном AI1:
    setpoint_level_id = NULL, setpoint_value = 75.
    Нужен для сценария «смена стандарта с сигналами → с сигналами»:
    старые сигналы должны быть удалены, новые созданы по шаблону.
    """
    std = ProjectStandard(
        device_model_id=refs_set["device-model"],
        name="Стандарт с сигналами 2",
    )
    session.add(std)
    session.flush()
    session.add_all([
        ProjectStandardSignal(
            project_standard_id=std.id,
            position="AI1",
            electrical_implementation_id=refs_set["electrical-implementation"],
            # setpoint_level_id намеренно NULL — отличается от шаблона 1
            setpoint_value=75,
        ),
        ProjectStandardSignal(
            project_standard_id=std.id,
            position="DI1",
        ),
    ])
    session.commit()
    session.refresh(std)
    return std


def _create_new_elec_impl(client):
    r = client.post("/api/refs/electrical-implementation",
                    json={"name": "8 каналов", "core_count": 8})
    assert r.status_code == 201, r.get_data(as_text=True)
    return r.get_json()["id"]


def _fresh_ai1(client, standard_with_signals):
    """Создать прибор, вернуть id сигнала AI1."""
    d = _create_device(client, "D-1", standard_with_signals.id)
    return _signal_by_position(client, d["id"], "AI1")["id"]


# ---------------------------------------------------------------- черновик
# POST без project_standard_id (missing или explicit null) → 201, черновик.
# (Закрывает обоснованность удаления двух старых тестов — §2.1 п.2 задания.)

@pytest.mark.parametrize("extra", [{}, {"project_standard_id": None}])
def test_draft_device_creation_contract(client, extra):
    r = client.post("/api/devices", json={"tag": "D-1", **extra})
    assert r.status_code == 201, r.get_data(as_text=True)
    body = r.get_json()
    assert body["project_standard_id"] is None
    assert body["overrides"] == []
    for f in INHERITED_DEVICE_FIELDS:
        assert body[f] is None, f


def test_draft_device_signals_empty(client):
    d = _create_device(client, "D-1")
    body = _get_signals(client, d["id"])
    assert body["items"] == []
    assert body["total"] == 0


# ---------------------------------------------------------------- автосоздание

def test_post_device_with_standard_creates_signals(
        client, standard_with_signals, refs_set):
    d = _create_device(client, "D-1", standard_with_signals.id)
    body = _get_signals(client, d["id"])
    assert body["total"] == 2
    items = body["items"]
    assert {s["position"] for s in items} == {"AI1", "DI1"}
    for s in items:
        assert s["control_system_id"] is None
    ai1 = next(s for s in items if s["position"] == "AI1")
    assert ai1["electrical_implementation_id"] == refs_set["electrical-implementation"]
    assert ai1["setpoint_level_id"] == refs_set["setpoint-level"]
    assert ai1["setpoint_value"] == 50
    assert ai1["overrides"] == []
    di1 = next(s for s in items if s["position"] == "DI1")
    assert di1["electrical_implementation_id"] is None
    assert di1["setpoint_level_id"] is None
    assert di1["setpoint_value"] is None
    assert di1["overrides"] == []


def test_post_device_with_empty_standard_no_signals(client, empty_standard):
    d = _create_device(client, "D-1", empty_standard.id)
    body = _get_signals(client, d["id"])
    assert body["items"] == []
    assert body["total"] == 0


# ---------------------------------------------------------------- пересоздание

def test_put_draft_assigns_standard_creates_signals(
        client, standard_with_signals):
    d = _create_device(client, "D-1")
    r = client.put(f"/api/devices/{d['id']}",
                   json={"project_standard_id": standard_with_signals.id})
    assert r.status_code == 200
    body = _get_signals(client, d["id"])
    assert body["total"] == 2
    assert {s["position"] for s in body["items"]} == {"AI1", "DI1"}


def test_put_standard_to_empty_standard_deletes_signals(
        client, standard_with_signals, empty_standard):
    d = _create_device(client, "D-1", standard_with_signals.id)
    assert _get_signals(client, d["id"])["total"] == 2
    r = client.put(f"/api/devices/{d['id']}",
                   json={"project_standard_id": empty_standard.id})
    assert r.status_code == 200
    body = _get_signals(client, d["id"])
    assert body["items"] == []
    assert body["total"] == 0


def test_put_reset_to_null_deletes_signals(client, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    assert _get_signals(client, d["id"])["total"] == 2
    r = client.put(f"/api/devices/{d['id']}",
                   json={"project_standard_id": None})
    assert r.status_code == 200
    assert r.get_json()["project_standard_id"] is None
    body = _get_signals(client, d["id"])
    assert body["items"] == []
    assert body["total"] == 0


def test_put_change_standard_resets_control_system_and_overrides(
        client, session, refs_set, standard_with_signals):
    """Смена стандарта «с сигналами → с сигналами»:
    старые сигналы удалены, новые созданы по шаблону нового;
    control_system_id и переопределения сигналов сброшены (Q1)."""
    std2 = _make_standard_with_signals_2(session, refs_set)
    d = _create_device(client, "D-1", standard_with_signals.id)
    items = _get_signals(client, d["id"])["items"]
    old_ids = {s["position"]: s["id"] for s in items}
    ai1_id = old_ids["AI1"]

    override_elec_id = _create_new_elec_impl(client)
    r = client.put(f"/api/signals/{ai1_id}", json={
        "control_system_id": refs_set["control-system"],
        "electrical_implementation_id": override_elec_id,
        "setpoint_value": 99,
    })
    assert r.status_code == 200, r.get_data(as_text=True)
    s = _signal_by_position(client, d["id"], "AI1")
    assert s["control_system_id"] == refs_set["control-system"]
    assert "electrical_implementation_id" in s["overrides"]
    assert "setpoint_value" in s["overrides"]

    r = client.put(f"/api/devices/{d['id']}",
                   json={"project_standard_id": std2.id})
    assert r.status_code == 200

    body = _get_signals(client, d["id"])
    assert body["total"] == 2
    by_pos = {s["position"]: s for s in body["items"]}
    assert set(by_pos) == {"AI1", "DI1"}
    for pos in ("AI1", "DI1"):
        assert by_pos[pos]["id"] != old_ids[pos], (
            f"signal at {pos} was not recreated (same id {old_ids[pos]})"
        )
    new_ai1 = by_pos["AI1"]
    assert new_ai1["control_system_id"] is None
    assert new_ai1["overrides"] == []
    assert new_ai1["electrical_implementation_id"] == refs_set["electrical-implementation"]
    assert new_ai1["setpoint_level_id"] is None
    assert new_ai1["setpoint_value"] == 75


def test_put_noop_same_standard_id_preserves_signals(
        client, refs_set, standard_with_signals):
    """PUT с явной передачей того же project_standard_id — no-op для сигналов (Q2a)."""
    d = _create_device(client, "D-1", standard_with_signals.id)
    items = _get_signals(client, d["id"])["items"]
    old_ids = {s["position"]: s["id"] for s in items}
    ai1_id = old_ids["AI1"]
    client.put(f"/api/signals/{ai1_id}",
               json={"control_system_id": refs_set["control-system"]})

    r = client.put(f"/api/devices/{d['id']}",
                   json={"project_standard_id": standard_with_signals.id})
    assert r.status_code == 200

    items2 = _get_signals(client, d["id"])["items"]
    new_ids = {s["position"]: s["id"] for s in items2}
    assert new_ids == old_ids, "signals recreated on no-op PUT"
    ai1_new = next(s for s in items2 if s["position"] == "AI1")
    assert ai1_new["control_system_id"] == refs_set["control-system"]


def test_put_noop_only_tag_preserves_signals(
        client, refs_set, standard_with_signals):
    """PUT без project_standard_id — стандарт не меняется, сигналы не пересоздаются (Q2b)."""
    d = _create_device(client, "D-1", standard_with_signals.id)
    items = _get_signals(client, d["id"])["items"]
    old_ids = {s["position"]: s["id"] for s in items}
    ai1_id = old_ids["AI1"]
    client.put(f"/api/signals/{ai1_id}",
               json={"control_system_id": refs_set["control-system"]})

    r = client.put(f"/api/devices/{d['id']}", json={"tag": "D-updated"})
    assert r.status_code == 200
    assert r.get_json()["project_standard_id"] == standard_with_signals.id

    items2 = _get_signals(client, d["id"])["items"]
    new_ids = {s["position"]: s["id"] for s in items2}
    assert new_ids == old_ids
    ai1_new = next(s for s in items2 if s["position"] == "AI1")
    assert ai1_new["control_system_id"] == refs_set["control-system"]


# ---------------------------------------------------------------- GET сигналов

def test_get_device_signals_404(client):
    assert_404_json(client.get("/api/devices/999/signals"))


@pytest.mark.parametrize("did", ["0", "2147483648", "abc", "1.5", "-1", "%205"])
def test_get_device_signals_404_invalid_id(client, did):
    assert_404_json(client.get(f"/api/devices/{did}/signals"))


# ---------------------------------------------------------------- PUT сигнала: happy

def test_put_signal_control_system_set(client, refs_set, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    r = client.put(f"/api/signals/{ai1['id']}",
                   json={"control_system_id": refs_set["control-system"]})
    assert r.status_code == 200
    body = r.get_json()
    assert body["control_system_id"] == refs_set["control-system"]
    assert "control_system_id" not in body["overrides"]


def test_put_signal_control_system_reset(client, refs_set, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    client.put(f"/api/signals/{ai1['id']}",
               json={"control_system_id": refs_set["control-system"]})
    r = client.put(f"/api/signals/{ai1['id']}", json={"control_system_id": None})
    assert r.status_code == 200
    assert r.get_json()["control_system_id"] is None


def test_put_signal_electrical_override(client, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    new_elec = _create_new_elec_impl(client)
    r = client.put(f"/api/signals/{ai1['id']}",
                   json={"electrical_implementation_id": new_elec})
    assert r.status_code == 200
    body = r.get_json()
    assert body["electrical_implementation_id"] == new_elec
    assert "electrical_implementation_id" in body["overrides"]


def test_put_signal_electrical_reset(client, refs_set, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    new_elec = _create_new_elec_impl(client)
    client.put(f"/api/signals/{ai1['id']}",
               json={"electrical_implementation_id": new_elec})
    r = client.put(f"/api/signals/{ai1['id']}",
                   json={"electrical_implementation_id": None})
    assert r.status_code == 200
    body = r.get_json()
    assert body["electrical_implementation_id"] == refs_set["electrical-implementation"]
    assert "electrical_implementation_id" not in body["overrides"]


def test_put_signal_setpoint_value_override(client, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    r = client.put(f"/api/signals/{ai1['id']}", json={"setpoint_value": 99})
    assert r.status_code == 200
    body = r.get_json()
    assert body["setpoint_value"] == 99
    assert "setpoint_value" in body["overrides"]


def test_put_signal_setpoint_value_reset(client, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    client.put(f"/api/signals/{ai1['id']}", json={"setpoint_value": 99})
    r = client.put(f"/api/signals/{ai1['id']}", json={"setpoint_value": None})
    assert r.status_code == 200
    body = r.get_json()
    assert body["setpoint_value"] == 50
    assert "setpoint_value" not in body["overrides"]


def test_put_signal_setpoint_value_on_di1(client, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    di1 = _signal_by_position(client, d["id"], "DI1")
    r = client.put(f"/api/signals/{di1['id']}", json={"setpoint_value": 42})
    assert r.status_code == 200
    body = r.get_json()
    assert body["setpoint_value"] == 42
    assert "setpoint_value" in body["overrides"]


def test_put_signal_noop_updated_at(client, refs_set, standard_with_signals):
    """No-op PUT (то же значение) — updated_at меняется (Q3.1)."""
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    client.put(f"/api/signals/{ai1['id']}",
               json={"control_system_id": refs_set["control-system"]})
    before = _signal_by_position(client, d["id"], "AI1")
    r = client.put(f"/api/signals/{ai1['id']}",
                   json={"control_system_id": refs_set["control-system"]})
    assert r.status_code == 200
    after = _signal_by_position(client, d["id"], "AI1")
    assert after["updated_at"] != before["updated_at"]


def test_put_signal_null_electrical_when_no_override(client, standard_with_signals):
    """PUT null в поле без override — state не меняется, updated_at меняется (Q3.2)."""
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    assert "electrical_implementation_id" not in ai1["overrides"]
    r = client.put(f"/api/signals/{ai1['id']}",
                   json={"electrical_implementation_id": None})
    assert r.status_code == 200
    after = _signal_by_position(client, d["id"], "AI1")
    assert after["updated_at"] != ai1["updated_at"]
    assert "electrical_implementation_id" not in after["overrides"]


def test_put_signal_setpoint_value_equals_template(client, standard_with_signals):
    """PUT setpoint_value = значение шаблона → 200 (Q3.3, строгая часть)."""
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    r = client.put(f"/api/signals/{ai1['id']}", json={"setpoint_value": 50})
    assert r.status_code == 200
    assert r.get_json()["setpoint_value"] == 50


# ---------------------------------------------------------------- PUT сигнала: ошибки

def test_put_signal_position_unknown(client, standard_with_signals):
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}", json={"position": "AI2"})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["position"]


def test_put_signal_device_id_unknown(client, standard_with_signals):
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}", json={"device_id": 999})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["device_id"]


def test_put_signal_audit_unknown(client, standard_with_signals):
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}",
                   json={"created_by": "x", "updated_at": "y"})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["created_by", "updated_at"]


def test_put_signal_multiple_unknown_sorted(client, standard_with_signals):
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}",
                   json={"foo": 1, "bar": 2, "position": "AI2"})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["bar", "foo", "position"]


def test_put_signal_fk_control_system_not_found(client, standard_with_signals):
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}", json={"control_system_id": 99999})
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["field"] == "control_system_id"
    assert d["ref"] == "control-system"
    assert d["id"] == 99999


def test_put_signal_fk_electrical_not_found(client, standard_with_signals):
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}",
                   json={"electrical_implementation_id": 99999})
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["field"] == "electrical_implementation_id"
    assert d["ref"] == "electrical-implementation"
    assert d["id"] == 99999


def test_put_signal_fk_setpoint_level_not_found(client, standard_with_signals):
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}", json={"setpoint_level_id": 99999})
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["field"] == "setpoint_level_id"
    assert d["ref"] == "setpoint-level"
    assert d["id"] == 99999


def test_put_signal_fk_type(client, standard_with_signals):
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}", json={"control_system_id": "x"})
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["field"] == "control_system_id"
    assert "ref" not in d
    assert "id" not in d


def test_put_signal_fk_order(client, standard_with_signals):
    """Порядок FK-проверок: electrical_implementation_id → setpoint_level_id
    → setpoint_value → control_system_id (Q5)."""
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}", json={
        "electrical_implementation_id": 99999,
        "setpoint_level_id": 88888,
        "control_system_id": 77777,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "electrical_implementation_id"


@pytest.mark.parametrize("val", ["x", True])
def test_put_signal_setpoint_value_type(client, standard_with_signals, val):
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}", json={"setpoint_value": val})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "setpoint_value"


def test_put_signal_empty_body(client, standard_with_signals):
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}", json={})
    assert_400_no_details(r)


@pytest.mark.parametrize("put_kwargs", [
    {"data": "{bad", "content_type": "application/json"},
    {"data": "null", "content_type": "application/json"},
    {"data": "[1,2]", "content_type": "application/json"},
    {"data": '{"control_system_id": null}', "content_type": "text/plain"},
    {"data": '{"control_system_id": null}'},
])
def test_put_signal_body_not_json(client, standard_with_signals, put_kwargs):
    sid = _fresh_ai1(client, standard_with_signals)
    r = client.put(f"/api/signals/{sid}", **put_kwargs)
    assert_400_no_details(r)


def test_put_signal_404(client):
    assert_404_json(client.put("/api/signals/999",
                               json={"control_system_id": None}))


@pytest.mark.parametrize("sid", ["0", "2147483648", "abc", "1.5", "-1", "%205"])
def test_put_signal_404_invalid_id(client, sid):
    assert_404_json(client.put(f"/api/signals/{sid}",
                               json={"control_system_id": None}))


# ---------------------------------------------------------------- каскад

def test_delete_device_with_signals_cascades(client, standard_with_signals):
    """DELETE прибора с сигналами → 204; сигналы физически удалены (Q4)."""
    d = _create_device(client, "D-1", standard_with_signals.id)
    items = _get_signals(client, d["id"])["items"]
    signal_ids = [s["id"] for s in items]
    assert len(signal_ids) == 2

    assert client.delete(f"/api/devices/{d['id']}").status_code == 204

    for sid in signal_ids:
        assert_404_json(client.put(f"/api/signals/{sid}",
                                   json={"control_system_id": None}))
    assert_404_json(client.get(f"/api/devices/{d['id']}/signals"))


def test_delete_draft_device(client):
    d = _create_device(client, "D-1")
    assert client.delete(f"/api/devices/{d['id']}").status_code == 204


# ---------------------------------------------------------------- строгое: control_system_id не наследуется

def test_signal_control_system_not_in_overrides(
        client, refs_set, standard_with_signals):
    """control_system_id не наследуется → никогда не в overrides (§3)."""
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    assert "control_system_id" not in ai1["overrides"]
    client.put(f"/api/signals/{ai1['id']}",
               json={"control_system_id": refs_set["control-system"]})
    after = _signal_by_position(client, d["id"], "AI1")
    assert "control_system_id" not in after["overrides"]


# ---------------------------------------------------------------- характеризационные (7.2)

@pytest.mark.characterization
def test_signals_items_order_by_position(client, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    items = _get_signals(client, d["id"])["items"]
    positions = [s["position"] for s in items]
    assert positions == sorted(positions)


@pytest.mark.characterization
def test_signal_override_equal_template_in_overrides(
        client, refs_set, standard_with_signals):
    """Override = значение шаблона всё равно входит в overrides (§7.2 п.2)."""
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    r = client.put(f"/api/signals/{ai1['id']}", json={
        "electrical_implementation_id": refs_set["electrical-implementation"],
    })
    assert r.status_code == 200
    after = _signal_by_position(client, d["id"], "AI1")
    assert after["electrical_implementation_id"] == refs_set["electrical-implementation"]
    assert "electrical_implementation_id" in after["overrides"]


@pytest.mark.characterization
def test_put_signal_setpoint_value_equals_template_in_overrides(
        client, standard_with_signals):
    """PUT setpoint_value = значение шаблона → поле в overrides (Q3.3, характеризационно)."""
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    client.put(f"/api/signals/{ai1['id']}", json={"setpoint_value": 50})
    after = _signal_by_position(client, d["id"], "AI1")
    assert "setpoint_value" in after["overrides"]


@pytest.mark.characterization
def test_signal_setpoint_value_json_number(client, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    ai1 = _signal_by_position(client, d["id"], "AI1")
    assert isinstance(ai1["setpoint_value"], (int, float))
    assert not isinstance(ai1["setpoint_value"], bool)
    assert ai1["setpoint_value"] == 50


@pytest.mark.characterization
def test_signal_created_by_system(client, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    for s in _get_signals(client, d["id"])["items"]:
        assert s["created_by"] == "system"
        assert s["updated_by"] == "system"
        _assert_iso_utc(s["created_at"])
        _assert_iso_utc(s["updated_at"])


@pytest.mark.characterization
def test_signal_created_at_eq_updated_at(client, standard_with_signals):
    d = _create_device(client, "D-1", standard_with_signals.id)
    for s in _get_signals(client, d["id"])["items"]:
        assert s["created_at"] == s["updated_at"]
        