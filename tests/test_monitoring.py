"""Tests for Stage 9 Live Monitoring endpoints & services."""

from datetime import datetime, timezone

from app.models.camera import Camera, CameraStatus
from app.models.department import Department
from app.models.monitoring import MonitoringEvent, MonitoringEventType
from app.models.student import Student


def test_create_and_list_monitoring_events(client, admin_headers):
    # 1. Record a monitoring event via API
    payload = {
        "camera_id": "CAM_MAIN_GATE",
        "student_code": "STU_TEST_01",
        "event_type": "STUDENT_RECOGNIZED",
        "confidence": 0.95,
        "status": "NORMAL",
        "details": "Student recognized at main gate",
    }
    resp = client.post("/api/v1/monitoring/events", json=payload, headers=admin_headers)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["camera_id"] == "CAM_MAIN_GATE"
    assert data["student_code"] == "STU_TEST_01"
    assert data["event_type"] == "STUDENT_RECOGNIZED"
    assert data["confidence"] == 0.95

    # 2. List monitoring events
    resp = client.get("/api/v1/monitoring/events", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] >= 1
    assert any(item["camera_id"] == "CAM_MAIN_GATE" for item in body["items"])


def test_filter_monitoring_events(client, admin_headers):
    # Create two events with different types
    client.post(
        "/api/v1/monitoring/events",
        json={"camera_id": "CAM_A", "event_type": "ENTRY_DETECTED", "status": "NORMAL"},
        headers=admin_headers,
    )
    client.post(
        "/api/v1/monitoring/events",
        json={"camera_id": "CAM_B", "event_type": "UNKNOWN_FACE_DETECTED", "status": "WARNING"},
        headers=admin_headers,
    )

    # Filter by camera_id
    resp = client.get("/api/v1/monitoring/events?camera_id=CAM_A", headers=admin_headers)
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert all(i["camera_id"] == "CAM_A" for i in items)

    # Filter by event_type
    resp = client.get("/api/v1/monitoring/events?event_type=UNKNOWN_FACE_DETECTED", headers=admin_headers)
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert all(i["event_type"] == "UNKNOWN_FACE_DETECTED" for i in items)


def test_camera_health_updates(client, admin_headers, hod_headers):
    # 1. Create a camera
    cam_resp = client.post(
        "/api/v1/cameras",
        json={
            "camera_identifier": "CAM_HEALTH_01",
            "name": "Classroom 101 Camera",
            "location": "Block A 1st Floor",
            "status": "ONLINE",
        },
        headers=admin_headers,
    )
    assert cam_resp.status_code == 201
    camera_id = cam_resp.json()["id"]

    # 2. Query cameras health overview
    resp = client.get("/api/v1/monitoring/cameras", headers=admin_headers)
    assert resp.status_code == 200
    cameras = resp.json()
    assert any(c["id"] == camera_id for c in cameras)

    # 3. Update status to OFFLINE (should create health event & alert)
    resp = client.post(
        f"/api/v1/monitoring/cameras/{camera_id}/health",
        json={"status": "OFFLINE", "details": "Power loss reported"},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "OFFLINE"

    # Verify alert was created
    alert_resp = client.get(f"/api/v1/alerts?camera_id=CAM_HEALTH_01", headers=admin_headers)
    assert alert_resp.status_code == 200
    alerts = alert_resp.json()["items"]
    assert len(alerts) >= 1
    assert alerts[0]["alert_type"] == "CAMERA_OFFLINE"
    assert alerts[0]["severity"] == "CRITICAL"

    # 4. Get events for this specific camera
    events_resp = client.get(f"/api/v1/monitoring/cameras/CAM_HEALTH_01/events", headers=admin_headers)
    assert events_resp.status_code == 200
    events = events_resp.json()["items"]
    assert len(events) >= 1
    assert events[0]["event_type"] == "CAMERA_OFFLINE"


def test_student_events_and_rbac(client, admin_headers, hod_headers, ca_headers):
    # Setup student in AI_ML dept
    dept_resp = client.get("/api/v1/departments", headers=admin_headers)
    dept_id = dept_resp.json()["items"][0]["id"]

    stu_resp = client.post(
        "/api/v1/students",
        json={
            "student_id": "STU_MON_999",
            "full_name": "Test Student Mon",
            "department_id": dept_id,
        },
        headers=admin_headers,
    )
    assert stu_resp.status_code == 201
    student_db_id = stu_resp.json()["id"]

    # Record event for student
    client.post(
        "/api/v1/monitoring/events",
        json={
            "student_id": student_db_id,
            "student_code": "STU_MON_999",
            "department_id": dept_id,
            "event_type": "CLASSROOM_PRESENCE_DETECTED",
            "status": "NORMAL",
        },
        headers=admin_headers,
    )

    # ADMIN can get student events
    resp = client.get(f"/api/v1/monitoring/students/{student_db_id}/events", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1

    # HOD of same department can get student events
    resp_hod = client.get(f"/api/v1/monitoring/students/{student_db_id}/events", headers=hod_headers)
    assert resp_hod.status_code == 200


def test_unauthenticated_monitoring_access(client):
    assert client.get("/api/v1/monitoring/events").status_code == 401
    assert client.get("/api/v1/monitoring/cameras").status_code == 401
