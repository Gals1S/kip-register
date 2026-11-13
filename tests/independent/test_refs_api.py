# tests/independent/test_refs_api.py
"""
Black-box тесты HTTP API справочников Register.
Контракт: docs/api/REG-CONTRACT-refs.md, коммит 9af46ef.
Проверяется только наблюдаемое поведение через HTTP.

Ожидаемые падения на 9af46ef (расхождения с контрактом, не баги тестов):
  1. test_put_noop_still_updates_updated_at
     — п. 2.5: «updated_at меняется»; реализация в no-op не меняет.
  2. test_partial_update_unique_conflict_full_values_contract
     — п. 3.1 + ответ №1: 409 UNIQUE → unique + values;
       реализация в частичном PUT возвращает {constraint, operation}.
"""
import time
import pytest


# ============================================================
# constants
# ============================================================
# created_at/updated_at — RFC 822 (HTTP-date), точность до секунд, GMT.
# Контракт формат не фиксирует (пробел), тест на формат не пишем.
# Для проверки п. 2.5 «updated_at меняется» нужен зазор > 1 c.
_DATE_TICK = 1.1


# ============================================================
# helpers
# ============================================================
def _post(client, ref, payload):
    return client.post(f"/api/refs/{ref}", json=payload)


def _put(client, ref, ref_id, payload):
    return client.put(f"/api/refs/{ref}/{ref_id}", json=payload)


def _del(client, ref, ref_id):
    return client.delete(f"/api/refs/{ref}/{ref_id}")


def _list(client, ref, **params):
    return client.get(f"/api/refs/{ref}", query_string=params)


def _details(resp):
    body = resp.get_json()
    assert isinstance(body, dict), "тело ошибки должно быть JSON-объектом"
    assert "error" in body
    return body.get("details") or {}


def _seed_units(client, n):
    ids = []
    for i in range(n):
        ids.append(_post(client, "unit", {"name": f"seed-{i}"}).get_json()["id"])
    return ids


# ============================================================
# fixtures
# ============================================================
@pytest.fixture
def device_type(client):
    return _post(client, "device-type", {"name": "Датчик давления"}).get_json()


@pytest.fixture
def manufacturer(client):
    return _post(client, "manufacturer", {"name": "Siemens"}).get_json()


# ============================================================
# 1. Metadata (2.1)
# ============================================================
def test_metadata_returns_18_refs(client):
    r = client.get("/api/refs")
    assert r.status_code == 200
    body = r.get_json()
    assert isinstance(body, dict) and "refs" in body
    refs = body["refs"]
    assert len(refs) == 18
    urls = {r_["url"] for r_ in refs}  # порядок refs не гарантирован (2.1 молчит)
    expected = {
        "device-type", "manufacturer", "device-model", "electrical-implementation",
        "setpoint-level", "ip-rating", "ex-marking", "climate-rating",
        "wetted-material", "body-material", "process-connection-type",
        "cable-entry-type", "unit", "document", "purchase-status",
        "control-system", "room", "mounting-type",
    }
    assert urls == expected
    for r_ in refs:
        assert "table" in r_
        assert isinstance(r_["fields"], list) and r_["fields"]
        assert isinstance(r_["unique"], list)
        for f in r_["fields"]:
            assert {"name", "kind", "required", "max_length", "ref"} <= set(f)


def test_metadata_room_nullable_marks(client):
    body = client.get("/api/refs").get_json()
    room = next(x for x in body["refs"] if x["url"] == "room")
    fields = {f["name"]: f for f in room["fields"]}
    assert fields["deck"]["required"] is False
    assert fields["construction_area"]["required"] is False
    assert fields["number"]["required"] is True


def test_metadata_electrical_core_count_int(client):
    body = client.get("/api/refs").get_json()
    ee = next(x for x in body["refs"] if x["url"] == "electrical-implementation")
    fields = {f["name"]: f for f in ee["fields"]}
    assert fields["core_count"]["kind"] == "int"
    assert fields["core_count"]["required"] is True


