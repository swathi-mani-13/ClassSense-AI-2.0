"""Tests for Stage 9 Alert Management endpoints & services."""

from sqlalchemy import select

from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertType
from app.models.audit import AuditLog
from app.models.department import Department
from app.models.user import User
from app.services.monitoring_service import (
    check_conflicting_locations,
    check_low_attendance_threshold,
    check_rapid_repeat_detections,
)


def test_alert_lifecycle(client, admin_headers, hod_headers):
    # 1. Trigger an alert by recording an UNKNOWN_FACE_DETECTED monitoring event
    event_payload = {
        "camera_id": "CAM_ENTRANCE",
        "event_type": "UNKNOWN_FACE_DETECTED",
        "status": "WARNING",
        "details": "Unrecognized person detected near laboratory entrance",
    }
    event_resp = client.post("/api/v1/monitoring/events", json=event_payload, headers=admin_headers)
    assert event_resp.status_code == 201

    # 2. List alerts as ADMIN
    alerts_resp = client.get("/api/v1/alerts", headers=admin_headers)
    assert alerts_resp.status_code == 200
    items = alerts_resp.json()["items"]
    assert len(items) >= 1
    alert_id = items[0]["id"]
    assert items[0]["status"] == "OPEN"
    assert items[0]["alert_type"] == "UNKNOWN_FACE"

    # 3. Get single alert details
    detail_resp = client.get(f"/api/v1/alerts/{alert_id}", headers=admin_headers)
    assert detail_resp.status_code == 200
    assert detail_resp.json()["id"] == alert_id

    # 4. Acknowledge the alert as HOD
    ack_resp = client.post(f"/api/v1/alerts/{alert_id}/acknowledge", headers=hod_headers)
    assert ack_resp.status_code == 200
    ack_data = ack_resp.json()
    assert ack_data["status"] == "ACKNOWLEDGED"
    assert ack_data["acknowledged_at"] is not None
    assert ack_data["acknowledged_by"] is not None

    # 5. Resolve the alert as HOD
    res_resp = client.post(f"/api/v1/alerts/{alert_id}/resolve", headers=hod_headers)
    assert res_resp.status_code == 200
    res_data = res_resp.json()
    assert res_data["status"] == "RESOLVED"
    assert res_data["resolved_at"] is not None
    assert res_data["resolved_by"] is not None


def test_filter_alerts(client, admin_headers):
    # Trigger CRITICAL and INFO events
    client.post(
        "/api/v1/monitoring/events",
        json={"camera_id": "CAM_CRIT", "event_type": "CAMERA_OFFLINE", "status": "ALERT", "details": "Down"},
        headers=admin_headers,
    )
    client.post(
        "/api/v1/monitoring/events",
        json={"camera_id": "CAM_INFO", "event_type": "DUPLICATE_DETECTION", "status": "NORMAL", "details": "Dup"},
        headers=admin_headers,
    )

    # Filter by severity CRITICAL
    resp = client.get("/api/v1/alerts?severity=CRITICAL", headers=admin_headers)
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert all(i["severity"] == "CRITICAL" for i in items)

    # Filter by status OPEN
    resp = client.get("/api/v1/alerts?status=OPEN", headers=admin_headers)
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert all(i["status"] == "OPEN" for i in items)


def test_hod_department_isolation_on_alerts(client, admin_headers, hod_headers):
    # Create CSE department and another HOD
    cse_dept = client.post("/api/v1/departments", json={"name": "Computer Science Dept", "code": "CS_DEPT"}, headers=admin_headers).json()
    cse_dept_id = cse_dept["id"]

    # Record an alert in CSE department
    cse_alert_event = {
        "camera_id": "CAM_CSE_01",
        "department_id": cse_dept_id,
        "event_type": "ATTENDANCE_ANOMALY",
        "status": "ALERT",
        "details": "CSE anomaly event",
    }
    client.post("/api/v1/monitoring/events", json=cse_alert_event, headers=admin_headers)

    # HOD (which is AI_ML department from fixture) lists alerts
    alerts_resp = client.get("/api/v1/alerts", headers=hod_headers)
    assert alerts_resp.status_code == 200
    hod_alerts = alerts_resp.json()["items"]
    # HOD must NOT see CSE department alerts
    assert not any(a["department_id"] == cse_dept_id for a in hod_alerts)


def test_unauthorized_alert_acknowledgement(client, hod_headers, admin_headers):
    # Create CSE department alert
    cse_dept = client.post("/api/v1/departments", json={"name": "Electronics Dept", "code": "ECE_DEPT"}, headers=admin_headers).json()
    cse_dept_id = cse_dept["id"]

    # Create event in CSE department
    client.post(
        "/api/v1/monitoring/events",
        json={
            "camera_id": "CAM_ECE_01",
            "department_id": cse_dept_id,
            "event_type": "CAMERA_OFFLINE",
            "status": "ALERT",
        },
        headers=admin_headers,
    )

    # Find the CSE alert ID as ADMIN
    admin_alerts = client.get("/api/v1/alerts", headers=admin_headers).json()["items"]
    ece_alert = next(a for a in admin_alerts if a["department_id"] == cse_dept_id)
    ece_alert_id = ece_alert["id"]

    # AI_ML HOD attempts to acknowledge CSE alert -> 403 Forbidden
    resp = client.post(f"/api/v1/alerts/{ece_alert_id}/acknowledge", headers=hod_headers)
    assert resp.status_code == 403, resp.text
    assert "Access to this alert is forbidden" in resp.json()["detail"]

    # AI_ML HOD attempts to resolve CSE alert -> 403 Forbidden
    resp_res = client.post(f"/api/v1/alerts/{ece_alert_id}/resolve", headers=hod_headers)
    assert resp_res.status_code == 403, resp_res.text


def test_anomaly_detection_foundation(client, admin_headers):
    # Test low attendance threshold helper
    assert check_low_attendance_threshold(db=None, section_id=1, present_count=10, total_students=20, threshold_percentage=75.0) is True
    assert check_low_attendance_threshold(db=None, section_id=1, present_count=18, total_students=20, threshold_percentage=75.0) is False
