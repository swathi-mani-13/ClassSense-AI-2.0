"""Tests for Stage 12 Entrance & Classroom Presence Verification."""

from unittest.mock import patch
import numpy as np

from app.models.camera import CameraContext


def test_entrance_camera_flow(client, admin_headers):
    # 1. Get department & register entrance camera
    dept_resp = client.get("/api/v1/departments", headers=admin_headers)
    dept_id = dept_resp.json()["items"][0]["id"]

    cam_resp = client.post(
        "/api/v1/cameras",
        json={
            "camera_identifier": "CAM_ENTRANCE_01",
            "name": "Main Gate Entrance Camera",
            "department_id": dept_id,
            "camera_context": "ENTRANCE",
        },
        headers=admin_headers,
    )
    assert cam_resp.status_code == 201
    assert cam_resp.json()["camera_context"] == "ENTRANCE"

    # 2. Create student
    stu_resp = client.post(
        "/api/v1/students",
        json={"student_id": "STU_ENT_001", "full_name": "Entrance Student", "department_id": dept_id},
        headers=admin_headers,
    )
    student_id = stu_resp.json()["id"]

    # 3. Process entrance webcam frame (mocked recognition)
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    with patch("app.services.presence_service.capture_frame") as mock_cap, \
         patch("app.services.presence_service.detect_faces") as mock_detect, \
         patch("app.services.presence_service.recognize_face_crop") as mock_rec:

        mock_cap.return_value = (True, dummy_frame, None)
        mock_detect.return_value = [{"x": 10, "y": 10, "width": 50, "height": 50, "confidence": 0.9}]
        mock_rec.return_value = {
            "status": "RECOGNIZED",
            "student_id": student_id,
            "student_code": "STU_ENT_001",
            "student_name": "Entrance Student",
            "confidence": 95.0,
            "department_id": dept_id,
            "section_id": None,
        }

        resp = client.post("/api/v1/cameras/CAM_ENTRANCE_01/entrance/process", headers=admin_headers)
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["camera_context"] == "ENTRANCE"
        assert data["faces_detected"] == 1
        res0 = data["recognized_students"][0]
        assert res0["recognition_status"] == "RECOGNIZED"
        assert res0["event_created"] is True
        assert res0["attendance_created"] is True
        assert res0["attendance_status"] == "PRESENT"

    # 4. Verify ENTRY_DETECTED monitoring event in DB
    entries_resp = client.get("/api/v1/cameras/CAM_ENTRANCE_01/entries", headers=admin_headers)
    assert entries_resp.status_code == 200
    entries = entries_resp.json()["items"]
    assert len(entries) >= 1
    assert entries[0]["event_type"] == "ENTRY_DETECTED"
    assert entries[0]["student_code"] == "STU_ENT_001"


def test_entrance_unknown_face(client, admin_headers):
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    with patch("app.services.presence_service.capture_frame") as mock_cap, \
         patch("app.services.presence_service.detect_faces") as mock_detect, \
         patch("app.services.presence_service.recognize_face_crop") as mock_rec:

        mock_cap.return_value = (True, dummy_frame, None)
        mock_detect.return_value = [{"x": 10, "y": 10, "width": 50, "height": 50, "confidence": 0.9}]
        mock_rec.return_value = {
            "status": "UNKNOWN",
            "student_id": None,
            "student_code": None,
            "student_name": None,
            "confidence": 15.0,
            "department_id": None,
            "section_id": None,
        }

        resp = client.post("/api/v1/cameras/CAM_ENTRANCE_01/entrance/process", headers=admin_headers)
        assert resp.status_code == 200
        res0 = resp.json()["recognized_students"][0]
        assert res0["recognition_status"] == "UNKNOWN"
        assert res0["attendance_created"] is False
        assert res0["attendance_reason"] == "UNKNOWN_FACE"