# ============================================================
# 2. Happy path — CRUD
# ============================================================
def test_create_unit_201_and_audit(client):
    r = _post(client, "unit", {"name": "шт"})
    assert r.status_code == 201
    b = r.get_json()
    assert isinstance(b["id"], int) and b["id"] > 0
    assert b["name"] == "шт"
    assert b["created_by"] == "system"
    assert b["updated_by"] == "system"
    assert b["created_at"]
    assert b["updated_at"]


def test_get_one_unit(client):
    created = _post(client, "unit", {"name": "кг"}).get_json()
    r = client.get(f"/api/refs/unit/{created['id']}")
    assert r.status_code == 200
    b = r.get_json()
    assert b["id"] == created["id"]
    assert b["name"] == "кг"
    assert b["created_by"] == "system"


def test_list_items_and_total(client):
    _post(client, "unit", {"name": "a"})
    _post(client, "unit", {"name": "b"})
    r = _list(client, "unit")
    assert r.status_code == 200
    b = r.get_json()
    assert isinstance(b["items"], list) and len(b["items"]) == 2
    assert b["total"] == 2


def test_update_partial_and_audit_invariants(client):
    created = _post(client, "unit", {"name": "старое"}).get_json()
    old_created_at, old_updated_at = created["created_at"], created["updated_at"]
    time.sleep(_DATE_TICK)  # RFC 822, точность до секунд
    r = _put(client, "unit", created["id"], {"name": "новое"})
    assert r.status_code == 200
    b = r.get_json()
    assert b["name"] == "новое"
    assert b["created_by"] == "system"
    assert b["created_at"] == old_created_at
    assert b["updated_at"] != old_updated_at
    assert b["updated_by"] == "system"


def test_delete_then_404(client):
    created = _post(client, "unit", {"name": "удалить"}).get_json()
    r = _del(client, "unit", created["id"])
    assert r.status_code == 204
    assert r.data == b""
    assert client.get(f"/api/refs/unit/{created['id']}").status_code == 404


def test_device_model_fk_and_composite_unique(client, device_type, manufacturer):
    payload = {
        "name": "SM-100",
        "device_type_id": device_type["id"],
        "manufacturer_id": manufacturer["id"],
    }
    r = _post(client, "device-model", payload)
    assert r.status_code == 201
    b = r.get_json()
    assert b["device_type_id"] == device_type["id"]
    assert b["manufacturer_id"] == manufacturer["id"]

    # дубликат (name, manufacturer_id) — details.unique + values (Q1: все поля)
    r2 = _post(client, "device-model", payload)
    assert r2.status_code == 409
    d2 = _details(r2)
    assert d2.get("unique") == ["name", "manufacturer_id"]
    assert set(d2.get("values", {}).keys()) == {"name", "manufacturer_id"}
    assert d2["values"]["name"] == "SM-100"
    assert d2["values"]["manufacturer_id"] == manufacturer["id"]

    mf2 = _post(client, "manufacturer", {"name": "ABB"}).get_json()
    r3 = _post(client, "device-model", {
        "name": "SM-100",
        "device_type_id": device_type["id"],
        "manufacturer_id": mf2["id"],
    })
    assert r3.status_code == 201


def test_document_composite_unique(client):
    payload = {"doc_type": "паспорт", "number": "123", "revision": "A", "name": "Док"}
    assert _post(client, "document", payload).status_code == 201

    r = _post(client, "document", dict(payload, name="Другой"))
    assert r.status_code == 409
    d = _details(r)
    assert set(d.get("unique", [])) == {"doc_type", "number", "revision"}
    assert set(d.get("values", {}).keys()) == {"doc_type", "number", "revision"}
    assert d["values"] == {"doc_type": "паспорт", "number": "123", "revision": "A"}

    assert _post(client, "document", dict(payload, revision="B")).status_code == 201


def test_electrical_implementation_happy_path(client):
    r = _post(client, "electrical-implementation", {"name": "4-wire", "core_count": 4})
    assert r.status_code == 201
    assert r.get_json()["core_count"] == 4


def test_room_nullable_fields(client):
    r = _post(client, "room", {
        "number": "101", "name": "Серверная",
        "deck": None, "construction_area": None,
    })
    assert r.status_code == 201
    b = r.get_json()
    assert b["deck"] is None
    assert b["construction_area"] is None


