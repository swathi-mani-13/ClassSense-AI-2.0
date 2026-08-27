"""Laptop Webcam abstraction service (Stage 10 backend).

Provides on-demand access to the local laptop webcam using OpenCV.
The webcam is NEVER opened during application startup — it is opened on-demand
only when requested and safely released immediately afterwards.
"""

from __future__ import annotations

import cv2
import numpy as np

from app.core.config import settings


def get_device_index(requested_index: int | None = None) -> int:
    """Resolve the effective webcam device index."""
    if requested_index is not None and requested_index >= 0:
        return requested_index
    return settings.WEBCAM_DEVICE_INDEX


def get_webcam_status(device_index: int | None = None) -> dict:
    """Safe check of webcam availability and capabilities.

    Opens the video capture device briefly, queries resolution, and immediately
    releases hardware resources.
    """
    idx = get_device_index(device_index)
    cap = None
    try:
        cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW if hasattr(cv2, "CAP_DSHOW") else cv2.CAP_ANY)
        if not cap.isOpened():
            # Fallback without specific API backend
            cap.release()
            cap = cv2.VideoCapture(idx)

        if not cap.isOpened():
            return {
                "available": False,
                "device_index": idx,
                "status": "UNAVAILABLE",
                "resolution": None,
                "error": f"Cannot open webcam at device index {idx}",
            }

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or settings.WEBCAM_FRAME_WIDTH)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or settings.WEBCAM_FRAME_HEIGHT)

        return {
            "available": True,
            "device_index": idx,
            "status": "ONLINE",
            "resolution": f"{width}x{height}",
            "error": None,
        }
    except Exception as exc:
        return {
            "available": False,
            "device_index": idx,
            "status": "ERROR",
            "resolution": None,
            "error": str(exc),
        }
    finally:
        if cap is not None:
            cap.release()


def capture_frame(
    device_index: int | None = None,
) -> tuple[bool, np.ndarray | None, str | None]:
    """Capture a single frame from the webcam and release hardware immediately.

    Returns:
        (success: bool, frame: np.ndarray | None, error_message: str | None)
    """
    idx = get_device_index(device_index)
    cap = None
    try:
        cap = cv2.VideoCapture(idx)
        if not cap.isOpened():
            return False, None, f"Failed to access webcam at device index {idx}"

        ret, frame = cap.read()
        if not ret or frame is None or frame.size == 0:
            return False, None, f"Captured empty or invalid frame from webcam {idx}"

        return True, frame, None
    except Exception as exc:
        return False, None, f"Webcam error: {str(exc)}"
    finally:
        if cap is not None:
            cap.release()


def test_webcam_connection(device_index: int | None = None) -> dict:
    """Diagnostic webcam connection test.

    Attempts to open device, capture one test frame, verify non-empty array, and release.
    """
    idx = get_device_index(device_index)
    status_info = get_webcam_status(idx)
    if not status_info["available"]:
        return {
            "success": False,
            "device_index": idx,
            "message": status_info["error"] or "Webcam unavailable",
            "frame_captured": False,
        }

    success, frame, err = capture_frame(idx)
    if not success or frame is None:
        return {
            "success": False,
            "device_index": idx,
            "message": err or "Failed to capture test frame",
            "frame_captured": False,
        }

    h, w, c = frame.shape
    return {
        "success": True,
        "device_index": idx,
        "message": f"Successfully captured test frame ({w}x{h}, {c} channels)",
        "frame_captured": True,
        "resolution": f"{w}x{h}",
    }
