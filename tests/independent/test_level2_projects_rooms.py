"""Тесты уровня 2 (Black-box) для API проектов и помещений Register.

Файл: tests/test_level2_projects_rooms.py
Проект: KIP_Register
Задание: REG-TASK-TEST-L2-010-project-room-api.md
Источники контракта:
  - REG-CONTRACT-projects.md (08.12.2026)
  - REG-CONTRACT-rooms.md (08.12.2026)

Фокус Уровня 2: граничные значения, негативные сценарии, инварианты,
точное соответствие форматов ошибок контракту. Базовый CRUD (happy-path)
покрыт в tests/test_projects_api.py и tests/test_rooms_api.py и здесь
не дублируется.

Все сущности для проверки инвариантов аудита создаются через POST,
а не через фикстуры session (ответ Q18 управляющего чата: аудит —
заглушки "system" + текущая дата, проверяется только наличие и формат,
не "реальность" записи в БД).

Изоляция тестов — через TRUNCATE ... RESTART IDENTITY CASCADE в
tests/conftest.py (autouse фикстура _clean_tables).
"""

import re
import time
import uuid

import pytest


# ---------------------------------------------------------------------------
# Константы контракта (REG-CONTRACT-projects §6, REG-CONTRACT-rooms §6)
# ---------------------------------------------------------------------------

CODE_MAX = 50
NAME_MAX = 150
TAG_PREFIX_MAX = 20

NUMBER_MAX = 20
ROOM_NAME_MAX = 100
DECK_MAX = 50
CONSTRUCTION_AREA_MAX = 50

# ISO 8601 UTC, микросекунды (ровно 6 цифр), смещение +00:00
# (REG-CONTRACT §1, ответ Q18: проверять формат, не "реальность")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}\+00:00$")

# Ожидаемые ключи в ответах
PROJECT_KEYS = {
    "id", "code", "name", "tag_prefix",
    "created_by", "created_at", "updated_by", "updated_at",
}
ROOM_KEYS = {
    "id", "project_id", "number", "name",
    "deck", "construction_area",
    "required_ip_rating_id", "required_ex_marking_id", "required_climate_rating_id",
    "created_by", "created_at", "updated_by", "updated_at",
}


# ---------------------------------------------------------------------------
# Хелперы
# ---------------------------------------------------------------------------

def _unique_code(prefix: str = "L2P") -> str:
    """Уникальный code проекта в рамках теста."""
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def _unique_room_number() -> str:
    """Уникальный number помещения в рамках теста."""
    return f"R-{uuid.uuid4().hex[:6].upper()}"


def _make_project(client, **overrides) -> dict:
    """Создаёт проект через POST /api/projects, возвращает JSON (201)."""
    payload = {"code": _unique_code(), "name": "Тестовый проект"}
    payload.update(overrides)
    resp = client.post("/api/projects", json=payload)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def _make_room(client, project_id: int, **overrides) -> dict:
    """Создаёт помещение через POST /api/rooms, возвращает JSON (201)."""
    payload = {
        "project_id": project_id,
        "number": _unique_room_number(),
        "name": "Тестовое помещение",
    }
    payload.update(overrides)
    resp = client.post("/api/rooms", json=payload)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def _assert_iso(value: str) -> None:
    """Проверяет, что значение соответствует ISO 8601 UTC контракта."""
    assert ISO_RE.match(value), f"не ISO 8601 UTC: {value!r}"


# ---------------------------------------------------------------------------
# Хелперы для создания узлов (device/cabinet/junction_box) через session.
# API этих сущностей вне объёма задания (REG-TASK-TEST-L2-010 §5).
# Создание через ORM; имена полей — по REG-ARCH-db §6.3, §6.4, §7.1.
# ---------------------------------------------------------------------------

def _make_cabinet(session, project_id: int, room_id: int,
                  designation: str = "CAB-L2"):
    try:
        from kip_register.db.cabinet import Cabinet
    except ImportError:
        from kip_register.db.models import Cabinet
    c = Cabinet(project_id=project_id, designation=designation, room_id=room_id)
    session.add(c)
    session.commit()
    session.refresh(c)
    return c


def _make_junction_box(session, project_id: int, room_id: int,
                       designation: str = "JB-L2"):
    try:
        from kip_register.db.junction_box import JunctionBox
    except ImportError:
        try:
            from kip_register.db.models import JunctionBox
        except ImportError:
            from kip_register.db.models import Junction_box as JunctionBox
    jb = JunctionBox(project_id=project_id, designation=designation,
                     room_id=room_id)
    session.add(jb)
    session.commit()
    session.refresh(jb)
    return jb