def test_classroom_camera_matching_section(client, admin_headers):
    # Setup department, section, camera, student
    dept_id = client.get("/api/v1/departments", headers=admin_headers).json()["items"][0]["id"]
    ay_id = client.get("/api/v1/academic-years", headers=admin_headers).json()["items"][0]["id"]

    sec_resp = client.post(
        "/api/v1/sections",
        json={"name": "Section Alpha Test", "year_level": 3, "capacity": 30, "department_id": dept_id, "academic_year_id": ay_id},
        headers=admin_headers,
    )
    assert sec_resp.status_code == 201, sec_resp.text
    sec_id = sec_resp.json()["id"]

    cam_resp = client.post(
        "/api/v1/cameras",
        json={
            "camera_identifier": "CAM_ROOM_ALPHA",
            "name": "Alpha Classroom Camera",
            "department_id": dept_id,
            "section_id": sec_id,
            "camera_context": "CLASSROOM",
        },
        headers=admin_headers,
    )
    assert cam_resp.status_code == 201

    stu_resp = client.post(
        "/api/v1/students",
        json={"student_id": "STU_ALPHA_1", "full_name": "Alpha Student", "department_id": dept_id, "section_id": sec_id},
        headers=admin_headers,
    )
    student_id = stu_resp.json()["id"]

    # Process classroom frame
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    with patch("app.services.presence_service.capture_frame") as mock_cap, \
         patch("app.services.presence_service.detect_faces") as mock_detect, \
         patch("app.services.presence_service.recognize_face_crop") as mock_rec:

        mock_cap.return_value = (True, dummy_frame, None)
        mock_detect.return_value = [{"x": 10, "y": 10, "width": 50, "height": 50, "confidence": 0.9}]
        mock_rec.return_value = {
            "status": "RECOGNIZED",
            "student_id": student_id,
            "student_code": "STU_ALPHA_1",
            "student_name": "Alpha Student",
            "confidence": 93.0,
            "department_id": dept_id,
            "section_id": sec_id,
        }

        resp = client.post("/api/v1/cameras/CAM_ROOM_ALPHA/classroom/process", headers=admin_headers)
        assert resp.status_code == 200, resp.text
        data = resp.json()
        res0 = data["presence_results"][0]
        assert res0["presence_status"] == "PRESENT"
        assert res0["event_created"] is True
        assert res0["attendance_created"] is True

    # Verify presence summary endpoint
    pres_resp = client.get("/api/v1/cameras/CAM_ROOM_ALPHA/presence", headers=admin_headers)
    assert pres_resp.status_code == 200
    pdata = pres_resp.json()
    assert pdata["present_count"] >= 1
    found = False
    for p in pdata["presence_summary"]:
        if p["student_id"] == student_id:
            assert p["presence_status"] == "PRESENT"
            assert p["last_seen_at"] is not None
            found = True
    assert found is True


def test_classroom_camera_wrong_section_anomaly(client, admin_headers):
    dept_id = client.get("/api/v1/departments", headers=admin_headers).json()["items"][0]["id"]
    ay_id = client.get("/api/v1/academic-years", headers=admin_headers).json()["items"][0]["id"]

    sec_alpha = client.post(
        "/api/v1/sections",
        json={"name": "Section Alpha Anomaly Test", "year_level": 3, "capacity": 30, "department_id": dept_id, "academic_year_id": ay_id},
        headers=admin_headers,
    ).json()

    sec_beta = client.post(
        "/api/v1/sections",
        json={"name": "Section Beta Anomaly Test", "year_level": 3, "capacity": 30, "department_id": dept_id, "academic_year_id": ay_id},
        headers=admin_headers,
    ).json()

    # Register camera scoped to Section Alpha
    client.post(
        "/api/v1/cameras",
        json={
            "camera_identifier": "CAM_ROOM_ALPHA",
            "name": "Alpha Classroom Camera",
            "department_id": dept_id,
            "section_id": sec_alpha["id"],
            "camera_context": "CLASSROOM",
        },
        headers=admin_headers,
    )

    # Create student belonging to Section Beta
    stu_beta = client.post(
        "/api/v1/students",
        json={"student_id": "STU_BETA_99", "full_name": "Beta Student", "department_id": dept_id, "section_id": sec_beta["id"]},
        headers=admin_headers,
    ).json()

    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    # Process inside CAM_ROOM_ALPHA (which is assigned to Section Alpha!)
    with patch("app.services.presence_service.capture_frame") as mock_cap, \
         patch("app.services.presence_service.detect_faces") as mock_detect, \
         patch("app.services.presence_service.recognize_face_crop") as mock_rec:

        mock_cap.return_value = (True, dummy_frame, None)
        mock_detect.return_value = [{"x": 10, "y": 10, "width": 50, "height": 50, "confidence": 0.9}]
        mock_rec.return_value = {
            "status": "RECOGNIZED",
            "student_id": stu_beta["id"],
            "student_code": "STU_BETA_99",
            "student_name": "Beta Student",
            "confidence": 96.0,
            "department_id": dept_id,
            "section_id": sec_beta["id"],
        }

        resp = client.post("/api/v1/cameras/CAM_ROOM_ALPHA/classroom/process", headers=admin_headers)
        assert resp.status_code == 200, resp.text
        res0 = resp.json()["presence_results"][0]
        assert res0["presence_status"] == "SECTION_MISMATCH_ANOMALY"
        assert res0["attendance_created"] is False
        assert res0["attendance_reason"] == "SECTION_MISMATCH_REJECTED"

    # Verify ATTENDANCE_ANOMALY monitoring event created
    mon_resp = client.get(f"/api/v1/monitoring/events?camera_id=CAM_ROOM_ALPHA", headers=admin_headers)
    events = mon_resp.json()["items"]
    assert any(e["event_type"] == "ATTENDANCE_ANOMALY" for e in events)


def test_entrance_classroom_rbac_and_unauth(client, hod_headers):
    # Unauthenticated access rejected with 401
    assert client.post("/api/v1/cameras/CAM_ENTRANCE_01/entrance/process").status_code == 401
    assert client.post("/api/v1/cameras/CAM_ROOM_ALPHA/classroom/process").status_code == 401
    assert client.get("/api/v1/cameras/CAM_ROOM_ALPHA/presence").status_code == 401
    assert client.get("/api/v1/cameras/CAM_ENTRANCE_01/entries").status_code == 401