def test_setpoint_level_code(client):
    r = _post(client, "setpoint-level", {"code": "L1"})
    assert r.status_code == 201
    assert r.get_json()["code"] == "L1"


# ============================================================
# 3. Boundary values
# ============================================================
def test_empty_string_after_strip_400(client):
    r = _post(client, "unit", {"name": "   "})
    assert r.status_code == 400
    assert _details(r).get("field") == "name"


def test_max_length_ok_and_plus_one(client):
    assert _post(client, "unit", {"name": "x" * 50}).status_code == 201
    r = _post(client, "unit", {"name": "y" * 51})
    assert r.status_code == 400
    assert _details(r).get("field") == "name"


def test_code_max_length_boundary(client):
    assert _post(client, "setpoint-level", {"code": "x" * 10}).status_code == 201
    assert _post(client, "setpoint-level", {"code": "y" * 11}).status_code == 400


def test_limit_zero_empty_items_total_full(client):
    """Q5: 2.2 нормативно — total = общее число, включая limit=0."""
    _post(client, "unit", {"name": "a"})
    _post(client, "unit", {"name": "b"})
    r = _list(client, "unit", limit=0)
    assert r.status_code == 200
    b = r.get_json()
    assert b["items"] == []
    assert b["total"] == 2


def test_offset_beyond_total(client):
    _post(client, "unit", {"name": "one"})
    r = _list(client, "unit", offset=1000)
    assert r.status_code == 200
    b = r.get_json()
    assert b["items"] == []
    assert b["total"] == 1


def test_limit_upper_boundary(client):
    assert _list(client, "unit", limit=10000).status_code == 200
    assert _list(client, "unit", limit=10001).status_code == 400


@pytest.mark.parametrize("core_count,expected", [(0, 400), (1, 201)])
def test_core_count_boundary(client, core_count, expected):
    r = _post(client, "electrical-implementation",
              {"name": f"E-{core_count}", "core_count": core_count})
    assert r.status_code == expected
    if expected == 400:
        assert "constraint" in _details(r)


# ============================================================
# 4. Negative — 400
# ============================================================
def test_unknown_ref_400(client):
    assert client.get("/api/refs/unknown-ref").status_code == 400
    assert _post(client, "unknown-ref", {"name": "x"}).status_code == 400


def test_unknown_field_400_details_fields(client):
    r = _post(client, "unit", {"name": "x", "bogus": 1})
    assert r.status_code == 400
    assert set(_details(r).get("fields", [])) == {"bogus"}


def test_audit_fields_rejected_as_unknown(client):
    r = _post(client, "unit", {
        "name": "x",
        "created_by": "h", "created_at": "2020-01-01",
        "updated_by": "h", "updated_at": "2020-01-01",
    })
    assert r.status_code == 400
    assert set(_details(r).get("fields", [])) == {
        "created_at", "created_by", "updated_at", "updated_by",
    }


def test_multiple_unknown_fields_full_list(client):
    r = _post(client, "unit", {"name": "x", "bogus2": 2, "bogus1": 1})
    assert r.status_code == 400
    assert set(_details(r).get("fields", [])) == {"bogus1", "bogus2"}


def test_missing_required_400_details_field(client):
    r = _post(client, "unit", {})
    assert r.status_code == 400
    assert _details(r).get("field") == "name"


def test_wrong_type_str_400(client):
    r = _post(client, "unit", {"name": 123})
    assert r.status_code == 400
    assert _details(r).get("field") == "name"


def test_wrong_type_int_400(client):
    r = _post(client, "electrical-implementation", {"name": "E", "core_count": "3"})
    assert r.status_code == 400
    assert _details(r).get("field") == "core_count"


def test_bool_not_accepted_as_int(client):
    r = _post(client, "electrical-implementation", {"name": "E", "core_count": True})
    assert r.status_code == 400
    assert _details(r).get("field") == "core_count"


def test_empty_string_400(client):
    r = _post(client, "unit", {"name": ""})
    assert r.status_code == 400
    assert _details(r).get("field") == "name"


