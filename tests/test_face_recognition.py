"""Tests for Stage 10 Face Detection, Face Recognition & Monitoring Integration."""

from unittest.mock import MagicMock, patch
import cv2
import numpy as np

from app.models.face_profile import FaceEnrollmentStatus, StudentFaceProfile
from app.models.monitoring import MonitoringEvent
from app.services.face_detection_service import detect_faces
from app.services.face_recognition_service import calculate_face_similarity, recognize_face_crop


def test_detect_faces_empty_frame():
    assert detect_faces(None) == []
    assert detect_faces(np.array([])) == []


def test_detect_faces_mocked():
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    cv2.rectangle(dummy_frame, (100, 100), (200, 200), (120, 150, 220), -1)
    cv2.rectangle(dummy_frame, (300, 100), (400, 200), (120, 150, 220), -1)

    results = detect_faces(dummy_frame)
    assert len(results) == 2
    xs = sorted([r["x"] for r in results])
    assert xs[0] >= 90
    assert xs[1] >= 290


def test_calculate_face_similarity():
    crop1 = np.ones((100, 100, 3), dtype=np.uint8) * 128
    crop2 = np.ones((100, 100, 3), dtype=np.uint8) * 128
    sim = calculate_face_similarity(crop1, crop2)
    assert sim >= 90.0


def test_recognize_face_crop_unknown(db_engine):
    crop = np.zeros((64, 64, 3), dtype=np.uint8)
    from sqlalchemy.orm import Session
    with Session(db_engine) as db:
        res = recognize_face_crop(db, crop, threshold=80.0)
        assert res["status"] == "UNKNOWN"
        assert res["student_id"] is None


def test_capture_and_recognize_pipeline_api(client, admin_headers):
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
            "confidence": 30.0,
            "department_id": None,
            "section_id": None,
        }

        resp = client.post(
            "/api/v1/webcam/capture-and-recognize?camera_identifier=CAM_TEST_WEBCAM",
            headers=admin_headers,
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["success"] is True
        assert data["faces_detected"] == 1
        assert data["results"][0]["status"] == "UNKNOWN"

        # Verify Stage 9 monitoring event was created for UNKNOWN face
        mon_resp = client.get("/api/v1/monitoring/events?camera_id=CAM_TEST_WEBCAM", headers=admin_headers)
        assert mon_resp.status_code == 200
        events = mon_resp.json()["items"]
        assert len(events) >= 1
        assert events[0]["event_type"] == "UNKNOWN_FACE_DETECTED"


def test_debouncing_cooldown(client, admin_headers):
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    with patch("app.services.recognition_pipeline_service.capture_frame") as mock_cap, \
         patch("app.services.recognition_pipeline_service.detect_faces") as mock_detect, \
         patch("app.services.recognition_pipeline_service.recognize_face_crop") as mock_rec:

        mock_cap.return_value = (True, dummy_frame, None)
        mock_detect.return_value = [{"x": 10, "y": 10, "width": 50, "height": 50, "confidence": 0.9}]
        mock_rec.return_value = {
            "status": "RECOGNIZED",
            "student_id": 999,
            "student_code": "STU999",
            "student_name": "Recognized Student",
            "confidence": 95.0,
            "department_id": 1,
            "section_id": 1,
        }

        # First call -> event created
        resp1 = client.post(
            "/api/v1/webcam/capture-and-recognize?camera_identifier=CAM_DEBOUNCE_01",
            headers=admin_headers,
        )
        assert resp1.status_code == 200
        assert resp1.json()["results"][0]["debounced"] is False
        assert resp1.json()["results"][0]["event_created"] is True

        # Second immediate call -> debounced = True, event_created = False
        resp2 = client.post(
            "/api/v1/webcam/capture-and-recognize?camera_identifier=CAM_DEBOUNCE_01",
            headers=admin_headers,
        )
        assert resp2.status_code == 200
        assert resp2.json()["results"][0]["debounced"] is True
        assert resp2.json()["results"][0]["event_created"] is False
