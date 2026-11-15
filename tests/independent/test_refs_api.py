"""Black-box тесты /api/refs: формат ошибок (CORE-TASK-005) + регрессия CRUD.

Независимый тестировщик. Код реализации не используется.
Фикстуры: client, session, refs_set (dict[str,int], 18 записей).
"""
from datetime import datetime

import pytest


# ---------------------------------------------------------------- helpers

def _check_no_constraint(obj):
    """Рекурсивно проверяет, что в JSON нет ключа 'constraint'."""
    if isinstance(obj, dict):
        assert "constraint" not in obj, f"unexpected 'constraint' key: {obj}"
        for v in obj.values():
            _check_no_constraint(v)
    elif isinstance(obj, list):
        for v in obj:
            _check_no_constraint(v)


def assert_4xx(response, status):
    """Статус + JSON с 'error' + отсутствие 'constraint'."""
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


def _create_ref(client, url, payload):
    r = client.post(f"/api/refs/{url}", json=payload)
    assert r.status_code == 201, r.get_data(as_text=True)
    return r.get_json()


def _assert_iso_utc(value):
    assert isinstance(value, str), value
    assert "T" in value, value
    assert value.endswith("+00:00"), value
    datetime.fromisoformat(value)  # raises if invalid


# ---------------------------------------------------------------- metadata

def test_refs_metadata_structure(client):
    r = client.get("/api/refs")
    assert r.status_code == 200
    body = r.get_json()
    assert "refs" in body
    refs = body["refs"]
    assert isinstance(refs, list)
    assert len(refs) == 18
    for ref in refs:
        assert set(ref.keys()) >= {"url", "table", "fields", "unique"}
        url = ref["url"]
        assert isinstance(url, str) and url
        assert url == url.lower(), f"url not kebab-case: {url}"
        assert "_" not in url, f"url contains '_': {url}"
        table = ref["table"]
        assert isinstance(table, str) and table.startswith("ref_"), table
        fields = ref["fields"]
        assert isinstance(fields, list) and len(fields) > 0
        for f in fields:
            assert set(f.keys()) >= {"name", "kind", "required", "max_length", "ref"}
            assert isinstance(f["name"], str)
            assert f["kind"] in ("str", "int", "fk"), f["kind"]
            assert isinstance(f["required"], bool)
        unique = ref["unique"]
        assert isinstance(unique, list)
        for group in unique:
            assert isinstance(group, list)
            for col in group:
                assert isinstance(col, str)


# ---------------------------------------------------------------- CRUD happy path

def test_refs_create_happy(client):
    r = client.post("/api/refs/device-type", json={"name": "Датчик"})
    assert r.status_code == 201
    body = r.get_json()
    assert body["id"] >= 1
    assert body["name"] == "Датчик"
    assert isinstance(body["created_by"], str)
    assert isinstance(body["updated_by"], str)
    _assert_iso_utc(body["created_at"])
    _assert_iso_utc(body["updated_at"])


def test_refs_get_one(client):
    created = _create_ref(client, "device-type", {"name": "X"})
    r = client.get(f"/api/refs/device-type/{created['id']}")
    assert r.status_code == 200
    body = r.get_json()
    assert body["id"] == created["id"]
    assert body["name"] == "X"