def test_too_long_string_400(client):
    r = _post(client, "unit", {"name": "x" * 51})
    assert r.status_code == 400
    assert _details(r).get("field") == "name"


def test_fk_not_int_400(client, manufacturer):
    r = _post(client, "device-model", {
        "name": "M", "device_type_id": "abc", "manufacturer_id": manufacturer["id"],
    })
    assert r.status_code == 400
    assert _details(r).get("field") == "device_type_id"


def test_fk_bool_400(client, manufacturer):
    r = _post(client, "device-model", {
        "name": "M", "device_type_id": True, "manufacturer_id": manufacturer["id"],
    })
    assert r.status_code == 400
    assert _details(r).get("field") == "device_type_id"


def test_fk_nonexistent_400_details(client, manufacturer):
    r = _post(client, "device-model", {
        "name": "M", "device_type_id": 999999, "manufacturer_id": manufacturer["id"],
    })
    assert r.status_code == 400
    d = _details(r)
    assert d.get("field") == "device_type_id"
    assert d.get("ref") == "device-type"
    assert d.get("id") == 999999


def test_check_violation_400_details_constraint(client):
    r = _post(client, "electrical-implementation", {"name": "E", "core_count": -1})
    assert r.status_code == 400
    assert "constraint" in _details(r)


def test_put_empty_object_400(client):
    created = _post(client, "unit", {"name": "x"}).get_json()
    r = _put(client, "unit", created["id"], {})
    assert r.status_code == 400


@pytest.mark.parametrize("params,field", [
    ({"limit": -1}, "limit"),
    ({"limit": 10001}, "limit"),
    ({"limit": 10**20}, "limit"),
    ({"limit": "abc"}, "limit"),
    ({"limit": "1.5"}, "limit"),
    ({"limit": "1e3"}, "limit"),
    ({"limit": ""}, "limit"),
    ({"limit": "true"}, "limit"),
    ({"limit": "null"}, "limit"),
    ({"offset": -1}, "offset"),
    ({"offset": "abc"}, "offset"),
    ({"offset": "1.5"}, "offset"),
    ({"offset": "1e3"}, "offset"),
    ({"offset": ""}, "offset"),
    ({"offset": "true"}, "offset"),
    ({"offset": "null"}, "offset"),
])
def test_invalid_limit_offset_400(client, params, field):
    r = _list(client, "unit", **params)
    assert r.status_code == 400
    assert _details(r).get("field") == field


def test_post_null_in_required_field_400(client):
    """Q12: null в обязательное → 400, details.field = "name" (ветка «не строка»)."""
    r = _post(client, "unit", {"name": None})
    assert r.status_code == 400
    assert _details(r).get("field") == "name"


def test_put_null_in_required_field_400(client):
    created = _post(client, "unit", {"name": "orig"}).get_json()
    r = _put(client, "unit", created["id"], {"name": None})
    assert r.status_code == 400
    assert _details(r).get("field") == "name"
    assert client.get(f"/api/refs/unit/{created['id']}").get_json()["name"] == "orig"


def test_null_required_vs_unknown_field_order(client):
    """Q12: порядок 3.1 — unknown → null. {"name": null, "bogus": 1} → fields=["bogus"]."""
    r = _post(client, "unit", {"name": None, "bogus": 1})
    assert r.status_code == 400
    assert set(_details(r).get("fields", [])) == {"bogus"}


_BODY_NOT_JSON_CASES = [
    (b'{"name": "x"}',    None,                 "no content type"),
    ('{"name": "x"}',     'text/plain',         "text/plain"),
    ('{not valid',        'application/json',   "malformed"),
    (b'',                 'application/json',   "empty body"),
]


@pytest.mark.parametrize("payload,content_type,case", _BODY_NOT_JSON_CASES)
def test_body_not_json_object_400_post(client, payload, content_type, case):
    kwargs = {"data": payload}
    if content_type is not None:
        kwargs["content_type"] = content_type
    r = client.post("/api/refs/unit", **kwargs)
    assert r.status_code == 400, f"{case}: {r.status_code}"
    body = r.get_json()
    assert isinstance(body, dict) and "error" in body
    assert "JSON" in body["error"], f"{case}: error = {body['error']}"
    if "details" in body:  # details — необязательное по контракту (раздел 3)
        assert isinstance(body["details"], dict)