def _make_device(session, project_id: int, room_id: int, tag: str = "FT-L2"):
    """Создаёт прибор-черновик, ссылающийся на помещение.

    По REG-ARCH-db §7.1 у device есть NOT NULL аудит-поля; задаём их явно,
    т.к. неизвестно, есть ли в ORM defaults. Если поля в ORM отсутствуют —
    TypeError, что выявит расхождение модели с REG-ARCH-db.
    """
    try:
        from kip_register.db.device import Device
    except ImportError:
        from kip_register.db.models import Device
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    try:
        d = Device(
            project_id=project_id, tag=tag, room_id=room_id,
            created_by="system", created_at=now,
            updated_by="system", updated_at=now,
        )
    except TypeError:
        # В модели нет аудит-полей — пробуем без них
        d = Device(project_id=project_id, tag=tag, room_id=room_id)
    session.add(d)
    session.commit()
    session.refresh(d)
    return d


# ===========================================================================
# Группа 1. Projects — GET /api/projects (список)
# ===========================================================================

class TestProjectsList:
    """GET /api/projects — граничные значения limit/offset."""

    def test_limit_zero_returns_empty_items_full_total(self, client):
        """limit=0: items=[], total=полный count (Q1)."""
        _make_project(client)
        _make_project(client)
        resp = client.get("/api/projects?limit=0")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["items"] == []
        assert data["total"] == 2

    def test_limit_at_max_10000(self, client):
        """limit=10000 — верхняя граница диапазона (Q2)."""
        _make_project(client)
        resp = client.get("/api/projects?limit=10000")
        assert resp.status_code == 200
        assert resp.get_json()["total"] == 1

    @pytest.mark.parametrize("bad_limit", ["10001", "-1", "abc", "1.5", "true"])
    def test_limit_invalid_400(self, client, bad_limit):
        """limit вне диапазона/не int → 400 (Q2–Q6)."""
        resp = client.get(f"/api/projects?limit={bad_limit}")
        assert resp.status_code == 400

    @pytest.mark.parametrize("bad_offset", ["-1", "abc", "1.5", "true"])
    def test_offset_invalid_400(self, client, bad_offset):
        """offset < 0 / не int → 400 (Q3–Q6)."""
        resp = client.get(f"/api/projects?offset={bad_offset}")
        assert resp.status_code == 400

    def test_limit_offset_pagination(self, client):
        """limit=1&offset=1 при 2 проектах: 1 элемент, total=2."""
        _make_project(client)
        _make_project(client)
        resp = client.get("/api/projects?limit=1&offset=1")
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data["items"]) == 1
        assert data["total"] == 2

    def test_offset_beyond_total(self, client):
        """offset=999 при 2 проектах: items=[], total=2."""
        _make_project(client)
        _make_project(client)
        resp = client.get("/api/projects?offset=999")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["items"] == []
        assert data["total"] == 2

    def test_unknown_query_param_ignored(self, client):
        """Неизвестный query-параметр игнорируется (§2.1)."""
        _make_project(client)
        resp = client.get("/api/projects?foo=bar")
        assert resp.status_code == 200
        assert resp.get_json()["total"] == 1

    def test_empty_table_returns_200_empty(self, client):
        """Пустая таблица: items=[], total=0, код 200."""
        resp = client.get("/api/projects")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["items"] == []
        assert data["total"] == 0


# ===========================================================================
# Группа 2. Projects — POST /api/projects
# ===========================================================================

