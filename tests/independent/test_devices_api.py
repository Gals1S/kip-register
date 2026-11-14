"""
Black-box tests for Register Devices API.

Contract: docs/api/REG-CONTRACT-devices.md
Task:     REG-TASK-TEST-002-devices-crud.md
Commit:   1c80a6b

Run:
    pytest tests/independent/test_devices_api.py -q
Only strict (skip characterization):
    pytest tests/independent/test_devices_api.py -q -m "not characterization"
Only characterization:
    pytest tests/independent/test_devices_api.py -q -m characterization

Strict test failure  -> finding (contract violated).
Characterization failure -> behavior changed; not a finding by itself.
"""
from datetime import datetime

import pytest


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

INHERITED = [
    "ip_rating_id",
    "ex_marking_id",
    "climate_rating_id",
    "wetted_material_id",
    "body_material_id",
    "process_connection_type_id",
    "process_connection_size",
    "cable_entry_type_id",
    "cable_entry_count",
]

AUDIT = ["created_by", "created_at", "updated_by", "updated_at"]

NUMERIC_FIELDS = [
    "range_min",
    "range_max",
    "design_pressure",
    "design_temperature",
    "operating_pressure",
    "operating_temperature",
]

BAD_INTEGERS = ["10.0", "abc", "true", "", "-1"]
GOOD_LIMIT_FORMS = ["10", " 10 ", "+10", "1_000"]

CHAR = pytest.mark.characterization


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ov(device):
    return set(device.get("overrides") or [])


def _create(client, *, standard_id, tag="PT-1", **extra):
    payload = {"tag": tag, "project_standard_id": standard_id, **extra}
    return client.post("/api/devices", json=payload)


def _create_ok(client, *, standard_id, tag="PT-1", **extra):
    r = _create(client, standard_id=standard_id, tag=tag, **extra)
    assert r.status_code == 201, r.get_data(as_text=True)
    return r.get_json()