@pytest.mark.parametrize("payload,content_type,case", _BODY_NOT_JSON_CASES)
def test_body_not_json_object_400_put(client, payload, content_type, case):
    created = _post(client, "unit", {"name": "p"}).get_json()
    kwargs = {"data": payload}
    if content_type is not None:
        kwargs["content_type"] = content_type
    r = client.put(f"/api/refs/unit/{created['id']}", **kwargs)
    assert r.status_code == 400, f"{case}: {r.status_code}"
    body = r.get_json()
    assert isinstance(body, dict) and "error" in body
    assert "JSON" in body["error"]
    if "details" in body:
        assert isinstance(body["details"], dict)


def test_empty_body_differs_from_empty_object(client):
    # 0 байт → 400 «Тело запроса не JSON-объект» (без field)
    empty = client.post("/api/refs/unit", data=b'', content_type='application/json')
    assert empty.status_code == 400
    assert "field" not in (empty.get_json().get("details") or {})
    # {} → 400 «Отсутствует обязательное поле: name» (field="name")
    obj = _post(client, "unit", {})
    assert obj.status_code == 400
    assert _details(obj).get("field") == "name"


def test_json_null_treated_as_not_object(client):
    """Q8: весь body = null → 400 «не JSON-объект» (null не object)."""
    r = client.post("/api/refs/unit", data='null', content_type='application/json')
    assert r.status_code == 400
    body = r.get_json()
    assert "error" in body and "JSON" in body["error"]
    if "details" in body:
        assert isinstance(body["details"], dict)


def test_put_nonexistent_id_404_before_body_400(client):
    """Q8: порядок PUT — get_item (404) до валидации тела (400)."""
    r = client.put("/api/refs/unit/999999", data=b'{not valid',
                   content_type='application/json')
    assert r.status_code == 404


# ============================================================
# 5. Negative — 404
# ============================================================
def test_404_get(client):
    assert client.get("/api/refs/unit/999999").status_code == 404


def test_404_put(client):
    assert _put(client, "unit", 999999, {"name": "x"}).status_code == 404


def test_404_delete(client):
    assert _del(client, "unit", 999999).status_code == 404


_INVALID_URL_IDS = [
    "abc", "1.5", "-1", "0",
    "2147483647",              # ровно max INTEGER — ожидаем 404 (не найдено)
    "2147483648",              # max INTEGER + 1 — ожидаем 500 (overflow)
    "999999999999999999999",
]


@pytest.mark.parametrize("method", ["get", "put", "delete"])
@pytest.mark.parametrize("bad_id", _INVALID_URL_IDS)
def test_invalid_id_in_url_404(client, method, bad_id):
    """Q7: невалидный id в URL → 404 для GET/PUT/DELETE (пробел; 500 — находка)."""
    url = f"/api/refs/unit/{bad_id}"
    if method == "get":
        r = client.get(url)
    elif method == "put":
        r = client.put(url, json={"name": "x"})
    else:
        r = client.delete(url)
    assert r.status_code == 404, f"{method} {url}: {r.status_code}"
    body = r.get_json()
    assert isinstance(body, dict) and "error" in body
    if "details" in body:
        assert isinstance(body["details"], dict)


# ============================================================
# 6. Negative — 409
# ============================================================
def test_unique_duplicate_create_409_details(client):
    _post(client, "unit", {"name": "повтор"})
    r = _post(client, "unit", {"name": "повтор"})
    assert r.status_code == 409
    d = _details(r)
    assert d.get("unique") == ["name"]
    assert d.get("values") == {"name": "повтор"}


def test_unique_duplicate_update_409(client):
    a = _post(client, "unit", {"name": "A"}).get_json()
    _post(client, "unit", {"name": "B"})
    r = _put(client, "unit", a["id"], {"name": "B"})
    assert r.status_code == 409
    d = _details(r)
    assert d.get("unique") == ["name"]
    assert d.get("values") == {"name": "B"}