def test_refs_put(client):
    created = _create_ref(client, "device-type", {"name": "X"})
    r = client.put(f"/api/refs/device-type/{created['id']}", json={"name": "Y"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["name"] == "Y"
    assert body["created_at"] == created["created_at"]
    assert body["created_by"] == created["created_by"]
    assert body["updated_at"] != created["updated_at"]


def test_refs_put_noop_changes_updated_at(client):
    created = _create_ref(client, "device-type", {"name": "X"})
    r = client.put(f"/api/refs/device-type/{created['id']}", json={"name": "X"})
    assert r.status_code == 200
    assert r.get_json()["updated_at"] != created["updated_at"]


def test_refs_put_empty_body_400(client):
    created = _create_ref(client, "device-type", {"name": "X"})
    r = client.put(f"/api/refs/device-type/{created['id']}", json={})
    assert_400_no_details(r)


def test_refs_delete(client):
    created = _create_ref(client, "device-type", {"name": "X"})
    r = client.delete(f"/api/refs/device-type/{created['id']}")
    assert r.status_code == 204
    assert r.get_data() == b""
    assert client.get(f"/api/refs/device-type/{created['id']}").status_code == 404
    assert client.delete(f"/api/refs/device-type/{created['id']}").status_code == 404


# ---------------------------------------------------------------- pagination

def test_refs_list_pagination(client):
    for i in range(3):
        _create_ref(client, "device-type", {"name": f"T{i}"})
    # limit=0
    body = client.get("/api/refs/device-type?limit=0").get_json()
    assert body["items"] == []
    assert body["total"] == 3
    # limit=10000
    r = client.get("/api/refs/device-type?limit=10000")
    assert r.status_code == 200
    assert len(r.get_json()["items"]) == 3
    # limit=10001 -> 400
    r = client.get("/api/refs/device-type?limit=10001")
    assert_4xx(r, 400)
    assert r.get_json()["details"]["field"] == "limit"
    # offset > N
    body = client.get("/api/refs/device-type?offset=10").get_json()
    assert body["items"] == []
    assert body["total"] == 3
    # negative limit
    r = client.get("/api/refs/device-type?limit=-1")
    assert_4xx(r, 400)
    assert r.get_json()["details"]["field"] == "limit"
    # negative offset
    r = client.get("/api/refs/device-type?offset=-1")
    assert_4xx(r, 400)
    assert r.get_json()["details"]["field"] == "offset"


def test_refs_empty_list(client):
    body = client.get("/api/refs/device-type").get_json()
    assert body["items"] == []
    assert body["total"] == 0


# ---------------------------------------------------------------- 404 / overflow

def test_refs_404(client):
    assert_404_json(client.get("/api/refs/device-type/999"))
    assert_404_json(client.put("/api/refs/device-type/999", json={"name": "X"}))
    assert_404_json(client.delete("/api/refs/device-type/999"))


@pytest.mark.parametrize("path", [
    "/api/refs/unit/0",
    "/api/refs/unit/2147483648",
    "/api/refs/unit/abc",
    "/api/refs/unit/1.5",
    "/api/refs/unit/-1",
    "/api/refs/unit/%205",
])
def test_refs_404_invalid_id(client, path):
    assert_404_json(client.get(path))


# ---------------------------------------------------------------- unknown fields

def test_refs_unknown_field_single(client):
    r = client.post("/api/refs/device-type", json={"name": "X", "foo": 1})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["foo"]


def test_refs_unknown_field_multiple_sorted(client):
    r = client.post("/api/refs/device-type", json={"name": "X", "foo": 1, "bar": 2})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["bar", "foo"]


def test_refs_audit_field_unknown(client):
    r = client.post("/api/refs/device-type", json={"name": "X", "created_by": "user"})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["created_by"]


def test_refs_unknown_field_case_sensitive(client):
    r = client.post("/api/refs/device-type", json={"Name": "X"})
    body = assert_4xx(r, 400)
    assert body["details"]["fields"] == ["Name"]


# ---------------------------------------------------------------- missing / null / type

def test_refs_missing_required(client):
    r = client.post("/api/refs/device-type", json={})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "name"


def test_refs_null_required(client):
    r = client.post("/api/refs/device-type", json={"name": None})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "name"


@pytest.mark.parametrize("name", [123, True, "", "  ", "x" * 201])
def test_refs_name_invalid(client, name):
    r = client.post("/api/refs/device-type", json={"name": name})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "name"


# ---------------------------------------------------------------- FK

def test_refs_fk_not_found(client):
    r = client.post("/api/refs/device-model", json={
        "name": "M", "device_type_id": 999, "manufacturer_id": 999,
    })
    body = assert_4xx(r, 400)
    d = body["details"]
    # order of contract: name, device_type_id, manufacturer_id
    assert d["field"] == "device_type_id"
    assert d["ref"] == "device-type"
    assert d["id"] == 999


def test_refs_fk_not_found_manufacturer(client):
    dt = _create_ref(client, "device-type", {"name": "DT"})
    r = client.post("/api/refs/device-model", json={
        "name": "M", "device_type_id": dt["id"], "manufacturer_id": 999,
    })
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["field"] == "manufacturer_id"
    assert d["ref"] == "manufacturer"
    assert d["id"] == 999


def test_refs_fk_type_error(client):
    r = client.post("/api/refs/device-model", json={
        "name": "M", "device_type_id": "x", "manufacturer_id": 999,
    })
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["field"] == "device_type_id"
    assert "ref" not in d
    assert "id" not in d


# ---------------------------------------------------------------- CHECK

def test_refs_check_value_error(client):
    r = client.post("/api/refs/electrical-implementation", json={
        "name": "X", "core_count": 0,
    })
    body = assert_4xx(r, 400)
    d = body["details"]
    assert d["code"] == "value_error"
    assert isinstance(d["message"], str) and d["message"]
    assert "constraint" not in d


# ---------------------------------------------------------------- DELETE in_use

def test_refs_delete_in_use(client):
    dt = _create_ref(client, "device-type", {"name": "DT"})
    m = _create_ref(client, "manufacturer", {"name": "M"})
    _create_ref(client, "device-model", {
        "name": "DM", "device_type_id": dt["id"], "manufacturer_id": m["id"],
    })
    r = client.delete(f"/api/refs/device-type/{dt['id']}")
    body = assert_4xx(r, 409)
    d = body["details"]
    assert d["code"] == "in_use"
    assert isinstance(d["message"], str) and d["message"]
    assert "constraint" not in d


# ---------------------------------------------------------------- UNIQUE

def test_refs_unique_duplicate(client):
    _create_ref(client, "device-type", {"name": "X"})
    r = client.post("/api/refs/device-type", json={"name": "X"})
    body = assert_4xx(r, 409)
    assert body["details"]["unique"] == ["name"]
    assert body["details"]["values"] == {"name": "X"}


def test_refs_unique_own_put(client):
    created = _create_ref(client, "device-type", {"name": "X"})
    r = client.put(f"/api/refs/device-type/{created['id']}", json={"name": "X"})
    assert r.status_code == 200


def test_refs_unique_partial_put(client):
    dt = _create_ref(client, "device-type", {"name": "DT"})
    m1 = _create_ref(client, "manufacturer", {"name": "M1"})
    m2 = _create_ref(client, "manufacturer", {"name": "M2"})
    dm1 = _create_ref(client, "device-model", {
        "name": "X", "device_type_id": dt["id"], "manufacturer_id": m1["id"],
    })
    _create_ref(client, "device-model", {
        "name": "X", "device_type_id": dt["id"], "manufacturer_id": m2["id"],
    })
    r = client.put(f"/api/refs/device-model/{dm1['id']}", json={"manufacturer_id": m2["id"]})
    body = assert_4xx(r, 409)
    d = body["details"]
    assert set(d["unique"]) == {"name", "manufacturer_id"}
    assert d["values"]["name"] == "X"
    assert d["values"]["manufacturer_id"] == m2["id"]


def test_refs_unique_partial_put_own(client):
    dt = _create_ref(client, "device-type", {"name": "DT"})
    m1 = _create_ref(client, "manufacturer", {"name": "M1"})
    dm = _create_ref(client, "device-model", {
        "name": "X", "device_type_id": dt["id"], "manufacturer_id": m1["id"],
    })
    r = client.put(f"/api/refs/device-model/{dm['id']}", json={"manufacturer_id": m1["id"]})
    assert r.status_code == 200


# ---------------------------------------------------------------- strip

def test_refs_strip(client):
    r = client.post("/api/refs/device-type", json={"name": "  X  "})
    assert r.status_code == 201
    assert r.get_json()["name"] == "X"


def test_refs_strip_empty(client):
    r = client.post("/api/refs/device-type", json={"name": "   "})
    body = assert_4xx(r, 400)
    assert body["details"]["field"] == "name"


def test_refs_unique_strip(client):
    _create_ref(client, "device-type", {"name": "X"})
    r = client.post("/api/refs/device-type", json={"name": "  X  "})
    body = assert_4xx(r, 409)
    assert body["details"]["values"]["name"] == "X"


# ---------------------------------------------------------------- body not JSON

@pytest.mark.parametrize("post_kwargs", [
    {"data": "{bad", "content_type": "application/json"},
    {"data": "null", "content_type": "application/json"},
    {"data": "[1,2]", "content_type": "application/json"},
    {"data": '{"name": "X"}', "content_type": "text/plain"},
    {"data": '{"name": "X"}'},
])
def test_refs_body_not_json(client, post_kwargs):
    r = client.post("/api/refs/device-type", **post_kwargs)
    assert_400_no_details(r)


# ---------------------------------------------------------------- characterization (8.2)

@pytest.mark.characterization
@pytest.mark.parametrize("limit,expected", [
    ("+5", 200), (" 5 ", 200), ("05", 200), ("1_000", 200),
    ("1.5", 400), ("1e3", 400), ("", 400), ("true", 400),
])
def test_refs_limit_parsing(client, limit, expected):
    r = client.get("/api/refs/device-type", query_string={"limit": limit})
    assert r.status_code == expected, f"limit={limit!r}: {r.get_data(as_text=True)}"


@pytest.mark.characterization
def test_refs_default_no_limit(client):
    for i in range(3):
        _create_ref(client, "device-type", {"name": f"T{i}"})
    body = client.get("/api/refs/device-type").get_json()
    assert len(body["items"]) == 3
    assert body["total"] == 3


@pytest.mark.characterization
def test_refs_created_at_eq_updated_at(client):
    r = client.post("/api/refs/device-type", json={"name": "X"})
    body = r.get_json()
    assert body["created_at"] == body["updated_at"]


@pytest.mark.characterization
def test_refs_created_by_system(client):
    r = client.post("/api/refs/device-type", json={"name": "X"})
    body = r.get_json()
    assert body["created_by"] == "system"
    assert body["updated_by"] == "system"


@pytest.mark.characterization
def test_refs_delete_body_ignored(client):
    created = _create_ref(client, "device-type", {"name": "X"})
    r = client.delete(f"/api/refs/device-type/{created['id']}", json={"foo": 1})
    assert r.status_code == 204


@pytest.mark.characterization
def test_refs_unknown_query_ignored(client):
    _create_ref(client, "device-type", {"name": "X"})
    r = client.get("/api/refs/device-type?tag=foo&bar=1")
    assert r.status_code == 200
    assert r.get_json()["total"] == 1


@pytest.mark.characterization
def test_refs_room_nullable_keys_present(client, refs_set):
    rid = refs_set["room"]
    body = client.get(f"/api/refs/room/{rid}").get_json()
    assert "deck" in body
    assert "construction_area" in body