class TestProjectsPost:
    """POST /api/projects — границы, типы, null, unknown, дубликаты."""

    # --- max_length границы ---

    def test_code_exactly_max_length_201(self, client):
        code = "A" * CODE_MAX
        data = _make_project(client, code=code)
        assert data["code"] == code

    def test_code_above_max_length_400(self, client):
        resp = client.post("/api/projects",
                           json={"code": "A" * (CODE_MAX + 1), "name": "N"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "code"

    def test_name_exactly_max_length_201(self, client):
        name = "B" * NAME_MAX
        data = _make_project(client, name=name)
        assert data["name"] == name

    def test_name_above_max_length_400(self, client):
        resp = client.post("/api/projects",
                           json={"code": "C", "name": "B" * (NAME_MAX + 1)})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "name"

    def test_tag_prefix_exactly_max_length_201(self, client):
        tp = "T" * TAG_PREFIX_MAX
        data = _make_project(client, tag_prefix=tp)
        assert data["tag_prefix"] == tp

    def test_tag_prefix_above_max_length_400(self, client):
        resp = client.post("/api/projects",
                           json={"code": "C", "name": "N",
                                 "tag_prefix": "T" * (TAG_PREFIX_MAX + 1)})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "tag_prefix"

    def test_tag_prefix_null_201(self, client):
        """tag_prefix nullable: null → 201, в ответе null."""
        data = _make_project(client, tag_prefix=None)
        assert data["tag_prefix"] is None

    # --- strip-нормализация (§7) ---

    def test_code_with_spaces_stripped(self, client):
        data = _make_project(client, code="  PRJ-001  ")
        assert data["code"] == "PRJ-001"

    def test_code_only_spaces_400(self, client):
        resp = client.post("/api/projects", json={"code": "   ", "name": "N"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "code"

    def test_code_empty_string_400(self, client):
        resp = client.post("/api/projects", json={"code": "", "name": "N"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "code"

    def test_name_with_spaces_stripped(self, client):
        data = _make_project(client, name="  Имя  ")
        assert data["name"] == "Имя"

    def test_tag_prefix_with_spaces_stripped(self, client):
        data = _make_project(client, tag_prefix="  TST  ")
        assert data["tag_prefix"] == "TST"

    # --- null / missing в обязательных ---

    @pytest.mark.parametrize("field", ["code", "name"])
    def test_null_required_400(self, client, field):
        payload = {"code": "C", "name": "N"}
        payload[field] = None
        resp = client.post("/api/projects", json=payload)
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == field

    @pytest.mark.parametrize("field", ["code", "name"])
    def test_missing_required_400(self, client, field):
        payload = {"code": "C", "name": "N"}
        del payload[field]
        resp = client.post("/api/projects", json=payload)
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == field

    # --- неверные типы ---

    @pytest.mark.parametrize("bad_value", [123, True, 1.5, ["list"],
                                           {"k": "v"}])
    def test_code_wrong_type_400(self, client, bad_value):
        resp = client.post("/api/projects",
                           json={"code": bad_value, "name": "N"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "code"

    @pytest.mark.parametrize("bad_value", [123, True, 1.5, ["list"],
                                           {"k": "v"}])
    def test_name_wrong_type_400(self, client, bad_value):
        resp = client.post("/api/projects",
                           json={"code": "C", "name": bad_value})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "name"

    # --- неизвестные поля (§5: отсортированный список) ---

    def test_unknown_single_field_400(self, client):
        resp = client.post("/api/projects",
                           json={"code": "C", "name": "N", "foo": "x"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["fields"] == ["foo"]

    def test_unknown_multiple_fields_sorted_400(self, client):
        """fields — полный отсортированный список (§5)."""
        resp = client.post("/api/projects",
                           json={"code": "C", "name": "N",
                                 "zoo": 1, "foo": 2, "bar": 3})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["fields"] == ["bar", "foo", "zoo"]

    @pytest.mark.parametrize("ro_field",
                             ["id", "created_by", "created_at",
                              "updated_by", "updated_at"])
    def test_readonly_field_in_body_400(self, client, ro_field):
        """Аудит-поля и id не входят в разрешённые (Q10)."""
        payload = {"code": "C", "name": "N", ro_field: "x"}
        resp = client.post("/api/projects", json=payload)
        assert resp.status_code == 400
        assert ro_field in resp.get_json()["details"]["fields"]

    # --- тело не JSON-объект ---

    @pytest.mark.parametrize("raw_body", ["[]", '"hello"', "null", "42",
                                          "true"])
    def test_body_not_json_object_400(self, client, raw_body):
        resp = client.post("/api/projects",
                           data=raw_body, content_type="application/json")
        assert resp.status_code == 400

    # --- дубликаты (§5, §7) ---

    def test_duplicate_code_409(self, client):
        code = _unique_code()
        client.post("/api/projects", json={"code": code, "name": "First"})
        resp = client.post("/api/projects",
                           json={"code": code, "name": "Second"})
        assert resp.status_code == 409
        data = resp.get_json()
        assert data["details"]["unique"] == ["code"]
        assert data["details"]["values"]["code"] == code

    def test_duplicate_code_with_strip_409(self, client):
        """strip до проверки уникальности; values.code — нормализованное."""
        client.post("/api/projects", json={"code": "DUP", "name": "First"})
        resp = client.post("/api/projects",
                           json={"code": "  DUP  ", "name": "Second"})
        assert resp.status_code == 409
        assert resp.get_json()["details"]["values"]["code"] == "DUP"

    # --- инварианты аудита (Q18: только наличие и формат) ---

    def test_audit_fields_present(self, client):
        data = _make_project(client)
        assert set(data.keys()) == PROJECT_KEYS

    def test_audit_created_by_updated_by_system(self, client):
        data = _make_project(client)
        assert data["created_by"] == "system"
        assert data["updated_by"] == "system"

    def test_audit_created_at_equals_updated_at_on_create(self, client):
        """§7: created_at = updated_at при создании (характеризационно)."""
        data = _make_project(client)
        assert data["created_at"] == data["updated_at"]

    def test_audit_iso_format(self, client):
        data = _make_project(client)
        _assert_iso(data["created_at"])
        _assert_iso(data["updated_at"])

    def test_id_is_positive_int(self, client):
        data = _make_project(client)
        assert isinstance(data["id"], int)
        assert data["id"] > 0


# ===========================================================================
# Группа 3. Projects — GET /api/projects/<id>
# ===========================================================================

class TestProjectsGetById:
    """GET /api/projects/<id> — граничные id, структура ответа."""

    @pytest.mark.parametrize("bad_id", ["0", "-1", "abc",
                                        "99999999999"])  # вне INTEGER
    def test_not_found_404(self, client, bad_id):
        resp = client.get(f"/api/projects/{bad_id}")
        assert resp.status_code == 404

    def test_structure_full_object(self, client):
        data = _make_project(client, tag_prefix="TST")
        resp = client.get(f"/api/projects/{data['id']}")
        assert resp.status_code == 200
        assert set(resp.get_json().keys()) == PROJECT_KEYS
        assert resp.get_json()["id"] == data["id"]


# ===========================================================================
# Группа 4. Projects — PUT /api/projects/<id>
# ===========================================================================

class TestProjectsPut:
    """PUT /api/projects/<id> — частичное обновление, негативные, инварианты."""

    def test_empty_body_400(self, client):
        proj = _make_project(client)
        resp = client.put(f"/api/projects/{proj['id']}", json={})
        assert resp.status_code == 400

    @pytest.mark.parametrize("field", ["code", "name"])
    def test_null_required_400(self, client, field):
        proj = _make_project(client)
        resp = client.put(f"/api/projects/{proj['id']}",
                          json={field: None})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == field

    def test_tag_prefix_null_clears(self, client):
        """tag_prefix nullable: PUT с null очищает."""
        proj = _make_project(client, tag_prefix="TST")
        resp = client.put(f"/api/projects/{proj['id']}",
                          json={"tag_prefix": None})
        assert resp.status_code == 200
        assert resp.get_json()["tag_prefix"] is None

    def test_no_op_changes_updated_at(self, client):
        """§4: updated_at меняется при no-op (Q11: проверяем !=, не >)."""
        proj = _make_project(client, name="Имя")
        old_updated = proj["updated_at"]
        time.sleep(0.01)
        resp = client.put(f"/api/projects/{proj['id']}", json={"name": "Имя"})
        assert resp.status_code == 200
        assert resp.get_json()["updated_at"] != old_updated

    def test_updated_by_system_after_put(self, client):
        proj = _make_project(client)
        resp = client.put(f"/api/projects/{proj['id']}",
                          json={"name": "Новое"})
        assert resp.status_code == 200
        assert resp.get_json()["updated_by"] == "system"

    def test_unknown_single_field_400(self, client):
        proj = _make_project(client)
        resp = client.put(f"/api/projects/{proj['id']}",
                          json={"foo": "x"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["fields"] == ["foo"]

    def test_unknown_multiple_fields_sorted_400(self, client):
        proj = _make_project(client)
        resp = client.put(f"/api/projects/{proj['id']}",
                          json={"zoo": 1, "foo": 2})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["fields"] == ["foo", "zoo"]

    def test_body_array_400(self, client):
        proj = _make_project(client)
        resp = client.put(f"/api/projects/{proj['id']}",
                          data="[]", content_type="application/json")
        assert resp.status_code == 400

    def test_code_above_max_length_400(self, client):
        proj = _make_project(client)
        resp = client.put(f"/api/projects/{proj['id']}",
                          json={"code": "A" * (CODE_MAX + 1)})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "code"

    def test_code_only_spaces_400(self, client):
        proj = _make_project(client)
        resp = client.put(f"/api/projects/{proj['id']}",
                          json={"code": "   "})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "code"

    def test_name_with_spaces_stripped(self, client):
        proj = _make_project(client)
        resp = client.put(f"/api/projects/{proj['id']}",
                          json={"name": "  Новое  "})
        assert resp.status_code == 200
        assert resp.get_json()["name"] == "Новое"

    def test_put_nonexistent_id_404(self, client):
        resp = client.put("/api/projects/99999", json={"name": "X"})
        assert resp.status_code == 404

    def test_put_id_outside_integer_404(self, client):
        resp = client.put("/api/projects/99999999999", json={"name": "X"})
        assert resp.status_code == 404

    def test_put_noninteger_id_404(self, client):
        resp = client.put("/api/projects/abc", json={"name": "X"})
        assert resp.status_code == 404

    @pytest.mark.parametrize("ro_field",
                             ["id", "created_by", "created_at",
                              "updated_by", "updated_at"])
    def test_put_readonly_field_in_body_400(self, client, ro_field):
        """Аудит-поля и id в PUT — unknown fields (Q10)."""
        proj = _make_project(client)
        resp = client.put(f"/api/projects/{proj['id']}",
                          json={ro_field: "x"})
        assert resp.status_code == 400
        assert ro_field in resp.get_json()["details"]["fields"]


# ===========================================================================
# Группа 5. Projects — DELETE /api/projects/<id>
# ===========================================================================

class TestProjectsDelete:
    """DELETE /api/projects/<id> — 404, повторное, каскад."""

    def test_delete_nonexistent_404(self, client):
        resp = client.delete("/api/projects/99999")
        assert resp.status_code == 404

    def test_delete_id_outside_integer_404(self, client):
        resp = client.delete("/api/projects/99999999999")
        assert resp.status_code == 404

    def test_delete_twice_second_404(self, client):
        proj = _make_project(client)
        assert client.delete(f"/api/projects/{proj['id']}").status_code == 204
        assert client.delete(f"/api/projects/{proj['id']}").status_code == 404

    def test_delete_cascades_to_rooms(self, client):
        """§7: удаление project каскадно удаляет rooms (ON DELETE CASCADE)."""
        proj = _make_project(client)
        _make_room(client, proj["id"])
        _make_room(client, proj["id"])
        resp = client.delete(f"/api/projects/{proj['id']}")
        assert resp.status_code == 204
        # После удаления проекта — rooms по его project_id: total=0
        resp = client.get(f"/api/rooms?project_id={proj['id']}")
        assert resp.status_code == 200
        assert resp.get_json()["total"] == 0


# ===========================================================================
# Группа 6. Rooms — GET /api/rooms (список)
# ===========================================================================

class TestRoomsList:
    """GET /api/rooms — limit/offset/project_id границы."""

    def test_limit_zero_returns_empty_items_full_total(self, client, project):
        _make_room(client, project.id)
        _make_room(client, project.id)
        resp = client.get("/api/rooms?limit=0")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["items"] == []
        assert data["total"] == 2

    def test_limit_at_max_10000(self, client, project):
        _make_room(client, project.id)
        resp = client.get("/api/rooms?limit=10000")
        assert resp.status_code == 200
        assert resp.get_json()["total"] == 1

    @pytest.mark.parametrize("bad_limit", ["10001", "-1", "abc", "1.5",
                                           "true"])
    def test_limit_invalid_400(self, client, bad_limit):
        resp = client.get(f"/api/rooms?limit={bad_limit}")
        assert resp.status_code == 400

    def test_filter_by_existing_project(self, client, project):
        _make_room(client, project.id)
        resp = client.get(f"/api/rooms?project_id={project.id}")
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data["items"]) == 1
        assert data["total"] == 1
        assert data["items"][0]["project_id"] == project.id

    def test_filter_by_nonexistent_project_returns_empty(self, client):
        """project_id=99999 — нет проекта; items=[], total=0 (не 404)."""
        resp = client.get("/api/rooms?project_id=99999")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["items"] == []
        assert data["total"] == 0

    def test_project_id_bool_400(self, client):
        resp = client.get("/api/rooms?project_id=true")
        assert resp.status_code == 400

    def test_pagination(self, client, project):
        _make_room(client, project.id)
        _make_room(client, project.id)
        resp = client.get(f"/api/rooms?project_id={project.id}"
                          f"&limit=1&offset=1")
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data["items"]) == 1
        assert data["total"] == 2

    def test_unknown_query_param_ignored(self, client, project):
        _make_room(client, project.id)
        resp = client.get("/api/rooms?foo=bar")
        assert resp.status_code == 200
        assert resp.get_json()["total"] == 1


# ===========================================================================
# Группа 7. Rooms — POST /api/rooms
# ===========================================================================

class TestRoomsPost:
    """POST /api/rooms — границы, типы, FK, immutable, дубликаты, аудит."""

    # --- max_length границы ---

    def test_number_exactly_max_length_201(self, client, project):
        data = _make_room(client, project.id, number="N" * NUMBER_MAX)
        assert data["number"] == "N" * NUMBER_MAX

    def test_number_above_max_length_400(self, client, project):
        resp = client.post("/api/rooms", json={
            "project_id": project.id,
            "number": "N" * (NUMBER_MAX + 1), "name": "Name"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "number"

    def test_name_exactly_max_length_201(self, client, project):
        data = _make_room(client, project.id, name="M" * ROOM_NAME_MAX)
        assert data["name"] == "M" * ROOM_NAME_MAX

    def test_name_above_max_length_400(self, client, project):
        resp = client.post("/api/rooms", json={
            "project_id": project.id,
            "number": "101", "name": "M" * (ROOM_NAME_MAX + 1)})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "name"

    def test_deck_exactly_max_length_201(self, client, project):
        data = _make_room(client, project.id, deck="D" * DECK_MAX)
        assert data["deck"] == "D" * DECK_MAX

    def test_deck_above_max_length_400(self, client, project):
        resp = client.post("/api/rooms", json={
            "project_id": project.id,
            "number": "101", "name": "Name",
            "deck": "D" * (DECK_MAX + 1)})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "deck"

    def test_construction_area_above_max_length_400(self, client, project):
        resp = client.post("/api/rooms", json={
            "project_id": project.id,
            "number": "101", "name": "Name",
            "construction_area": "A" * (CONSTRUCTION_AREA_MAX + 1)})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "construction_area"

    # --- strip-нормализация ---

    def test_number_with_spaces_stripped(self, client, project):
        data = _make_room(client, project.id, number="  101  ")
        assert data["number"] == "101"

    def test_deck_with_spaces_stripped(self, client, project):
        data = _make_room(client, project.id, deck="  Палуба  ")
        assert data["deck"] == "Палуба"

    def test_number_only_spaces_400(self, client, project):
        resp = client.post("/api/rooms", json={
            "project_id": project.id, "number": "   ", "name": "Name"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "number"

    # --- null / missing в обязательных ---

    @pytest.mark.parametrize("field",
                             ["project_id", "number", "name"])
    def test_null_required_400(self, client, project, field):
        payload = {"project_id": project.id, "number": "101", "name": "Name"}
        payload[field] = None
        resp = client.post("/api/rooms", json=payload)
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == field

    @pytest.mark.parametrize("field",
                             ["project_id", "number", "name"])
    def test_missing_required_400(self, client, project, field):
        payload = {"project_id": project.id, "number": "101", "name": "Name"}
        del payload[field]
        resp = client.post("/api/rooms", json=payload)
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == field

    # --- FK валидация ---

    def test_project_id_bool_400(self, client):
        resp = client.post("/api/rooms", json={
            "project_id": True, "number": "101", "name": "Name"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "project_id"

    def test_project_id_string_400(self, client):
        resp = client.post("/api/rooms", json={
            "project_id": "abc", "number": "101", "name": "Name"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "project_id"

    def test_project_id_nonexistent_400(self, client):
        """FK на несуществующий проект → 400, field (Q8)."""
        resp = client.post("/api/rooms", json={
            "project_id": 99999, "number": "101", "name": "Name"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "project_id"

    def test_required_ip_rating_bool_400(self, client, project):
        resp = client.post("/api/rooms", json={
            "project_id": project.id, "number": "101", "name": "Name",
            "required_ip_rating_id": True})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "required_ip_rating_id"

    def test_required_ip_rating_nonexistent_400(self, client, project):
        """FK на несуществующий ip-rating → 400, field (Q8)."""
        resp = client.post("/api/rooms", json={
            "project_id": project.id, "number": "101", "name": "Name",
            "required_ip_rating_id": 99999})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "required_ip_rating_id"

    def test_required_ip_rating_valid_fk_201(self, client, project, refs_set):
        data = _make_room(client, project.id,
                          required_ip_rating_id=refs_set["ip-rating"])
        assert data["required_ip_rating_id"] == refs_set["ip-rating"]

    def test_required_ip_rating_null_201(self, client, project):
        """required_ip_rating_id nullable: null → 201."""
        data = _make_room(client, project.id, required_ip_rating_id=None)
        assert data["required_ip_rating_id"] is None

    # --- immutable при создании (deck/construction_area можно задать) ---

    def test_deck_and_construction_area_set_on_create(self, client, project):
        """deck/construction_area можно задать при создании (§4)."""
        data = _make_room(client, project.id,
                          deck="Главная палуба",
                          construction_area="Район А")
        assert data["deck"] == "Главная палуба"
        assert data["construction_area"] == "Район А"

    # --- дубликаты (project_id, number) ---

    def test_duplicate_number_in_same_project_409(self, client, project):
        _make_room(client, project.id, number="DUP")
        resp = client.post("/api/rooms", json={
            "project_id": project.id, "number": "DUP", "name": "Second"})
        assert resp.status_code == 409
        data = resp.get_json()
        assert data["details"]["unique"] == ["project_id", "number"]
        assert data["details"]["values"]["number"] == "DUP"
        assert data["details"]["values"]["project_id"] == project.id

    def test_duplicate_number_with_strip_409(self, client, project):
        """§7: strip до проверки уникальности; values.number — нормализованное."""
        _make_room(client, project.id, number="DUP")
        resp = client.post("/api/rooms", json={
            "project_id": project.id, "number": "  DUP  ", "name": "Second"})
        assert resp.status_code == 409
        assert resp.get_json()["details"]["values"]["number"] == "DUP"

    def test_same_number_in_different_projects_201(self, client):
        """§7: тот же number в другом проекте → 201."""
        proj1 = _make_project(client)
        proj2 = _make_project(client)
        _make_room(client, proj1["id"], number="101")
        resp = client.post("/api/rooms", json={
            "project_id": proj2["id"], "number": "101", "name": "Second"})
        assert resp.status_code == 201

    # --- неизвестные поля / не-JSON-объект ---

    def test_unknown_field_400(self, client, project):
        resp = client.post("/api/rooms", json={
            "project_id": project.id, "number": "101", "name": "Name",
            "foo": "x"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["fields"] == ["foo"]

    def test_body_array_400(self, client):
        resp = client.post("/api/rooms",
                           data="[]", content_type="application/json")
        assert resp.status_code == 400

    @pytest.mark.parametrize("ro_field",
                             ["id", "created_by", "created_at",
                              "updated_by", "updated_at"])
    def test_readonly_field_in_body_400(self, client, project, ro_field):
        payload = {"project_id": project.id, "number": "101", "name": "Name",
                   ro_field: "x"}
        resp = client.post("/api/rooms", json=payload)
        assert resp.status_code == 400
        assert ro_field in resp.get_json()["details"]["fields"]

    # --- инварианты аудита (Q18: только наличие и формат) ---

    def test_audit_fields_present(self, client, project):
        data = _make_room(client, project.id)
        assert set(data.keys()) == ROOM_KEYS

    def test_audit_created_by_updated_by_system(self, client, project):
        data = _make_room(client, project.id)
        assert data["created_by"] == "system"
        assert data["updated_by"] == "system"

    def test_audit_created_at_equals_updated_at_on_create(self, client,
                                                          project):
        data = _make_room(client, project.id)
        assert data["created_at"] == data["updated_at"]

    def test_audit_iso_format(self, client, project):
        data = _make_room(client, project.id)
        _assert_iso(data["created_at"])
        _assert_iso(data["updated_at"])

    def test_default_nulls_for_optional_fields(self, client, project):
        """deck/construction_area/required_* — nullable, по умолчанию null."""
        data = _make_room(client, project.id)
        assert data["deck"] is None
        assert data["construction_area"] is None
        assert data["required_ip_rating_id"] is None
        assert data["required_ex_marking_id"] is None
        assert data["required_climate_rating_id"] is None


# ===========================================================================
# Группа 8. Rooms — GET /api/rooms/<id>
# ===========================================================================

class TestRoomsGetById:
    """GET /api/rooms/<id> — граничные id."""

    @pytest.mark.parametrize("bad_id", ["0", "-1", "abc", "99999999999"])
    def test_not_found_404(self, client, bad_id):
        resp = client.get(f"/api/rooms/{bad_id}")
        assert resp.status_code == 404

    def test_structure_full_object(self, client, project):
        data = _make_room(client, project.id, deck="D",
                          construction_area="A")
        resp = client.get(f"/api/rooms/{data['id']}")
        assert resp.status_code == 200
        assert set(resp.get_json().keys()) == ROOM_KEYS


# ===========================================================================
# Группа 9. Rooms — PUT /api/rooms/<id>
# ===========================================================================

class TestRoomsPut:
    """PUT /api/rooms/<id> — immutable поля, null, типы, инварианты."""

    def test_empty_body_400(self, client, project):
        room = _make_room(client, project.id)
        resp = client.put(f"/api/rooms/{room['id']}", json={})
        assert resp.status_code == 400

    # --- immutable deck/construction_area (Q12, Q13) ---

    def test_put_deck_change_400(self, client, project):
        room = _make_room(client, project.id, deck="Старая")
        resp = client.put(f"/api/rooms/{room['id']}", json={"deck": "Новая"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "deck"

    def test_put_construction_area_change_400(self, client, project):
        room = _make_room(client, project.id, construction_area="Старый")
        resp = client.put(f"/api/rooms/{room['id']}",
                          json={"construction_area": "Новый"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "construction_area"

    def test_put_deck_same_value_still_400(self, client, project):
        """Любое появление deck в PUT → 400 (Q12)."""
        room = _make_room(client, project.id, deck="Палуба")
        resp = client.put(f"/api/rooms/{room['id']}",
                          json={"deck": "Палуба"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "deck"

    def test_put_deck_null_still_400(self, client, project):
        """deck=null в PUT → 400 (immutable даже в null, Q13)."""
        room = _make_room(client, project.id, deck="Палуба")
        resp = client.put(f"/api/rooms/{room['id']}", json={"deck": None})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "deck"

    # --- null в обязательных ---

    @pytest.mark.parametrize("field", ["number", "name"])
    def test_null_required_400(self, client, project, field):
        room = _make_room(client, project.id)
        resp = client.put(f"/api/rooms/{room['id']}",
                          json={field: None})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == field

    # --- no-op и аудит ---

    def test_no_op_changes_updated_at(self, client, project):
        """§4: updated_at меняется при no-op (Q11: !=, не >)."""
        room = _make_room(client, project.id, name="Имя")
        old_updated = room["updated_at"]
        time.sleep(0.01)
        resp = client.put(f"/api/rooms/{room['id']}", json={"name": "Имя"})
        assert resp.status_code == 200
        assert resp.get_json()["updated_at"] != old_updated

    def test_updated_by_system_after_put(self, client, project):
        room = _make_room(client, project.id)
        resp = client.put(f"/api/rooms/{room['id']}",
                          json={"name": "Новое"})
        assert resp.status_code == 200
        assert resp.get_json()["updated_by"] == "system"

    # --- nullable FK: очистка и установка ---

    def test_put_required_ip_rating_null_clears(self, client, project,
                                                refs_set):
        room = _make_room(client, project.id,
                          required_ip_rating_id=refs_set["ip-rating"])
        resp = client.put(f"/api/rooms/{room['id']}",
                          json={"required_ip_rating_id": None})
        assert resp.status_code == 200
        assert resp.get_json()["required_ip_rating_id"] is None

    def test_put_required_ip_rating_valid(self, client, project, refs_set):
        room = _make_room(client, project.id)
        resp = client.put(f"/api/rooms/{room['id']}",
                          json={"required_ip_rating_id": refs_set["ip-rating"]})
        assert resp.status_code == 200
        assert resp.get_json()["required_ip_rating_id"] == refs_set["ip-rating"]

    def test_put_required_ip_rating_nonexistent_400(self, client, project):
        room = _make_room(client, project.id)
        resp = client.put(f"/api/rooms/{room['id']}",
                          json={"required_ip_rating_id": 99999})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "required_ip_rating_id"

    # --- неизвестные поля / не-JSON-объект ---

    def test_unknown_field_400(self, client, project):
        room = _make_room(client, project.id)
        resp = client.put(f"/api/rooms/{room['id']}", json={"foo": "x"})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["fields"] == ["foo"]

    def test_body_array_400(self, client, project):
        room = _make_room(client, project.id)
        resp = client.put(f"/api/rooms/{room['id']}",
                          data="[]", content_type="application/json")
        assert resp.status_code == 400

    # --- длина и strip ---

    def test_number_above_max_length_400(self, client, project):
        room = _make_room(client, project.id)
        resp = client.put(f"/api/rooms/{room['id']}",
                          json={"number": "N" * (NUMBER_MAX + 1)})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "number"

    def test_number_only_spaces_400(self, client, project):
        room = _make_room(client, project.id)
        resp = client.put(f"/api/rooms/{room['id']}",
                          json={"number": "   "})
        assert resp.status_code == 400
        assert resp.get_json()["details"]["field"] == "number"

    def test_name_with_spaces_stripped(self, client, project):
        room = _make_room(client, project.id)
        resp = client.put(f"/api/rooms/{room['id']}",
                          json={"name": "  Новое  "})
        assert resp.status_code == 200
        assert resp.get_json()["name"] == "Новое"

    # --- 404 на несуществующий ---

    def test_put_nonexistent_id_404(self, client):
        resp = client.put("/api/rooms/99999", json={"name": "X"})
        assert resp.status_code == 404

    def test_put_id_outside_integer_404(self, client):
        resp = client.put("/api/rooms/99999999999", json={"name": "X"})
        assert resp.status_code == 404

    def test_put_noninteger_id_404(self, client):
        resp = client.put("/api/rooms/abc", json={"name": "X"})
        assert resp.status_code == 404

    # --- immutable project_id? По контракту project_id — обязательное поле
    # создания, поведение при PUT не указано явно. Тест не пишем — открытый
    # вопрос (см. отчёт, REG-GAP-002). ---


# ===========================================================================
# Группа 10. Rooms — DELETE /api/rooms/<id>
# ===========================================================================

class TestRoomsDelete:
    """DELETE /api/rooms/<id> — 404, повторное, in_use по 3 типам узлов."""

    def test_delete_nonexistent_404(self, client):
        resp = client.delete("/api/rooms/99999")
        assert resp.status_code == 404

    def test_delete_id_outside_integer_404(self, client):
        resp = client.delete("/api/rooms/99999999999")
        assert resp.status_code == 404

    def test_delete_twice_second_404(self, client, project):
        room = _make_room(client, project.id)
        assert client.delete(f"/api/rooms/{room['id']}").status_code == 204
        assert client.delete(f"/api/rooms/{room['id']}").status_code == 404

    def test_delete_in_use_by_cabinet_409(self, client, session, project):
        """§5: удаление помещения, на которое ссылается cabinet → 409 in_use."""
        room = _make_room(client, project.id)
        _make_cabinet(session, project.id, room["id"])
        resp = client.delete(f"/api/rooms/{room['id']}")
        assert resp.status_code == 409
        data = resp.get_json()
        # §5: details содержит code: "in_use" и message
        details = data.get("details", data)
        assert details.get("code") == "in_use"

    def test_delete_in_use_by_junction_box_409(self, client, session, project):
        """§5: удаление помещения, на которое ссылается junction_box → 409."""
        room = _make_room(client, project.id)
        _make_junction_box(session, project.id, room["id"])
        resp = client.delete(f"/api/rooms/{room['id']}")
        assert resp.status_code == 409
        data = resp.get_json()
        details = data.get("details", data)
        assert details.get("code") == "in_use"

    def test_delete_in_use_by_device_409(self, client, session, project):
        """§5: удаление помещения, на которое ссылается device → 409."""
        room = _make_room(client, project.id)
        _make_device(session, project.id, room["id"])
        resp = client.delete(f"/api/rooms/{room['id']}")
        assert resp.status_code == 409
        data = resp.get_json()
        details = data.get("details", data)
        assert details.get("code") == "in_use"