def test_delete_referenced_409_details_constraint(client, device_type, manufacturer):
    _post(client, "device-model", {
        "name": "M",
        "device_type_id": device_type["id"],
        "manufacturer_id": manufacturer["id"],
    })
    r = _del(client, "device-type", device_type["id"])
    assert r.status_code == 409
    assert "constraint" in _details(r)


def test_partial_update_unique_conflict_full_values_contract(client):
    """
    Q13, решение B. Контракт 3.1: 409 UNIQUE → unique + values.
    Ответ №1: values содержит ВСЕ поля группы (для device-model:
    {name, manufacturer_id}), независимо от того, какие поля переданы в PUT.
    На 9af46ef ОЖИДАЕТСЯ ПАДЕНИЕ: реализация возвращает
    details = {constraint, operation}, без unique/values, с недокументированным
    полем operation.
    """
    dt = _post(client, "device-type", {"name": "DT"}).get_json()
    mf1 = _post(client, "manufacturer", {"name": "M1"}).get_json()
    mf2 = _post(client, "manufacturer", {"name": "M2"}).get_json()
    dm1 = _post(client, "device-model", {
        "name": "Same", "device_type_id": dt["id"], "manufacturer_id": mf1["id"],
    }).get_json()
    _post(client, "device-model", {
        "name": "Same", "device_type_id": dt["id"], "manufacturer_id": mf2["id"],
    })
    r = _put(client, "device-model", dm1["id"], {"manufacturer_id": mf2["id"]})
    assert r.status_code == 409
    d = _details(r)
    assert set(d.get("unique", [])) == {"name", "manufacturer_id"}, d
    assert set(d.get("values", {}).keys()) == {"name", "manufacturer_id"}, d
    assert d["values"]["name"] == "Same"
    assert d["values"]["manufacturer_id"] == mf2["id"]


# ============================================================
# 7. Порядок проверок (3.1)
# ============================================================
def test_unknown_field_checked_before_missing_required(client):
    r = _post(client, "unit", {"bogus": 1})
    assert r.status_code == 400
    assert set(_details(r).get("fields", [])) == {"bogus"}


def test_missing_required_checked_before_type(client):
    r = _post(client, "electrical-implementation", {"core_count": "bad"})
    assert r.status_code == 400
    assert _details(r).get("field") == "name"


def test_type_checked_before_unique(client):
    _post(client, "unit", {"name": "dup"})
    r = _post(client, "unit", {"name": ""})
    assert r.status_code == 400
    assert _details(r).get("field") == "name"


# ============================================================
# 8. Пагинация (2.2 + Q11)
# ============================================================
def test_pagination_tail_offset_plus_limit_exceeds_total(client):
    ids = _seed_units(client, 5)
    r = _list(client, "unit", offset=4, limit=5)
    assert r.status_code == 200
    b = r.get_json()
    assert len(b["items"]) == 1
    assert b["total"] == 5
    assert b["items"][0]["id"] in ids


def test_pagination_offset_equals_total(client):
    _seed_units(client, 5)
    r = _list(client, "unit", offset=5, limit=5)
    assert r.status_code == 200
    b = r.get_json()
    assert b["items"] == []
    assert b["total"] == 5


def test_pagination_limit_offset_combined(client):
    ids = _seed_units(client, 5)
    r = _list(client, "unit", offset=2, limit=2)
    assert r.status_code == 200
    b = r.get_json()
    assert len(b["items"]) == 2
    assert b["total"] == 5
    got = [it["id"] for it in b["items"]]
    assert len(set(got)) == 2
    assert set(got) <= set(ids)


def test_pagination_limit_zero_with_offset(client):
    _seed_units(client, 5)
    r = _list(client, "unit", offset=3, limit=0)
    assert r.status_code == 200
    b = r.get_json()
    assert b["items"] == []
    assert b["total"] == 5


def test_no_limit_offset_returns_all_contract(client):
    """2.2: limit/offset — необязательные; без них все записи.
    Оговорка: на малом N не различает дефолт «без LIMIT» и «≥ N»."""
    _seed_units(client, 5)
    r = _list(client, "unit")
    assert r.status_code == 200
    b = r.get_json()
    assert len(b["items"]) == 5
    assert b["total"] == 5