def _error(r, code, **details_check):
    assert r.status_code == code, f"expected {code}, got {r.status_code}: {r.get_data(as_text=True)}"
    body = r.get_json()
    assert isinstance(body, dict) and "error" in body, body
    if details_check:
        d = body.get("details") or {}
        for k, v in details_check.items():
            assert k in d, f"details missing {k!r}: {d!r}"
            assert d[k] == v, f"details[{k!r}]={v!r}, got {d[k]!r}"
    return body


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_create_minimal(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    assert isinstance(a["id"], int) and a["id"] > 0
    assert a["tag"] == "PT-1"
    assert a["project_standard_id"] == standard.id
    assert _ov(a) == set()
    assert a["ip_rating_id"] == standard.ip_rating_id
    for f in AUDIT:
        assert f in a and a[f] is not None


def test_create_with_level3(client, standard):
    a = _create_ok(
        client,
        tag="PT-1",
        standard_id=standard.id,
        process_medium="water",
        design_pressure=1.6,
        mounting_drawing_ref="DWG-1",
    )
    assert a["process_medium"] == "water"
    assert a["mounting_drawing_ref"] == "DWG-1"
    assert float(a["design_pressure"]) == 1.6
    assert _ov(a) == set()


def test_get_by_id(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id, process_medium="water")
    r = client.get(f"/api/devices/{a['id']}")
    assert r.status_code == 200
    b = r.get_json()
    assert b["id"] == a["id"]
    assert b["tag"] == "PT-1"
    assert b["process_medium"] == "water"


def test_put_partial_tag(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.put(f"/api/devices/{a['id']}", json={"tag": "PT-2"})
    assert r.status_code == 200
    assert r.get_json()["tag"] == "PT-2"
    assert client.get(f"/api/devices/{a['id']}").get_json()["tag"] == "PT-2"


def test_delete_returns_204(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.delete(f"/api/devices/{a['id']}")
    assert r.status_code == 204


def test_delete_then_404(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    assert client.delete(f"/api/devices/{a['id']}").status_code == 204
    assert client.get(f"/api/devices/{a['id']}").status_code == 404
    assert client.delete(f"/api/devices/{a['id']}").status_code == 404


def test_delete_total_minus_one(client, standard):
    _create_ok(client, tag="PT-1", standard_id=standard.id)
    a = _create_ok(client, tag="PT-2", standard_id=standard.id)
    before = client.get("/api/devices").get_json()["total"]
    client.delete(f"/api/devices/{a['id']}")
    after = client.get("/api/devices").get_json()["total"]
    assert after == before - 1


def test_delete_id_not_in_list(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    client.delete(f"/api/devices/{a['id']}")
    ids = {i["id"] for i in client.get("/api/devices").get_json()["items"]}
    assert a["id"] not in ids


def test_list_contains_created(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.get("/api/devices")
    assert r.status_code == 200
    body = r.get_json()
    assert "items" in body and "total" in body
    assert a["id"] in {i["id"] for i in body["items"]}
    assert body["total"] >= 1


def test_list_item_is_full(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id, process_medium="water")
    body = client.get("/api/devices").get_json()
    item = next(i for i in body["items"] if i["id"] == a["id"])
    assert item["tag"] == "PT-1"
    assert item["project_standard_id"] == standard.id
    assert item["process_medium"] == "water"
    assert "overrides" in item
    for f in AUDIT:
        assert f in item and item[f] is not None


def test_empty_list(client):
    r = client.get("/api/devices")
    assert r.status_code == 200
    body = r.get_json()
    assert body["items"] == []
    assert body["total"] == 0


# ---------------------------------------------------------------------------
# Inheritance
# ---------------------------------------------------------------------------

def test_inherit_all_from_standard(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    assert _ov(a) == set()
    for f in INHERITED:
        expected = getattr(standard, f)
        assert expected is not None
        assert a[f] == expected, f"{f}: got {a[f]!r}, expected {expected!r}"


def test_single_override(client, standard):
    a = _create_ok(
        client,
        tag="PT-1",
        standard_id=standard.id,
        process_connection_size="DN100",
    )
    assert a["process_connection_size"] == "DN100"
    assert _ov(a) == {"process_connection_size"}
    # other inherited fields still from standard
    for f in INHERITED:
        if f == "process_connection_size":
            continue
        assert a[f] == getattr(standard, f)


def test_empty_standard_nulls(client, empty_standard):
    a = _create_ok(client, tag="PT-1", standard_id=empty_standard.id)
    assert _ov(a) == set()
    for f in INHERITED:
        assert a[f] is None, f"{f} = {a[f]!r} (expected None)"


def test_override_equal_to_standard_still_in_overrides(client, standard):
    a = _create_ok(
        client, tag="PT-1", standard_id=standard.id, ip_rating_id=standard.ip_rating_id
    )
    assert a["ip_rating_id"] == standard.ip_rating_id
    assert _ov(a) == {"ip_rating_id"}


def test_post_null_inherited(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id, ip_rating_id=None)
    assert a["ip_rating_id"] == standard.ip_rating_id
    assert _ov(a) == set()


def test_put_null_resets_override(client, standard):
    a = _create_ok(
        client, tag="PT-1", standard_id=standard.id,
        process_connection_size="DN100",
    )
    assert _ov(a) == {"process_connection_size"}
    r = client.put(f"/api/devices/{a['id']}", json={"process_connection_size": None})
    assert r.status_code == 200
    body = r.get_json()
    assert body["process_connection_size"] == standard.process_connection_size
    assert _ov(body) == set()


def test_put_omitted_keeps_override(client, standard):
    a = _create_ok(
        client, tag="PT-1", standard_id=standard.id,
        process_connection_size="DN100",
    )
    r = client.put(f"/api/devices/{a['id']}", json={"tag": "PT-1-X"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["process_connection_size"] == "DN100"
    assert "process_connection_size" in _ov(body)


def test_change_standard_keeps_overrides(client, standard, empty_standard):
    a = _create_ok(
        client, tag="PT-1", standard_id=standard.id,
        process_connection_size="DN100",
    )
    r = client.put(
        f"/api/devices/{a['id']}", json={"project_standard_id": empty_standard.id}
    )
    assert r.status_code == 200
    body = r.get_json()
    assert body["project_standard_id"] == empty_standard.id
    assert body["process_connection_size"] == "DN100"
    assert "process_connection_size" in _ov(body)
    for f in INHERITED:
        if f == "process_connection_size":
            continue
        assert body[f] is None
        assert f not in _ov(body)


def test_level3_null_in_put(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id, process_medium="water")
    r = client.put(f"/api/devices/{a['id']}", json={"process_medium": None})
    assert r.status_code == 200
    body = r.get_json()
    assert body["process_medium"] is None
    assert "process_medium" not in _ov(body)


def test_level3_null_in_post(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id, process_medium=None)
    assert a["process_medium"] is None
    assert _ov(a) == set()


def test_level3_never_in_overrides(client, standard):
    a = _create_ok(
        client, tag="PT-1", standard_id=standard.id,
        process_medium="water", range_min=1, range_max=10,
    )
    assert _ov(a) == set()
    r = client.put(f"/api/devices/{a['id']}", json={"process_medium": None})
    assert r.status_code == 200
    assert _ov(r.get_json()) == set()


def test_cable_entry_count_inherited(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    assert a["cable_entry_count"] == standard.cable_entry_count
    assert "cable_entry_count" not in _ov(a)


def test_cable_entry_count_override(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id, cable_entry_count=5)
    assert a["cable_entry_count"] == 5
    assert "cable_entry_count" in _ov(a)


# ---------------------------------------------------------------------------
# Boundaries
# ---------------------------------------------------------------------------

def test_range_min_equals_range_max(client, standard):
    r = _create(client, tag="PT-1", standard_id=standard.id, range_min=5, range_max=5)
    assert r.status_code == 201


def test_only_range_max(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id, range_max=10)
    assert float(a["range_max"]) == 10.0
    assert a["range_min"] is None


def test_only_range_min(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id, range_min=1)
    assert float(a["range_min"]) == 1.0
    assert a["range_max"] is None


def test_check_violation(client, standard):
    r = _create(client, tag="PT-1", standard_id=standard.id, range_min=5, range_max=4)
    body = _error(r, 400)
    assert "constraint" in (body.get("details") or {})


# ---------------------------------------------------------------------------
# Required fields
# ---------------------------------------------------------------------------

def test_post_missing_tag(client, standard):
    r = client.post("/api/devices", json={"project_standard_id": standard.id})
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == "tag"


def test_post_missing_project_standard(client):
    r = client.post("/api/devices", json={"tag": "PT-1"})
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == "project_standard_id"


def test_post_null_tag(client, standard):
    r = client.post(
        "/api/devices", json={"tag": None, "project_standard_id": standard.id}
    )
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == "tag"


def test_post_null_project_standard(client):
    r = client.post("/api/devices", json={"tag": "PT-1", "project_standard_id": None})
    body = _error(r, 400)
    d = body.get("details") or {}
    assert d.get("field") == "project_standard_id"
    assert "ref" not in d
    assert "id" not in d


def test_put_null_tag(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.put(f"/api/devices/{a['id']}", json={"tag": None})
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == "tag"


def test_put_null_project_standard(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.put(f"/api/devices/{a['id']}", json={"project_standard_id": None})
    body = _error(r, 400)
    d = body.get("details") or {}
    assert d.get("field") == "project_standard_id"
    assert "ref" not in d
    assert "id" not in d


def test_put_empty_body(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.put(f"/api/devices/{a['id']}", json={})
    assert r.status_code == 400


# ---------------------------------------------------------------------------
# Unknown fields
# ---------------------------------------------------------------------------

def test_unknown_single(client, standard):
    r = _create(client, standard_id=standard.id, bogus=1)
    _error(r, 400, fields=["bogus"])


def test_unknown_multiple(client, standard):
    r = _create(client, standard_id=standard.id, bogus2=1, bogus1=2)
    _error(r, 400, fields=["bogus1", "bogus2"])


def test_unknown_wins_over_invalid_type(client, standard):
    r = _create(client, standard_id=standard.id, tag=123, bogus=1)
    _error(r, 400, fields=["bogus"])


def test_unknown_put_existing(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.put(f"/api/devices/{a['id']}", json={"bogus": 1})
    _error(r, 400, fields=["bogus"])


def test_unknown_put_missing_id_404(client):
    r = client.put("/api/devices/999999", json={"bogus": 1})
    assert r.status_code == 404


def test_audit_fields_unknown(client, standard):
    r = _create(
        client, standard_id=standard.id, created_by="h", created_at="2020-01-01"
    )
    body = _error(r, 400)
    assert (body.get("details") or {}).get("fields") == ["created_at", "created_by"]


# ---------------------------------------------------------------------------
# Strings
# ---------------------------------------------------------------------------

def test_tag_empty(client, standard):
    r = _create(client, standard_id=standard.id, tag="")
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == "tag"


def test_tag_100_ok(client, standard):
    r = _create(client, standard_id=standard.id, tag="A" * 100)
    assert r.status_code == 201


def test_tag_101_400(client, standard):
    r = _create(client, standard_id=standard.id, tag="A" * 101)
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == "tag"


def test_tag_not_string(client, standard):
    r = _create(client, standard_id=standard.id, tag=123)
    body = _error(r, 400)
    d = body.get("details") or {}
    assert d.get("field") == "tag"
    assert "ref" not in d
    assert "id" not in d


def test_process_medium_200_ok(client, standard):
    r = _create(client, standard_id=standard.id, process_medium="A" * 200)
    assert r.status_code == 201


def test_process_medium_201_400(client, standard):
    r = _create(client, standard_id=standard.id, process_medium="A" * 201)
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == "process_medium"


def test_process_connection_size_100_ok(client, standard):
    r = _create(client, standard_id=standard.id, process_connection_size="A" * 100)
    assert r.status_code == 201


def test_process_connection_size_101_400(client, standard):
    r = _create(client, standard_id=standard.id, process_connection_size="A" * 101)
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == "process_connection_size"


# ---------------------------------------------------------------------------
# Int fields
# ---------------------------------------------------------------------------

def test_cable_entry_count_string(client, standard):
    r = _create(client, standard_id=standard.id, cable_entry_count="2")
    _error(r, 400, field="cable_entry_count")


def test_cable_entry_count_bool(client, standard):
    r = _create(client, standard_id=standard.id, cable_entry_count=True)
    _error(r, 400, field="cable_entry_count")


def test_cable_entry_count_float(client, standard):
    r = _create(client, standard_id=standard.id, cable_entry_count=2.5)
    _error(r, 400, field="cable_entry_count")


# ---------------------------------------------------------------------------
# Numeric fields
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("value", [1.5, 10, -3])
def test_numeric_valid(client, standard, value):
    r = _create(client, standard_id=standard.id, design_pressure=value)
    assert r.status_code == 201


@pytest.mark.parametrize("field", NUMERIC_FIELDS)
def test_numeric_string_rejected(client, standard, field):
    r = _create(client, standard_id=standard.id, **{field: "1.5"})
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == field


@pytest.mark.parametrize("field", NUMERIC_FIELDS)
def test_numeric_bool_rejected(client, standard, field):
    r = _create(client, standard_id=standard.id, **{field: True})
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == field


# ---------------------------------------------------------------------------
# FK
# ---------------------------------------------------------------------------

def test_fk_project_standard_not_found(client):
    r = _create(client, standard_id=999999)
    _error(r, 400, field="project_standard_id", id=999999)


def test_fk_ip_rating_not_found(client, standard):
    r = _create(client, standard_id=standard.id, ip_rating_id=999999)
    body = _error(r, 400, field="ip_rating_id", id=999999)
    assert "ref" in (body.get("details") or {})


def test_fk_not_int(client, standard):
    r = _create(client, standard_id=standard.id, ip_rating_id="abc")
    body = _error(r, 400, field="ip_rating_id")
    d = body.get("details") or {}
    assert "ref" not in d
    assert "id" not in d


def test_fk_bool(client, standard):
    r = _create(client, standard_id=standard.id, ip_rating_id=True)
    body = _error(r, 400, field="ip_rating_id")
    d = body.get("details") or {}
    assert "ref" not in d
    assert "id" not in d


# ---------------------------------------------------------------------------
# limit / offset
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("val", BAD_INTEGERS)
def test_bad_limit(client, val):
    r = client.get("/api/devices", query_string={"limit": val})
    _error(r, 400, field="limit")


@pytest.mark.parametrize("val", BAD_INTEGERS)
def test_bad_offset(client, val):
    r = client.get("/api/devices", query_string={"offset": val})
    _error(r, 400, field="offset")


def test_limit_zero(client):
    r = client.get("/api/devices", query_string={"limit": 0})
    assert r.status_code == 200
    body = r.get_json()
    assert body["items"] == []
    assert body["total"] == 0


def test_limit_zero_with_data(client, standard):
    _create_ok(client, tag="PT-1", standard_id=standard.id)
    _create_ok(client, tag="PT-2", standard_id=standard.id)
    r = client.get("/api/devices", query_string={"limit": 0})
    body = r.get_json()
    assert body["items"] == []
    assert body["total"] == 2


def test_limit_max_ok(client):
    r = client.get("/api/devices", query_string={"limit": 10000})
    assert r.status_code == 200


def test_limit_over_max_400(client):
    r = client.get("/api/devices", query_string={"limit": 10001})
    _error(r, 400, field="limit")


def test_offset_beyond(client, standard):
    for tag in ["PT-A", "PT-B", "PT-C"]:
        _create_ok(client, tag=tag, standard_id=standard.id)
    r = client.get("/api/devices", query_string={"offset": 1_000_000})
    body = r.get_json()
    assert body["items"] == []
    assert body["total"] == 3


def test_offset_large(client):
    r = client.get("/api/devices", query_string={"offset": 10**9})
    assert r.status_code == 200
    assert r.get_json()["items"] == []


# ---------------------------------------------------------------------------
# 404 / overflow
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_404_missing_id(client, method):
    kwargs = {"json": {"tag": "X"}} if method == "put" else {}
    r = getattr(client, method)("/api/devices/999999", **kwargs)
    assert r.status_code == 404


@pytest.mark.parametrize("id_val", [2147483648, 999999999999999999999])
@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_overflow_id_404(client, method, id_val):
    kwargs = {"json": {"tag": "X"}} if method == "put" else {}
    r = getattr(client, method)(f"/api/devices/{id_val}", **kwargs)
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Duplicate tag (unique)
# ---------------------------------------------------------------------------

def test_duplicate_tag_post(client, standard):
    _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = _create(client, tag="PT-1", standard_id=standard.id)
    _error(r, 409, unique=["tag"], values={"tag": "PT-1"})


def test_duplicate_tag_different_standard(client, standard, empty_standard):
    _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = _create(client, tag="PT-1", standard_id=empty_standard.id)
    _error(r, 409, unique=["tag"])


def test_put_duplicate_tag(client, standard):
    _create_ok(client, tag="PT-A", standard_id=standard.id)
    b = _create_ok(client, tag="PT-B", standard_id=standard.id)
    r = client.put(f"/api/devices/{b['id']}", json={"tag": "PT-A"})
    _error(r, 409, unique=["tag"], values={"tag": "PT-A"})


def test_put_same_tag_self_ok(client, standard):
    a = _create_ok(client, tag="PT-A", standard_id=standard.id)
    r = client.put(f"/api/devices/{a['id']}", json={"tag": "PT-A"})
    assert r.status_code == 200


def test_duplicate_with_invalid_fk_wins_400(client, standard):
    _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = _create(client, tag="PT-1", standard_id=999999)
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == "project_standard_id"


def test_tag_freed_after_delete(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    assert client.delete(f"/api/devices/{a['id']}").status_code == 204
    b = _create_ok(client, tag="PT-1", standard_id=standard.id)
    assert b["id"] != a["id"]


# ---------------------------------------------------------------------------
# Audit invariants
# ---------------------------------------------------------------------------

def test_created_at_and_by_unchanged_on_put(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.put(f"/api/devices/{a['id']}", json={"tag": "PT-1-X"})
    body = r.get_json()
    assert body["created_at"] == a["created_at"]
    assert body["created_by"] == a["created_by"]


def test_updated_at_changes_on_noop_put(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.put(f"/api/devices/{a['id']}", json={"tag": "PT-1"})
    assert r.status_code == 200
    assert r.get_json()["updated_at"] != a["updated_at"]


def test_audit_dates_iso_format(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    for f in ("created_at", "updated_at"):
        v = a[f]
        assert isinstance(v, str)
        assert v.endswith("+00:00"), f"{f} = {v!r}"
        assert "T" in v
        datetime.fromisoformat(v)


def test_audit_present_not_null(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    for f in AUDIT:
        assert f in a
        assert a[f] is not None
    assert isinstance(a["created_by"], str)
    assert isinstance(a["updated_by"], str)


# ---------------------------------------------------------------------------
# Characterization: behavior of implementation, not fixed by contract
# ---------------------------------------------------------------------------

@CHAR
def test_strip_tag(client, standard):
    d = _create_ok(client, tag="  PT-1  ", standard_id=standard.id)
    assert d["tag"] == "PT-1"


@CHAR
def test_strip_duplicate_tag(client, standard):
    _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = _create(client, tag=" PT-1 ", standard_id=standard.id)
    _error(r, 409, unique=["tag"], values={"tag": "PT-1"})


@CHAR
def test_tag_only_spaces(client, standard):
    r = _create(client, standard_id=standard.id, tag="   ")
    _error(r, 400, field="tag")


@CHAR
def test_process_connection_size_empty_post(client, standard):
    r = _create(client, standard_id=standard.id, process_connection_size="")
    _error(r, 400, field="process_connection_size")


@CHAR
def test_process_connection_size_empty_put(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.put(
        f"/api/devices/{a['id']}", json={"process_connection_size": ""}
    )
    _error(r, 400, field="process_connection_size")


@CHAR
def test_items_order_by_id(client, standard):
    for tag in ["PT-A", "PT-B", "PT-C"]:
        _create_ok(client, tag=tag, standard_id=standard.id)
    ids = [i["id"] for i in client.get("/api/devices").get_json()["items"]]
    assert ids == sorted(ids)


@CHAR
def test_unknown_query_ignored(client, standard):
    _create_ok(client, tag="PT-1", standard_id=standard.id)
    a = client.get("/api/devices").get_json()
    b = client.get("/api/devices", query_string={"tag": "PT-1", "room_id": 1}).get_json()
    assert {i["id"] for i in a["items"]} == {i["id"] for i in b["items"]}


@pytest.mark.parametrize("val", GOOD_LIMIT_FORMS)
@CHAR
def test_valid_limit_forms(client, val):
    r = client.get("/api/devices", query_string={"limit": val})
    assert r.status_code == 200


@CHAR
def test_project_standard_ref_value(client):
    r = _create(client, standard_id=999999)
    body = _error(r, 400, field="project_standard_id")
    assert (body.get("details") or {}).get("ref") == "project_standard"


@CHAR
def test_fk_ref_kebab_for_reference(client, standard):
    r = _create(client, standard_id=standard.id, ip_rating_id=999999)
    body = _error(r, 400, field="ip_rating_id")
    assert (body.get("details") or {}).get("ref") == "ip-rating"


@CHAR
def test_check_constraint_name(client, standard):
    r = _create(client, standard_id=standard.id, range_min=5, range_max=4)
    body = _error(r, 400)
    assert (body.get("details") or {}).get("constraint") == "ck_device_range_max_ge_min"


@CHAR
def test_fk_order_two_invalid(client, standard):
    r = _create(client, standard_id=999999, ip_rating_id=999998)
    body = _error(r, 400)
    assert (body.get("details") or {}).get("field") == "project_standard_id"


@CHAR
def test_check_vs_type(client, standard):
    r = _create(client, standard_id=standard.id, range_min="abc", range_max=5)
    assert r.status_code == 400
    d = r.get_json().get("details") or {}
    assert d.get("field") == "range_min" or "constraint" in d


@CHAR
def test_cable_entry_count_negative_ok(client, standard):
    r = _create(client, standard_id=standard.id, cable_entry_count=-1)
    assert r.status_code == 201


@CHAR
def test_created_equals_updated_on_create(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    assert a["created_at"] == a["updated_at"]


@CHAR
def test_created_by_is_system(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    assert a["created_by"] == "system"
    assert a["updated_by"] == "system"


@CHAR
def test_put_updated_by_stays_system(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    body = client.put(f"/api/devices/{a['id']}", json={"tag": "PT-1-X"}).get_json()
    assert body["updated_by"] == "system"


@CHAR
def test_delete_with_query(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.delete(f"/api/devices/{a['id']}?foo=bar")
    assert r.status_code == 204


@CHAR
def test_delete_with_body(client, standard):
    a = _create_ok(client, tag="PT-1", standard_id=standard.id)
    r = client.delete(f"/api/devices/{a['id']}", json={"reason": "test"})
    assert r.status_code == 204


@CHAR
def test_case_sensitive_field(client, standard):
    r = _create(client, standard_id=standard.id, Tag="OTHER")
    body = _error(r, 400)
    assert "Tag" in ((body.get("details") or {}).get("fields") or [])