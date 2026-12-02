"""Black-box тесты API приборов: CORE-TASK-009 / CORE-ADR-014.
Независимый тестировщик. Код реализации не используется.
Фикстуры: client, session, project, model, model_with_signals, refs_set.
"""
from datetime import datetime

import pytest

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

def _create_device(client, project_id: int, tag: str, model_id: int | None = None, **extra) -> dict:
    payload = {"project_id": project_id, "tag": tag, **extra}
    if model_id is not None:
        payload["ref_device_model_id"] = model_id
    r = client.post("/api/devices", json=payload)
    assert r.status_code == 201, r.get_data(as_text=True)
    return r.get_json()

def _assert_iso_utc(value):
    assert isinstance(value, str), value
    assert "T" in value, value
    assert value.endswith("+00:00"), value
    datetime.fromisoformat(value)

# ---------------------------------------------------------------- CRUD happy path

def test_devices_create_minimal(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    assert d["id"] >= 1
    assert d["tag"] == "PT-1"
    assert d["project_id"] == project.id
    assert d["ref_device_model_id"] == model
    assert d["created_by"] == "system"
    assert d["updated_by"] == "system"
    _assert_iso_utc(d["created_at"])
    _assert_iso_utc(d["updated_at"])

def test_devices_get_one(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    r = client.get(f"/api/devices/{d['id']}")
    assert r.status_code == 200
    body = r.get_json()
    assert body["id"] == d["id"]
    assert body["tag"] == "PT-1"

def test_devices_list_items_full_object(client, project, model):
    _create_device(client, project.id, "PT-1", model)
    r = client.get("/api/devices")
    assert r.status_code == 200
    body = r.get_json()
    assert body["total"] == 1
    assert len(body["items"]) == 1
    item = body["items"][0]
    assert "tag" in item
    assert "project_id" in item
    assert "overrides" in item

def test_devices_put_created_unchanged_updated_changed(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    r = client.put(f"/api/devices/{d['id']}", json={"process_medium": "вода"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["process_medium"] == "вода"
    assert body["created_at"] == d["created_at"]
    assert body["created_by"] == d["created_by"]
    assert body["updated_at"] != d["updated_at"]

def test_devices_put_noop_changes_updated_at(client, project, model):
    d = _create_device(client, project.id, "PT-1", model, process_medium="вода")
    r = client.put(f"/api/devices/{d['id']}", json={"process_medium": "вода"})
    assert r.status_code == 200
    assert r.get_json()["updated_at"] != d["updated_at"]

def test_devices_delete(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    r = client.delete(f"/api/devices/{d['id']}")
    assert r.status_code == 204
    assert r.get_data() == b""
    assert_404_json(client.get(f"/api/devices/{d['id']}"))
    assert_404_json(client.delete(f"/api/devices/{d['id']}"))

def test_devices_list_pagination(client, project, model):
    for i in range(3):
        _create_device(client, project.id, f"PT-{i}", model)
    body = client.get("/api/devices?limit=1&offset=1").get_json()
    assert len(body["items"]) == 1
    assert body["total"] == 3

def test_devices_total_independent_of_limit(client, project, model):
    for i in range(3):
        _create_device(client, project.id, f"PT-{i}", model)
    body = client.get("/api/devices?limit=0").get_json()
    assert body["items"] == []
    assert body["total"] == 3

def test_devices_404(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    client.delete(f"/api/devices/{d['id']}")
    assert_404_json(client.get(f"/api/devices/{d['id']}"))
    assert_404_json(client.put(f"/api/devices/{d['id']}", json={"tag": "X"}))
    assert_404_json(client.delete(f"/api/devices/{d['id']}"))

# ---------------------------------------------------------------- inheritance & overrides

def test_devices_inherit_empty_model(client, project, empty_model):
    d = _create_device(client, project.id, "PT-1", empty_model)
    assert d["ip_rating_id"] is None
    assert d["ex_marking_id"] is None
    assert d["overrides"] == []

def test_devices_override(client, project, model, refs_set):
    d = _create_device(client, project.id, "PT-1", model, ip_rating_id=refs_set["ip-rating"])
    assert d["ip_rating_id"] == refs_set["ip-rating"]
    assert "ip_rating_id" in d["overrides"]
    assert "ex_marking_id" not in d["overrides"]

def test_devices_reset_override(client, project, model, refs_set):
    d = _create_device(client, project.id, "PT-1", model,
                       ip_rating_id=refs_set["ip-rating"])
    assert "ip_rating_id" in d["overrides"]
    r = client.put(f"/api/devices/{d['id']}", json={"ip_rating_id": None})
    assert r.status_code == 200
    body = r.get_json()
    # После сброса — эффективное значение из модели (fixture model заполнена)
    assert body["ip_rating_id"] == refs_set["ip-rating"]
    assert "ip_rating_id" not in body["overrides"]

def test_devices_level3_not_in_overrides(client, project, model):
    d = _create_device(client, project.id, "PT-1", model, process_medium="вода")
    assert d["process_medium"] == "вода"
    assert "process_medium" not in d["overrides"]
    r = client.put(f"/api/devices/{d['id']}", json={"process_medium": None})
    assert r.status_code == 200
    assert r.get_json()["process_medium"] is None
    assert "process_medium" not in r.get_json()["overrides"]

# ---------------------------------------------------------------- ranges

def test_devices_range_error_post(client, project, model):
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1", "ref_device_model_id": model,
        "range_min": 100, "range_max": 0,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["code"] == "range_error"

def test_devices_range_one_side_null_ok(client, project, model):
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1", "ref_device_model_id": model,
        "range_max": 100,
    })
    assert r.status_code == 201

def test_devices_range_error_put_min(client, project, model):
    d = _create_device(client, project.id, "PT-1", model, range_min=0, range_max=4)
    r = client.put(f"/api/devices/{d['id']}", json={"range_min": 5})
    body = assert_4xx(r, 400)
    assert body["details"]["code"] == "range_error"

def test_devices_range_error_put_max(client, project, model):
    d = _create_device(client, project.id, "PT-1", model, range_min=5, range_max=10)
    r = client.put(f"/api/devices/{d['id']}", json={"range_max": 3})
    body = assert_4xx(r, 400)
    assert body["details"]["code"] == "range_error"

# ---------------------------------------------------------------- unique tag

def test_devices_unique_tag_global(client, project, model):
    _create_device(client, project.id, "PT-1", model)
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1", "ref_device_model_id": model,
    })
    body = assert_4xx(r, 409)
    assert body["details"]["unique"] == ["project_id", "tag"]
    assert body["details"]["values"]["tag"] == "PT-1"

def test_devices_unique_tag_put(client, project, model):
    d1 = _create_device(client, project.id, "PT-1", model)
    _create_device(client, project.id, "PT-2", model)
    r = client.put(f"/api/devices/{d1['id']}", json={"tag": "PT-2"})
    assert_4xx(r, 409)

def test_devices_unique_tag_released(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    client.delete(f"/api/devices/{d['id']}")
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1", "ref_device_model_id": model,
    })
    assert r.status_code == 201

def test_devices_unique_strip(client, project, model):
    _create_device(client, project.id, "PT-1", model)
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "  PT-1  ", "ref_device_model_id": model,
    })
    body = assert_4xx(r, 409)
    assert body["details"]["values"]["tag"] == "PT-1"
    
    d2 = _create_device(client, project.id, "PT-2", model)
    r2 = client.put(f"/api/devices/{d2['id']}", json={"tag": "  PT-2  "})
    assert r2.status_code == 200

