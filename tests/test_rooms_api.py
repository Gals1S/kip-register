"""Тесты уровня 1 для API помещений Register."""

def test_list_rooms_empty(client):
    resp = client.get("/api/rooms")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["items"] == []
    assert data["total"] == 0

def test_create_room_success(client, project):
    payload = {
        "project_id": project.id,
        "number": "101",
        "name": "Аппаратная",
        "deck": "Главная палуба"
    }
    resp = client.post("/api/rooms", json=payload)
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["number"] == "101"
    assert data["name"] == "Аппаратная"
    assert data["deck"] == "Главная палуба"
    assert data["created_by"] == "system"

def test_create_room_missing_name(client, project):
    resp = client.post("/api/rooms", json={"project_id": project.id, "number": "102"})
    assert resp.status_code == 400
    assert resp.get_json()["details"]["field"] == "name"

def test_create_room_duplicate_number(client, project):
    client.post("/api/rooms", json={"project_id": project.id, "number": "DUP", "name": "First"})
    resp = client.post("/api/rooms", json={"project_id": project.id, "number": "DUP", "name": "Second"})
    assert resp.status_code == 409
    data = resp.get_json()
    assert data["details"]["unique"] == ["project_id", "number"]
    assert data["details"]["values"]["number"] == "DUP"

def test_get_room_success(client, room):
    resp = client.get(f"/api/rooms/{room.id}")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["number"] == "101"
    assert data["name"] == "Аппаратная"

def test_get_room_not_found(client):
    resp = client.get("/api/rooms/99999")
    assert resp.status_code == 404

def test_update_room_success(client, room):
    resp = client.put(f"/api/rooms/{room.id}", json={"name": "Обновлённая аппаратная"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["name"] == "Обновлённая аппаратная"
    assert data["number"] == "101"

def test_update_room_immutable_field(client, room):
    resp = client.put(f"/api/rooms/{room.id}", json={"deck": "Новая палуба"})
    assert resp.status_code == 400
    assert resp.get_json()["details"]["field"] == "deck"

def test_update_room_unknown_fields(client, room):
    resp = client.put(f"/api/rooms/{room.id}", json={"unknown": "field"})
    assert resp.status_code == 400
    assert "unknown" in resp.get_json()["details"]["fields"]

def test_update_room_empty_payload(client, room):
    resp = client.put(f"/api/rooms/{room.id}", json={})
    assert resp.status_code == 400

def test_delete_room_success(client, room):
    resp = client.delete(f"/api/rooms/{room.id}")
    assert resp.status_code == 204
    assert client.get(f"/api/rooms/{room.id}").status_code == 404