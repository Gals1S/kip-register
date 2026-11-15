"""Black-box тесты /api/devices: формат ошибок (CORE-TASK-005) + наследование + регрессия.

Независимый тестировщик. Код реализации не используется.
Фикстуры: client, session, refs_set (dict[str,int]), standard, empty_standard.
standard зависит от refs_set: standard.ip_rating_id == refs_set["ip-rating"] и т.д.
empty_standard: 9 наследуемых полей = None.
"""
from datetime import datetime

import pytest

INHERITED_FIELDS = [
    "ip_rating_id", "ex_marking_id", "climate_rating_id",
    "wetted_material_id", "body_material_id",
    "process_connection_type_id", "process_connection_size",
    "cable_entry_type_id", "cable_entry_count",
]

LEVEL3_FIELDS = [
    "range_min", "range_max", "range_unit_id", "process_medium",
    "design_pressure", "design_temperature", "operating_pressure",
    "operating_temperature", "process_range", "purchase_status_id",
    "purchase_basis", "room_id", "mounting_type_id", "mounting_drawing_ref",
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


def _create_device(client, tag, standard_id, **extra):
    payload = {"tag": tag, "project_standard_id": standard_id, **extra}
    r = client.post("/api/devices", json=payload)
    assert r.status_code == 201, r.get_data(as_text=True)
    return r.get_json()


def _assert_iso_utc(value):
    assert isinstance(value, str), value
    assert "T" in value, value
    assert value.endswith("+00:00"), value
    datetime.fromisoformat(value)


# ---------------------------------------------------------------- CRUD happy path

def test_devices_create_minimal(client, standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id,
    })
    assert r.status_code == 201
    body = r.get_json()
    assert body["tag"] == "PT-1"
    assert body["project_standard_id"] == standard.id
    for f in INHERITED_FIELDS:
        assert body[f] == getattr(standard, f), f
    assert body["overrides"] == []