# ---------------------------------------------------------------- FK checks

def test_devices_fk_ip_rating(client, project, model):
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1", "ref_device_model_id": model, "ip_rating_id": 999,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "ip_rating_id"
    assert body["details"]["ref"] == "ip-rating"
    assert body["details"]["id"] == 999

def test_devices_fk_type_error(client, project, model):
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1", "ref_device_model_id": model, "ip_rating_id": "x",
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "ip_rating_id"
    assert "ref" not in body["details"]

def test_devices_fk_model_not_found(client, project):
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1", "ref_device_model_id": 999,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "ref_device_model_id"
    assert body["details"]["ref"] == "device-model"
    assert body["details"]["id"] == 999

# ---------------------------------------------------------------- draft (no model)

@pytest.mark.parametrize("extra", [{}, {"ref_device_model_id": None}])
def test_devices_draft_creation(client, project, extra):
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1", **extra,
    })
    assert r.status_code == 201, r.get_data(as_text=True)
    body = r.get_json()
    assert body["ref_device_model_id"] is None
    assert body["overrides"] == []

# ---------------------------------------------------------------- required / order

def test_devices_missing_both(client):
    """Порядок полей контракта: project_id (#1) раньше tag (#2)."""
    r = client.post("/api/devices", json={})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "project_id"

