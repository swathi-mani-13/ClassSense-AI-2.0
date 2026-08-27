"""Tests for Stage 10 Laptop Webcam service & endpoints."""

from unittest.mock import MagicMock, patch
import numpy as np


def test_get_webcam_status_available(client, admin_headers):
    with patch("cv2.VideoCapture") as mock_cap_class:
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.get.side_effect = lambda prop: 640.0 if prop == 3 else 480.0
        mock_cap_class.return_value = mock_cap

        resp = client.get("/api/v1/webcam/status", headers=admin_headers)
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["available"] is True
        assert data["status"] == "ONLINE"
        assert data["resolution"] == "640x480"


def test_get_webcam_status_unavailable(client, admin_headers):
    with patch("cv2.VideoCapture") as mock_cap_class:
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = False
        mock_cap_class.return_value = mock_cap

        resp = client.get("/api/v1/webcam/status", headers=admin_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["available"] is False
        assert data["status"] == "UNAVAILABLE"


def test_test_webcam_connection_success(client, admin_headers):
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    with patch("cv2.VideoCapture") as mock_cap_class:
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.get.side_effect = lambda prop: 640.0 if prop == 3 else 480.0
        mock_cap.read.return_value = (True, dummy_frame)
        mock_cap_class.return_value = mock_cap

        resp = client.post("/api/v1/webcam/test", headers=admin_headers)
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["success"] is True
        assert data["frame_captured"] is True
        assert "640x480" in data["resolution"]


def test_unauthenticated_webcam_access(client):
    assert client.get("/api/v1/webcam/status").status_code == 401
    assert client.post("/api/v1/webcam/test").status_code == 401
