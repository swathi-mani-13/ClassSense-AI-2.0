"""Tests for Stage 11 Attendance Decision Engine & Recording."""

from datetime import date, datetime, timezone
from unittest.mock import MagicMock, patch
import numpy as np

from app.models.attendance import AttendanceRecord, AttendanceSource, AttendanceStatus
from app.models.audit import AuditLog
from app.models.student import Student


def test_attendance_creation_from_recognition(client, admin_headers):
    # 1. Create a student
    dept_resp = client.get("/api/v1/departments", headers=admin_headers)
    dept_id = dept_resp.json()["items"][0]["id"]

    stu_resp = client.post(
        "/api/v1/students",
        json={
            "student_id": "STU_ATT_101",
            "full_name": "Attendance Test Student",
            "department_id": dept_id,
        },
        headers=admin_headers,
    )
    assert stu_resp.status_code == 201
    student_id = stu_resp.json()["id"]

    # 2. Trigger webcam capture & recognition with mocked recognition as STU_ATT_101
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    with patch("app.services.recognition_pipeline_service.capture_frame") as mock_cap, \
         patch("app.services.recognition_pipeline_service.detect_faces") as mock_detect, \
         patch("app.services.recognition_pipeline_service.recognize_face_crop") as mock_rec:

        mock_cap.return_value = (True, dummy_frame, None)
        mock_detect.return_value = [{"x": 10, "y": 10, "width": 50, "height": 50, "confidence": 0.9}]
        mock_rec.return_value = {
            "status": "RECOGNIZED",
            "student_id": student_id,
            "student_code": "STU_ATT_101",
            "student_name": "Attendance Test Student",
            "confidence": 92.5,
            "department_id": dept_id,
            "section_id": None,
        }

        resp = client.post(
            "/api/v1/webcam/capture-and-recognize?camera_identifier=CAM_WEBCAM_ATT",
            headers=admin_headers,
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        res0 = data["results"][0]
        assert res0["status"] == "RECOGNIZED"
        assert res0["attendance_created"] is True
        assert res0["attendance_status"] == "PRESENT"
        assert res0["attendance_id"] is not None
        assert res0["attendance_reason"] == "MARKED_PRESENT"

    # 3. Verify attendance record via GET /api/v1/attendance
    att_resp = client.get(f"/api/v1/attendance?student_id={student_id}", headers=admin_headers)
    assert att_resp.status_code == 200
    items = att_resp.json()["items"]
    assert len(items) == 1
    assert items[0]["student_code"] == "STU_ATT_101"
    assert items[0]["status"] == "PRESENT"
    assert items[0]["source"] == "FACE_RECOGNITION"
    assert items[0]["camera_id"] == "CAM_WEBCAM_ATT"
    assert items[0]["monitoring_event_id"] is not None


def test_duplicate_attendance_prevention(client, admin_headers):
    # Setup student
    dept_resp = client.get("/api/v1/departments", headers=admin_headers)
    dept_id = dept_resp.json()["items"][0]["id"]
    stu_resp = client.post(
        "/api/v1/students",
        json={"student_id": "STU_DUP_99", "full_name": "Dup Student", "department_id": dept_id},
        headers=admin_headers,
    )
    student_id = stu_resp.json()["id"]

    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    with patch("app.services.recognition_pipeline_service.capture_frame") as mock_cap, \
         patch("app.services.recognition_pipeline_service.detect_faces") as mock_detect, \
         patch("app.services.recognition_pipeline_service.recognize_face_crop") as mock_rec:

        mock_cap.return_value = (True, dummy_frame, None)
        mock_detect.return_value = [{"x": 10, "y": 10, "width": 50, "height": 50, "confidence": 0.9}]
        mock_rec.return_value = {
            "status": "RECOGNIZED",
            "student_id": student_id,
            "student_code": "STU_DUP_99",
            "student_name": "Dup Student",
            "confidence": 94.0,
            "department_id": dept_id,
            "section_id": None,
        }

        # 1st recognition -> attendance created
        r1 = client.post("/api/v1/webcam/capture-and-recognize?camera_identifier=CAM_DUP_01", headers=admin_headers)
        assert r1.json()["results"][0]["attendance_created"] is True
        first_att_id = r1.json()["results"][0]["attendance_id"]

        # 2nd recognition on same day (forced non-debounced cooldown) -> duplicate prevention returns existing record
        r2 = client.post("/api/v1/webcam/capture-and-recognize?camera_identifier=CAM_DUP_01&cooldown_seconds=0", headers=admin_headers)
        assert r2.json()["results"][0]["attendance_created"] is False
        assert r2.json()["results"][0]["attendance_id"] == first_att_id
        assert r2.json()["results"][0]["attendance_reason"] == "ALREADY_MARKED"

    # Verify only 1 row exists in database for this student
    att_list = client.get(f"/api/v1/attendance?student_id={student_id}", headers=admin_headers).json()["items"]
    assert len(att_list) == 1


def test_unknown_face_never_creates_attendance(client, admin_headers):
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    with patch("app.services.recognition_pipeline_service.capture_frame") as mock_cap, \
         patch("app.services.recognition_pipeline_service.detect_faces") as mock_detect, \
         patch("app.services.recognition_pipeline_service.recognize_face_crop") as mock_rec:

        mock_cap.return_value = (True, dummy_frame, None)
        mock_detect.return_value = [{"x": 10, "y": 10, "width": 50, "height": 50, "confidence": 0.9}]
        mock_rec.return_value = {
            "status": "UNKNOWN",
            "student_id": None,
            "student_code": None,
            "student_name": None,
            "confidence": 20.0,
            "department_id": None,
            "section_id": None,
        }

        resp = client.post("/api/v1/webcam/capture-and-recognize?camera_identifier=CAM_UNK_01", headers=admin_headers)
        res0 = resp.json()["results"][0]
        assert res0["status"] == "UNKNOWN"
        assert res0["attendance_created"] is False
        assert res0["attendance_status"] is None
        assert res0["attendance_reason"] == "UNKNOWN_FACE"


def test_manual_attendance_api(client, admin_headers, hod_headers):
    # Setup student
    dept_resp = client.get("/api/v1/departments", headers=admin_headers)
    dept_id = dept_resp.json()["items"][0]["id"]
    stu_resp = client.post(
        "/api/v1/students",
        json={"student_id": "STU_MANUAL_1", "full_name": "Manual Student", "department_id": dept_id},
        headers=admin_headers,
    )
    student_id = stu_resp.json()["id"]

    # Mark manual attendance
    payload = {
        "student_id": student_id,
        "status": "PRESENT",
        "source": "MANUAL",
        "remarks": "Manually verified by staff",
    }
    resp = client.post("/api/v1/attendance", json=payload, headers=admin_headers)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["student_id"] == student_id
    assert data["source"] == "MANUAL"
    assert data["remarks"] == "Manually verified by staff"

    # Get single attendance record details
    att_id = data["id"]
    get_resp = client.get(f"/api/v1/attendance/{att_id}", headers=admin_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == att_id


def test_rbac_attendance_isolation(client, admin_headers, hod_headers, ca_headers):
    # Create CSE department and student
    cse_dept = client.post("/api/v1/departments", json={"name": "Chemical Eng", "code": "CHEM_ENG"}, headers=admin_headers).json()
    cse_dept_id = cse_dept["id"]

    stu = client.post(
        "/api/v1/students",
        json={"student_id": "STU_CHEM_1", "full_name": "Chem Student", "department_id": cse_dept_id},
        headers=admin_headers,
    ).json()

    # Admin creates manual attendance in CHEM_ENG
    att = client.post(
        "/api/v1/attendance",
        json={"student_id": stu["id"], "status": "PRESENT", "source": "MANUAL"},
        headers=admin_headers,
    ).json()

    # AI_ML HOD attempts to fetch CHEM_ENG student attendance -> 403
    get_resp = client.get(f"/api/v1/attendance/{att['id']}", headers=hod_headers)
    assert get_resp.status_code == 403, get_resp.text
    assert "Access to this attendance record is forbidden" in get_resp.json()["detail"]

    # AI_ML HOD attempts to list attendance -> CHEM_ENG records NOT present
    list_resp = client.get("/api/v1/attendance", headers=hod_headers)
    assert list_resp.status_code == 200
    items = list_resp.json()["items"]
    assert not any(i["department_id"] == cse_dept_id for i in items)


def test_unauthenticated_attendance_access(client):
    assert client.get("/api/v1/attendance").status_code == 401
    assert client.post("/api/v1/attendance", json={"student_id": 1}).status_code == 401