def test_devices_missing_tag(client, project):
    r = client.post("/api/devices", json={"project_id": project.id})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "tag"

def test_devices_null_tag(client, project):
    r = client.post("/api/devices", json={"project_id": project.id, "tag": None})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "tag"

def test_devices_null_tag_vs_missing_model(client, project):
    """Единый проход: tag (#2) null раньше, чем model (#3)."""
    r = client.post("/api/devices", json={"project_id": project.id, "tag": None})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "tag"

def test_devices_type_error_vs_null(client, project):
    """tag (#2) type error раньше, чем ref_device_model_id (#3) null."""
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": 123, "ref_device_model_id": None,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "tag"

def test_devices_order_fk_checks(client, project):
    """ref_device_model_id (#3) раньше ip_rating_id (#4)."""
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1",
        "ref_device_model_id": 999, "ip_rating_id": 999,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "ref_device_model_id"

def test_devices_project_not_found(client):
    r = client.post("/api/devices", json={"project_id": 999, "tag": "PT-1"})
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["field"] == "project_id"
    assert d["ref"] == "project"
    assert d["id"] == 999

# ---------------------------------------------------------------- types

@pytest.mark.parametrize("tag", [123, True, "", "  ", "x" * 51])
def test_devices_tag_invalid(client, project, model, tag):
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": tag, "ref_device_model_id": model,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "tag"

@pytest.mark.parametrize("val", ["x", True, 1.5])
def test_devices_cable_entry_count_type(client, project, model, val):
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1",
        "ref_device_model_id": model, "cable_entry_count": val,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "cable_entry_count"

def test_devices_numeric_bool_rejected(client, project, model):
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1",
        "ref_device_model_id": model, "range_min": True,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "range_min"

# ---------------------------------------------------------------- unknown fields

def test_devices_unknown_fields(client, project, model):
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1",
        "ref_device_model_id": model, "foo": 1, "bar": 2,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["bar", "foo"]

