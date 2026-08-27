"""Tests for the Department API endpoints (including authorization)."""


def test_create_department(client, admin_headers):
    resp = client.post(
        "/api/v1/departments",
        headers=admin_headers,
        json={"name": "Mechanical Engineering", "code": "ME"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Mechanical Engineering"
    assert data["code"] == "ME"
    assert data["is_active"] is True
    assert data["id"] > 0


def test_create_department_requires_admin(client, hod_headers):
    resp = client.post(
        "/api/v1/departments",
        headers=hod_headers,
        json={"name": "Mechanical Engineering", "code": "ME"},
    )
    assert resp.status_code == 403


def test_list_departments(client, admin_headers):
    client.post("/api/v1/departments", headers=admin_headers, json={"name": "CSE", "code": "CSE2"})
    client.post("/api/v1/departments", headers=admin_headers, json={"name": "IT", "code": "IT"})
    resp = client.get("/api/v1/departments", headers=admin_headers)
    assert resp.status_code == 200
    codes = {d["code"] for d in resp.json()["items"]}
    assert {"IT", "CSE2"} <= codes


def test_get_department_by_id(client, admin_headers):
    created = client.post(
        "/api/v1/departments",
        headers=admin_headers,
        json={"name": "Mechanical Engineering", "code": "MECH"},
    ).json()
    resp = client.get(f"/api/v1/departments/{created['id']}", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["code"] == "MECH"


def test_get_department_not_found(client, admin_headers):
    resp = client.get("/api/v1/departments/9999", headers=admin_headers)
    assert resp.status_code == 404


def test_duplicate_department_code_fails(client, admin_headers):
    payload = {"name": "Mechanical Engineering", "code": "MECH"}
    assert client.post("/api/v1/departments", headers=admin_headers, json=payload).status_code == 201
    resp = client.post("/api/v1/departments", headers=admin_headers, json=payload)
    assert resp.status_code == 409