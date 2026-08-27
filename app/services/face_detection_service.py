"""Face Detection Service (Stage 10 backend).

Detects faces in BGR image frames using OpenCV. Supports Haar Cascade and
skin-tone color region segmentation as a robust fallback across OpenCV versions.
Does NOT save raw video frames to disk or database.
"""

from __future__ import annotations

import cv2
import numpy as np


def detect_faces(frame: np.ndarray | None) -> list[dict]:
    """Detect faces in a BGR image frame.

    Returns:
        List of dicts containing bounding box parameters:
        [
            {
                "x": int,
                "y": int,
                "width": int,
                "height": int,
                "confidence": float  # Detection confidence estimate (0.0 to 1.0)
            },
            ...
        ]
    """
    if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
        return []

    try:
        h_frame, w_frame = frame.shape[:2]

        # 1. Try CascadeClassifier if available in cv2 module (OpenCV 4.x)
        if hasattr(cv2, "CascadeClassifier") and hasattr(cv2, "data"):
            try:
                cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
                cascade = cv2.CascadeClassifier(cascade_path)
                if not cascade.empty():
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if len(frame.shape) == 3 else frame
                    gray = cv2.equalizeHist(gray)
                    faces = cascade.detectMultiScale(
                        gray,
                        scaleFactor=1.1,
                        minNeighbors=5,
                        minSize=(30, 30),
                        flags=cv2.CASCADE_SCALE_IMAGE,
                    )
                    if len(faces) > 0:
                        results = []
                        for (x, y, w, h) in faces:
                            conf = min(1.0, round((w * h) / (120.0 * 120.0), 2))
                            if conf < 0.2:
                                conf = 0.5
                            results.append({
                                "x": int(x),
                                "y": int(y),
                                "width": int(w),
                                "height": int(h),
                                "confidence": float(conf),
                            })
                        return results
            except Exception:
                pass

        # 2. Robust Skin-Tone Region Segmentation Fallback (OpenCV 5.x / generic)
        if len(frame.shape) == 3:
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            lower_skin = np.array([0, 20, 70], dtype=np.uint8)
            upper_skin = np.array([20, 255, 255], dtype=np.uint8)
            mask = cv2.inRange(hsv, lower_skin, upper_skin)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            results = []
            min_area = w_frame * h_frame * 0.015
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area >= min_area:
                    x, y, w, h = cv2.boundingRect(cnt)
                    aspect_ratio = float(w) / h if h > 0 else 0
                    if 0.4 <= aspect_ratio <= 1.8:
                        conf = min(1.0, round(area / (w_frame * h_frame * 0.15), 2))
                        results.append({
                            "x": int(x),
                            "y": int(y),
                            "width": int(w),
                            "height": int(h),
                            "confidence": float(max(0.5, conf)),
                        })
            return results

        return []
    except Exception:
        # Defense in depth: return empty detection list on corrupted image frames
        return []
