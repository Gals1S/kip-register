"""Тесты уровня 1 для API проектов Register."""

def test_list_projects_empty(client):
    resp = client.get("/api/projects")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["items"] == []
    assert data["total"] == 0

def test_create_project_success(client):
    payload = {"code": "PRJ-001", "name": "Тестовый проект", "tag_prefix": "TST"}
    resp = client.post("/api/projects", json=payload)
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["code"] == "PRJ-001"
    assert data["name"] == "Тестовый проект"
    assert data["tag_prefix"] == "TST"
    assert data["created_by"] == "system"

def test_create_project_missing_name(client):
    resp = client.post("/api/projects", json={"code": "PRJ-002"})
    assert resp.status_code == 400
    assert resp.get_json()["details"]["field"] == "name"

def test_create_project_duplicate_code(client):
    client.post("/api/projects", json={"code": "DUP", "name": "First"})
    resp = client.post("/api/projects", json={"code": "DUP", "name": "Second"})
    assert resp.status_code == 409
    data = resp.get_json()
    assert data["details"]["unique"] == ["code"]
    assert data["details"]["values"]["code"] == "DUP"

def test_get_project_success(client, project):
    resp = client.get(f"/api/projects/{project.id}")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == "TEST-01"
    assert data["name"] == "Тестовый проект"

def test_get_project_not_found(client):
    resp = client.get("/api/projects/99999")
    assert resp.status_code == 404

def test_update_project_success(client, project):
    resp = client.put(f"/api/projects/{project.id}", json={"name": "Обновлённое имя"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["name"] == "Обновлённое имя"
    assert data["code"] == "TEST-01"  # не изменилось

def test_update_project_unknown_fields(client, project):
    resp = client.put(f"/api/projects/{project.id}", json={"unknown": "field"})
    assert resp.status_code == 400
    assert "unknown" in resp.get_json()["details"]["fields"]

def test_update_project_empty_payload(client, project):
    resp = client.put(f"/api/projects/{project.id}", json={})
    assert resp.status_code == 400

def test_delete_project_success(client, project):
    resp = client.delete(f"/api/projects/{project.id}")
    assert resp.status_code == 204
    assert client.get(f"/api/projects/{project.id}").status_code == 404