def test_devices_put_empty(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    r = client.put(f"/api/devices/{d['id']}", json={})
    assert_400_no_details(r)

def test_devices_put_all_unknown(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    r = client.put(f"/api/devices/{d['id']}", json={"foo": 1})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["foo"]

def test_devices_put_audit_field(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    r = client.put(f"/api/devices/{d['id']}", json={"created_by": "x"})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["created_by"]

def test_devices_put_unknown_and_known(client, project, model):
    """Неизвестные поля проверяются раньше «пустого набора» и валидации."""
    d = _create_device(client, project.id, "PT-1", model)
    r = client.put(f"/api/devices/{d['id']}", json={"foo": 1, "tag": "X"})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["foo"]

# ---------------------------------------------------------------- body not JSON

@pytest.mark.parametrize("post_kwargs", [
    {"data": "{bad", "content_type": "application/json"},
    {"data": "null", "content_type": "application/json"},
    {"data": "[1,2]", "content_type": "application/json"},
    {"data": '{"project_id": 1, "tag": "X"}', "content_type": "text/plain"},
    {"data": '{"project_id": 1, "tag": "X"}'},
])
def test_devices_body_not_json(client, post_kwargs):
    r = client.post("/api/devices", **post_kwargs)
    assert_400_no_details(r)

# ---------------------------------------------------------------- 404 invalid id

@pytest.mark.parametrize("did", ["0", "2147483648", "abc", "1.5", "-1", "%205"])
def test_devices_404_invalid_id(client, did):
    assert_404_json(client.get(f"/api/devices/{did}"))

# ---------------------------------------------------------------- strip & numeric

def test_devices_decimal_json_number(client, project, model):
    d = _create_device(client, project.id, "PT-1", model, range_min=1.6)
    assert isinstance(d["range_min"], (int, float))
    assert not isinstance(d["range_min"], bool)
    assert d["range_min"] == 1.6

def test_devices_strip_tag(client, project, model):
    d = _create_device(client, project.id, "  PT-1  ", model)
    assert d["tag"] == "PT-1"

def test_devices_strip_pcs(client, project, model):
    d = _create_device(client, project.id, "PT-1", model,
                       process_connection_size="  DN50  ")
    assert d["process_connection_size"] == "DN50"
    assert "process_connection_size" in d["overrides"]

def test_devices_pcs_empty_override_rejected(client, project, model):
    r = client.post("/api/devices", json={
        "project_id": project.id, "tag": "PT-1",
        "ref_device_model_id": model, "process_connection_size": "   ",
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "process_connection_size"

# ---------------------------------------------------------------- audit

def test_devices_audit_strict(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    assert isinstance(d["created_by"], str) and d["created_by"]
    assert isinstance(d["updated_by"], str) and d["updated_by"]
    _assert_iso_utc(d["created_at"])
    _assert_iso_utc(d["updated_at"])

# ---------------------------------------------------------------- characterization

@pytest.mark.characterization
def test_devices_created_by_system(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    assert d["created_by"] == "system"
    assert d["updated_by"] == "system"

@pytest.mark.characterization
def test_devices_created_at_eq_updated_at(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    assert d["created_at"] == d["updated_at"]

@pytest.mark.characterization
def test_devices_override_equal_model(client, project, model, refs_set):
    """Override, равный значению модели, всё равно входит в overrides."""
    d = _create_device(client, project.id, "PT-1", model,
                       ip_rating_id=refs_set["ip-rating"])
    assert d["ip_rating_id"] == refs_set["ip-rating"]
    assert "ip_rating_id" in d["overrides"]

@pytest.mark.characterization
def test_devices_order_items(client, project, model):
    for i in range(3):
        _create_device(client, project.id, f"PT-{i}", model)
    items = client.get("/api/devices").get_json()["items"]
    ids = [i["id"] for i in items]
    assert ids == sorted(ids)

@pytest.mark.characterization
def test_devices_delete_body_ignored(client, project, model):
    d = _create_device(client, project.id, "PT-1", model)
    r = client.delete(f"/api/devices/{d['id']}", json={"foo": 1})
    assert r.status_code == 204

@pytest.mark.characterization
def test_devices_unknown_query_ignored(client, project, model):
    _create_device(client, project.id, "PT-1", model)
    r = client.get("/api/devices?tag=foo&bar=1")
    assert r.status_code == 200
    assert r.get_json()["total"] == 1

@pytest.mark.characterization
def test_devices_default_no_limit(client, project, model):
    for i in range(3):
        _create_device(client, project.id, f"PT-{i}", model)
    body = client.get("/api/devices").get_json()
    assert len(body["items"]) == 3
    assert body["total"] == 3