def test_devices_get_one(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    body = client.get(f"/api/devices/{dev['id']}").get_json()
    assert body["id"] == dev["id"]
    assert body["tag"] == "PT-1"


def test_devices_list_items_full_object(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    item = client.get("/api/devices").get_json()["items"][0]
    assert set(item.keys()) == set(dev.keys())


def test_devices_put_created_unchanged_updated_changed(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    r = client.put(f"/api/devices/{dev['id']}", json={"tag": "PT-2"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["tag"] == "PT-2"
    assert body["created_at"] == dev["created_at"]
    assert body["created_by"] == dev["created_by"]
    assert body["updated_at"] != dev["updated_at"]


def test_devices_put_noop_changes_updated_at(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    r = client.put(f"/api/devices/{dev['id']}", json={"tag": "PT-1"})
    assert r.status_code == 200
    assert r.get_json()["updated_at"] != dev["updated_at"]


def test_devices_delete(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    r = client.delete(f"/api/devices/{dev['id']}")
    assert r.status_code == 204
    assert client.get(f"/api/devices/{dev['id']}").status_code == 404
    assert client.delete(f"/api/devices/{dev['id']}").status_code == 404


# ---------------------------------------------------------------- pagination

def test_devices_list_pagination(client, standard):
    for i in range(3):
        _create_device(client, f"PT-{i}", standard.id)
    body = client.get("/api/devices?limit=0").get_json()
    assert body["items"] == []
    assert body["total"] == 3
    r = client.get("/api/devices?limit=10000")
    assert r.status_code == 200
    assert len(r.get_json()["items"]) == 3
    r = client.get("/api/devices?limit=10001")
    assert_4xx(r, 400)
    assert r.get_json()["details"]["field"] == "limit"
    body = client.get("/api/devices?offset=10").get_json()
    assert body["items"] == []
    assert body["total"] == 3
    r = client.get("/api/devices?limit=-1")
    assert_4xx(r, 400)
    assert r.get_json()["details"]["field"] == "limit"
    r = client.get("/api/devices?offset=-1")
    assert_4xx(r, 400)
    assert r.get_json()["details"]["field"] == "offset"


def test_devices_empty_list(client):
    body = client.get("/api/devices").get_json()
    assert body["items"] == []
    assert body["total"] == 0


def test_devices_total_independent_of_limit(client, standard):
    for i in range(3):
        _create_device(client, f"PT-{i}", standard.id)
    body = client.get("/api/devices?limit=1").get_json()
    assert len(body["items"]) == 1
    assert body["total"] == 3


# ---------------------------------------------------------------- 404 / overflow

def test_devices_404(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    assert_404_json(client.get("/api/devices/999"))
    assert_404_json(client.put("/api/devices/999", json={"tag": "X"}))
    assert_404_json(client.delete("/api/devices/999"))


@pytest.mark.parametrize("path", [
    "/api/devices/0",
    "/api/devices/2147483648",
    "/api/devices/abc",
    "/api/devices/1.5",
    "/api/devices/-1",
    "/api/devices/%205",
])
def test_devices_404_invalid_id(client, path):
    assert_404_json(client.get(path))


# ---------------------------------------------------------------- inheritance

def test_devices_inherit_empty_standard(client, empty_standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": empty_standard.id,
    })
    assert r.status_code == 201
    body = r.get_json()
    for f in INHERITED_FIELDS:
        assert body[f] is None, f
    assert body["overrides"] == []


def test_devices_override(client, standard):
    other_ip = client.post("/api/refs/ip-rating", json={"code": "IP68"}).get_json()["id"]
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id, "ip_rating_id": other_ip,
    })
    assert r.status_code == 201
    body = r.get_json()
    assert body["ip_rating_id"] == other_ip
    assert "ip_rating_id" in body["overrides"]
    # other inherited from standard
    assert body["ex_marking_id"] == standard.ex_marking_id
    assert "ex_marking_id" not in body["overrides"]


def test_devices_reset_override(client, standard):
    other_ip = client.post("/api/refs/ip-rating", json={"code": "IP68"}).get_json()["id"]
    dev = _create_device(client, "PT-1", standard.id, ip_rating_id=other_ip)
    r = client.put(f"/api/devices/{dev['id']}", json={"ip_rating_id": None})
    assert r.status_code == 200
    body = r.get_json()
    assert body["ip_rating_id"] == standard.ip_rating_id
    assert "ip_rating_id" not in body["overrides"]


def test_devices_change_standard(client, standard, empty_standard):
    other_ip = client.post("/api/refs/ip-rating", json={"code": "IP68"}).get_json()["id"]
    dev = _create_device(client, "PT-1", standard.id, ip_rating_id=other_ip)
    r = client.put(f"/api/devices/{dev['id']}", json={"project_standard_id": empty_standard.id})
    assert r.status_code == 200
    body = r.get_json()
    assert body["project_standard_id"] == empty_standard.id
    assert body["ip_rating_id"] == other_ip
    assert "ip_rating_id" in body["overrides"]
    assert body["ex_marking_id"] is None
    assert "ex_marking_id" not in body["overrides"]


def test_devices_level3_not_in_overrides(client, standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id,
        "range_min": 1.0, "range_max": 10.0, "process_medium": "газ",
    })
    assert r.status_code == 201
    body = r.get_json()
    for f in LEVEL3_FIELDS:
        assert f not in body["overrides"], f


# ---------------------------------------------------------------- CHECK range_error

def test_devices_range_error_post(client, standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id,
        "range_min": 5, "range_max": 4,
    })
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["code"] == "range_error"
    assert isinstance(d["message"], str) and d["message"]
    assert "constraint" not in d


def test_devices_range_one_side_null_ok(client, standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id, "range_min": 5,
    })
    assert r.status_code == 201
    assert r.get_json()["range_max"] is None


def test_devices_range_error_put_min(client, standard):
    dev = _create_device(client, "PT-1", standard.id, range_min=1, range_max=4)
    r = client.put(f"/api/devices/{dev['id']}", json={"range_min": 5})
    body = assert_4xx(r, 400)
    assert body["details"]["code"] == "range_error"


def test_devices_range_error_put_max(client, standard):
    dev = _create_device(client, "PT-1", standard.id, range_min=5, range_max=10)
    r = client.put(f"/api/devices/{dev['id']}", json={"range_max": 3})
    body = assert_4xx(r, 400)
    assert body["details"]["code"] == "range_error"


# ---------------------------------------------------------------- UNIQUE tag

def test_devices_unique_tag_global(client, standard, empty_standard):
    _create_device(client, "PT-1", standard.id)
    r = client.post("/api/devices", json={"tag": "PT-1", "project_standard_id": empty_standard.id})
    body = assert_4xx(r, 409)
    assert body["details"]["unique"] == ["tag"]
    assert body["details"]["values"] == {"tag": "PT-1"}


def test_devices_unique_tag_put(client, standard):
    d1 = _create_device(client, "PT-1", standard.id)
    _create_device(client, "PT-2", standard.id)
    r = client.put(f"/api/devices/{d1['id']}", json={"tag": "PT-2"})
    body = assert_4xx(r, 409)
    assert body["details"]["unique"] == ["tag"]
    assert body["details"]["values"] == {"tag": "PT-2"}
    # PUT to own -> 200
    r = client.put(f"/api/devices/{d1['id']}", json={"tag": "PT-1"})
    assert r.status_code == 200


def test_devices_unique_tag_released(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    assert client.delete(f"/api/devices/{dev['id']}").status_code == 204
    r = client.post("/api/devices", json={"tag": "PT-1", "project_standard_id": standard.id})
    assert r.status_code == 201


def test_devices_unique_strip(client, standard, empty_standard):
    _create_device(client, "PT-1", standard.id)
    r = client.post("/api/devices", json={"tag": "  PT-1  ", "project_standard_id": empty_standard.id})
    body = assert_4xx(r, 409)
    assert body["details"]["values"]["tag"] == "PT-1"


# ---------------------------------------------------------------- FK

def test_devices_fk_project_standard(client):
    r = client.post("/api/devices", json={"tag": "PT-1", "project_standard_id": 999})
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["field"] == "project_standard_id"
    assert d["ref"] == "project-standard"
    assert d["id"] == 999


def test_devices_fk_ip_rating(client, standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id, "ip_rating_id": 999,
    })
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["field"] == "ip_rating_id"
    assert d["ref"] == "ip-rating"
    assert d["id"] == 999


def test_devices_fk_type_error(client, standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id, "ip_rating_id": "x",
    })
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["field"] == "ip_rating_id"
    assert "ref" not in d
    assert "id" not in d


def test_devices_fk_change_standard_not_found(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    r = client.put(f"/api/devices/{dev['id']}", json={"project_standard_id": 999})
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["field"] == "project_standard_id"
    assert d["ref"] == "project-standard"
    assert d["id"] == 999


def test_devices_order_fk_checks(client):
    # project_standard_id (#2) before ip_rating_id (#3)
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": 999, "ip_rating_id": 999,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "project_standard_id"


# ---------------------------------------------------------------- missing / null / type

def test_devices_missing_both(client):
    r = client.post("/api/devices", json={})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "tag"


def test_devices_missing_project_standard(client):
    r = client.post("/api/devices", json={"tag": "PT-1"})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "project_standard_id"


def test_devices_null_tag(client, standard):
    r = client.post("/api/devices", json={"tag": None, "project_standard_id": standard.id})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "tag"


def test_devices_null_project_standard(client):
    r = client.post("/api/devices", json={"tag": "PT-1", "project_standard_id": None})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "project_standard_id"


def test_devices_null_tag_vs_missing_ps(client):
    # single pass by field order: tag (#1) null checked before missing ps (#2)
    r = client.post("/api/devices", json={"tag": None})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "tag"


def test_devices_type_error_vs_null(client):
    # tag (#1) type error before project_standard_id (#2) null
    r = client.post("/api/devices", json={"tag": 123, "project_standard_id": None})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "tag"


@pytest.mark.parametrize("tag", [123, True, "", "  ", "x" * 101])
def test_devices_tag_invalid(client, standard, tag):
    r = client.post("/api/devices", json={"tag": tag, "project_standard_id": standard.id})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "tag"


@pytest.mark.parametrize("val", ["x", True, 1.5])
def test_devices_cable_entry_count_type(client, standard, val):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id, "cable_entry_count": val,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "cable_entry_count"


def test_devices_numeric_bool_rejected(client, standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id, "range_min": True,
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "range_min"


# ---------------------------------------------------------------- unknown fields

def test_devices_unknown_fields(client, standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id,
        "foo": 1, "bar": 2, "created_by": "x",
    })
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["bar", "created_by", "foo"]


def test_devices_put_empty(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    r = client.put(f"/api/devices/{dev['id']}", json={})
    assert_400_no_details(r)


def test_devices_put_all_unknown(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    r = client.put(f"/api/devices/{dev['id']}", json={"foo": 1})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["foo"]


def test_devices_put_audit_field(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    r = client.put(f"/api/devices/{dev['id']}", json={"created_by": "x"})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["created_by"]


def test_devices_put_unknown_and_known(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    r = client.put(f"/api/devices/{dev['id']}", json={"tag": "PT-2", "foo": 1})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["foo"]


# ---------------------------------------------------------------- numeric / strip

def test_devices_decimal_json_number(client, standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id, "range_min": 1.6,
    })
    assert r.status_code == 201
    body = r.get_json()
    assert isinstance(body["range_min"], (int, float)) and not isinstance(body["range_min"], str)
    assert body["range_min"] == 1.6


def test_devices_strip_tag(client, standard):
    r = client.post("/api/devices", json={"tag": "  PT-1  ", "project_standard_id": standard.id})
    assert r.status_code == 201
    assert r.get_json()["tag"] == "PT-1"


def test_devices_strip_pcs(client, standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id,
        "process_connection_size": "  DN50  ",
    })
    assert r.status_code == 201
    body = r.get_json()
    assert body["process_connection_size"] == "DN50"
    assert "process_connection_size" in body["overrides"]


def test_devices_pcs_empty_override_rejected(client, standard):
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id,
        "process_connection_size": "   ",
    })
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "process_connection_size"


# ---------------------------------------------------------------- body not JSON

@pytest.mark.parametrize("post_kwargs", [
    {"data": "{bad", "content_type": "application/json"},
    {"data": "null", "content_type": "application/json"},
    {"data": "[1,2]", "content_type": "application/json"},
    {"data": '{"tag": "X"}', "content_type": "text/plain"},
    {"data": '{"tag": "X"}'},
])
def test_devices_body_not_json(client, post_kwargs):
    r = client.post("/api/devices", **post_kwargs)
    assert_400_no_details(r)


# ---------------------------------------------------------------- audit

def test_devices_audit_strict(client, standard):
    r = client.post("/api/devices", json={"tag": "PT-1", "project_standard_id": standard.id})
    body = r.get_json()
    assert isinstance(body["created_by"], str)
    assert isinstance(body["updated_by"], str)
    _assert_iso_utc(body["created_at"])
    _assert_iso_utc(body["updated_at"])


# ---------------------------------------------------------------- characterization (9.2)

@pytest.mark.characterization
def test_devices_created_by_system(client, standard):
    r = client.post("/api/devices", json={"tag": "PT-1", "project_standard_id": standard.id})
    body = r.get_json()
    assert body["created_by"] == "system"
    assert body["updated_by"] == "system"


@pytest.mark.characterization
def test_devices_created_at_eq_updated_at(client, standard):
    r = client.post("/api/devices", json={"tag": "PT-1", "project_standard_id": standard.id})
    body = r.get_json()
    assert body["created_at"] == body["updated_at"]


@pytest.mark.characterization
def test_devices_override_equal_standard(client, standard):
    # override = same value as standard -> still in overrides (9.2 p.3)
    r = client.post("/api/devices", json={
        "tag": "PT-1", "project_standard_id": standard.id,
        "ip_rating_id": standard.ip_rating_id,
    })
    assert r.status_code == 201
    body = r.get_json()
    assert body["ip_rating_id"] == standard.ip_rating_id
    assert "ip_rating_id" in body["overrides"]


@pytest.mark.characterization
def test_devices_order_items(client, standard):
    for i in range(3):
        _create_device(client, f"PT-{i}", standard.id)
    ids = [item["id"] for item in client.get("/api/devices").get_json()["items"]]
    assert ids == sorted(ids)


@pytest.mark.characterization
@pytest.mark.parametrize("limit,expected", [
    ("+5", 200), (" 5 ", 200), ("05", 200), ("1_000", 200),
    ("1.5", 400), ("1e3", 400), ("", 400), ("true", 400),
])
def test_devices_limit_parsing(client, limit, expected):
    r = client.get("/api/devices", query_string={"limit": limit})
    assert r.status_code == expected, f"limit={limit!r}: {r.get_data(as_text=True)}"


@pytest.mark.characterization
def test_devices_delete_body_ignored(client, standard):
    dev = _create_device(client, "PT-1", standard.id)
    r = client.delete(f"/api/devices/{dev['id']}", json={"foo": 1})
    assert r.status_code == 204


@pytest.mark.characterization
def test_devices_unknown_query_ignored(client, standard):
    _create_device(client, "PT-1", standard.id)
    r = client.get("/api/devices?tag=foo&bar=1")
    assert r.status_code == 200
    assert r.get_json()["total"] == 1


@pytest.mark.characterization
def test_devices_default_no_limit(client, standard):
    for i in range(3):
        _create_device(client, f"PT-{i}", standard.id)
    body = client.get("/api/devices").get_json()
    assert len(body["items"]) == 3
    assert body["total"] == 3