def test_offset_no_upper_bound_contract(client):
    """2.2: offset — целое ≥ 0, без верхней границы."""
    _seed_units(client, 3)
    r = _list(client, "unit", offset=10**9)
    assert r.status_code == 200
    b = r.get_json()
    assert b["items"] == []
    assert b["total"] == 3


# ============================================================
# 9. Инварианты
# ============================================================
def test_total_independent_of_limit_offset(client):
    _seed_units(client, 5)
    full = _list(client, "unit").get_json()
    limited = _list(client, "unit", limit=1).get_json()
    offset = _list(client, "unit", offset=2).get_json()
    assert full["total"] == limited["total"] == offset["total"] == 5


def test_created_immutable_updated_at_changes(client):
    c = _post(client, "unit", {"name": "u1"}).get_json()
    time.sleep(_DATE_TICK)
    b = _put(client, "unit", c["id"], {"name": "u2"}).get_json()
    assert b["created_at"] == c["created_at"]
    assert b["created_by"] == c["created_by"] == "system"
    assert b["updated_at"] != c["updated_at"]
    assert b["updated_by"] == "system"


def test_put_noop_still_updates_updated_at(client):
    """
    Q4, решение B. Контракт 2.5: «updated_at меняется» — без оговорок.
    На 9af46ef ОЖИДАЕТСЯ ПАДЕНИЕ: no-op PUT не эмитит UPDATE
    (SQLAlchemy identity map), updated_at остаётся прежним.
    sleep(_DATE_TICK) гарантирует смену секунды: падение однозначно
    означает «UPDATE не эмитится», не совпадение секунд.
    """
    c = _post(client, "unit", {"name": "same"}).get_json()
    time.sleep(_DATE_TICK)
    r = _put(client, "unit", c["id"], {"name": "same"})
    assert r.status_code == 200
    assert r.get_json()["updated_at"] != c["updated_at"], (
        "2.5: updated_at должен меняться при любом успешном PUT; "
        "no-op PUT не изменил (зазор > 1 c) — расхождение"
    )


def test_deleted_not_accessible(client):
    c = _post(client, "unit", {"name": "del"}).get_json()
    assert _del(client, "unit", c["id"]).status_code == 204
    assert client.get(f"/api/refs/unit/{c['id']}").status_code == 404
    assert _put(client, "unit", c["id"], {"name": "x"}).status_code == 404
    # 2.6: повторный DELETE → 404 (не идемпотентен в смысле 204).
    assert _del(client, "unit", c["id"]).status_code == 404


# ============================================================
# 10. Частичное обновление (Q13)
# ============================================================
def test_partial_update_device_model_keeps_unset_fields(client, device_type, manufacturer):
    dm = _post(client, "device-model", {
        "name": "M1",
        "device_type_id": device_type["id"],
        "manufacturer_id": manufacturer["id"],
    }).get_json()
    r = _put(client, "device-model", dm["id"], {"name": "M2"})
    assert r.status_code == 200
    b = r.get_json()
    assert b["name"] == "M2"
    assert b["device_type_id"] == device_type["id"]
    assert b["manufacturer_id"] == manufacturer["id"]


def test_partial_update_device_model_fk_only(client, device_type, manufacturer):
    dt2 = _post(client, "device-type", {"name": "DT2"}).get_json()
    dm = _post(client, "device-model", {
        "name": "M1",
        "device_type_id": device_type["id"],
        "manufacturer_id": manufacturer["id"],
    }).get_json()
    r = _put(client, "device-model", dm["id"], {"device_type_id": dt2["id"]})
    assert r.status_code == 200
    b = r.get_json()
    assert b["device_type_id"] == dt2["id"]
    assert b["name"] == "M1"
    assert b["manufacturer_id"] == manufacturer["id"]


def test_partial_update_document_free_combination_200(client):
    _post(client, "document", {
        "doc_type": "паспорт", "number": "1", "revision": "A", "name": "D",
    })
    d = _post(client, "document", {
        "doc_type": "паспорт", "number": "2", "revision": "A", "name": "D2",
    }).get_json()
    r = _put(client, "document", d["id"], {"revision": "B"})
    assert r.status_code == 200
    b = r.get_json()
    assert b["revision"] == "B"
    assert b["doc_type"] == "паспорт"
    assert b["number"] == "2"
    assert b["name"] == "D2"


def test_partial_update_multiple_fields(client, device_type, manufacturer):
    dt2 = _post(client, "device-type", {"name": "DT2"}).get_json()
    dm = _post(client, "device-model", {
        "name": "M1",
        "device_type_id": device_type["id"],
        "manufacturer_id": manufacturer["id"],
    }).get_json()
    r = _put(client, "device-model", dm["id"],
             {"name": "M2", "device_type_id": dt2["id"]})
    assert r.status_code == 200
    b = r.get_json()
    assert b["name"] == "M2"
    assert b["device_type_id"] == dt2["id"]
    assert b["manufacturer_id"] == manufacturer["id"]


def test_partial_update_fk_nonexistent_400(client, device_type, manufacturer):
    dm = _post(client, "device-model", {
        "name": "M",
        "device_type_id": device_type["id"],
        "manufacturer_id": manufacturer["id"],
    }).get_json()
    r = _put(client, "device-model", dm["id"], {"device_type_id": 999999})
    assert r.status_code == 400
    d = _details(r)
    assert d.get("field") == "device_type_id"
    assert d.get("ref") == "device-type"
    assert d.get("id") == 999999


def test_partial_update_null_required_fk_400(client, device_type, manufacturer):
    """null в обязательное FK: ветка present+None+required → только field (Q12)."""
    dm = _post(client, "device-model", {
        "name": "M",
        "device_type_id": device_type["id"],
        "manufacturer_id": manufacturer["id"],
    }).get_json()
    r = _put(client, "device-model", dm["id"], {"device_type_id": None})
    assert r.status_code == 400
    assert _details(r).get("field") == "device_type_id"


# ============================================================
# 11. Пустой справочник (2.2, следствие Q11)
# ============================================================
def test_empty_ref_list(client):
    r = _list(client, "unit")
    assert r.status_code == 200
    b = r.get_json()
    assert b["items"] == []
    assert b["total"] == 0


def test_empty_ref_limit_zero(client):
    r = _list(client, "unit", limit=0)
    assert r.status_code == 200
    b = r.get_json()
    assert b["items"] == []
    assert b["total"] == 0


def test_empty_ref_offset_beyond(client):
    r = _list(client, "unit", offset=5)
    assert r.status_code == 200
    b = r.get_json()
    assert b["items"] == []
    assert b["total"] == 0


# ============================================================
# 12. Характеризация (вне контракта)
# ============================================================
@pytest.mark.parametrize("raw", ["+5", " 5 ", "05", "1_000"])
def test_limit_lenient_integer_forms_characterization(client, raw):
    """Контракт не оговаривает эти формы. 9af46ef принимает как целое."""
    _seed_units(client, 3)
    r = _list(client, "unit", limit=raw)
    assert r.status_code == 200
    assert isinstance(r.get_json()["items"], list)


def test_delete_with_body_ignored(client):
    """Контракт 2.6 про тело DELETE молчит (пробел). 9af46ef игнорирует тело."""
    created = _post(client, "unit", {"name": "del-body"}).get_json()
    r = client.delete(f"/api/refs/unit/{created['id']}",
                      data='{"bogus": 1}', content_type="application/json")
    assert r.status_code == 204
    assert r.data == b""
    assert client.get(f"/api/refs/unit/{created['id']}").status_code == 404


def test_post_nullable_partial_set_key_present_characterization(client):
    """
    Контракт не описывает, присутствует ли ключ nullable-поля в ответе
    при POST с пропущенным полем (2.3 «запись целиком» — неоднозначно).
    9af46ef возвращает ключ со значением null.
    """
    r = _post(client, "room", {"number": "101", "name": "X", "deck": None})
    assert r.status_code == 201
    b = r.get_json()
    assert "construction_area" in b
    assert b["construction_area"] is None
    assert b["deck"] is None