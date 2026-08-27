"""Recognition Pipeline Service (Stage 10 backend).

Orchestrates:
1. Laptop webcam frame capture
2. Face detection
3. Student face recognition matching
4. Stage 9 Live Monitoring event integration with debouncing cooldown
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.monitoring import MonitoringEvent, MonitoringEventType
from app.models.user import User
from app.schemas.monitoring import MonitoringEventCreate
from app.services.face_detection_service import detect_faces
from app.services.face_recognition_service import recognize_face_crop
from app.services.monitoring_service import record_monitoring_event
from app.services.webcam_service import capture_frame


def _is_recognition_debounced(
    db: Session,
    camera_id: str,
    student_id: int | None,
    cooldown_seconds: int | None = None,
) -> bool:
    """Check if the same student was recognized on the same camera within the cooldown window."""
    if student_id is None:
        return False

    window = cooldown_seconds if cooldown_seconds is not None else settings.RECOGNITION_COOLDOWN_SECONDS
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=window)

    recent = db.scalar(
        select(MonitoringEvent).where(
            MonitoringEvent.camera_id == camera_id,
            MonitoringEvent.student_id == student_id,
            MonitoringEvent.event_type == MonitoringEventType.STUDENT_RECOGNIZED.value,
            MonitoringEvent.created_at >= cutoff,
        ).limit(1)
    )
    return recent is not None


def process_webcam_frame_and_recognize(
    db: Session,
    current_user: User,
    camera_identifier: str = "WEBCAM_0",
    device_index: int | None = None,
    cooldown_seconds: int | None = None,
) -> dict:
    """Capture webcam frame, run face detection & recognition, and generate monitoring events."""
    success, frame, err = capture_frame(device_index)
    if not success or frame is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error_code": "WEBCAM_UNAVAILABLE",
                "message": err or "Failed to capture frame from webcam",
            },
        )

    # 1. Detect faces
    faces = detect_faces(frame)
    if not faces:
        return {
            "success": True,
            "camera_identifier": camera_identifier,
            "faces_detected": 0,
            "results": [],
            "message": "No faces detected in frame",
        }

    results = []
    for face in faces:
        x, y, w, h = face["x"], face["y"], face["width"], face["height"]
        # Extract face crop safely from frame bounds
        h_frame, w_frame = frame.shape[:2]
        crop_y1 = max(0, y)
        crop_y2 = min(h_frame, y + h)
        crop_x1 = max(0, x)
        crop_x2 = min(w_frame, x + w)
        face_crop = frame[crop_y1:crop_y2, crop_x1:crop_x2]

        rec = recognize_face_crop(db, face_crop)
        rec_status = rec["status"]
        student_id = rec["student_id"]
        student_code = rec["student_code"]
        confidence = rec["confidence"]

        debounced = False
        event_created = False
        att_created = False
        att_status = None
        att_id = None
        att_reason = "NOT_APPLICABLE"

        if rec_status == "RECOGNIZED" and student_id:
            debounced = _is_recognition_debounced(db, camera_identifier, student_id, cooldown_seconds)
            if not debounced:
                event_payload = MonitoringEventCreate(
                    camera_id=camera_identifier,
                    student_id=student_id,
                    student_code=student_code,
                    department_id=rec["department_id"],
                    section_id=rec["section_id"],
                    event_type=MonitoringEventType.STUDENT_RECOGNIZED,
                    confidence=round(confidence / 100.0, 4) if confidence else None,
                    status="NORMAL",
                    details=f"Student '{rec['student_name']}' recognized at webcam ({confidence}%)",
                )
                mon_event_dict = record_monitoring_event(db, event_payload, current_user)
                event_created = True

                # Process Stage 11 Attendance Decision Engine
                from app.services.attendance_service import (
                    AttendanceSource,
                    process_attendance_decision,
                )

                att_rec, att_created, att_reason = process_attendance_decision(
                    db=db,
                    student_id=student_id,
                    camera_id=camera_identifier,
                    monitoring_event_id=mon_event_dict["id"],
                    source=AttendanceSource.FACE_RECOGNITION,
                    current_user=current_user,
                )
                if att_rec:
                    att_status = att_rec.status.value if hasattr(att_rec.status, "value") else str(att_rec.status)
                    att_id = att_rec.id
            else:
                att_reason = "DEBOUNCED"
        else:
            # Unknown face detected - NEVER create attendance
            event_payload = MonitoringEventCreate(
                camera_id=camera_identifier,
                department_id=current_user.department_id,
                event_type=MonitoringEventType.UNKNOWN_FACE_DETECTED,
                confidence=round(confidence / 100.0, 4) if confidence else None,
                status="WARNING",
                details="Unknown face detected on laptop webcam",
            )
            record_monitoring_event(db, event_payload, current_user)
            event_created = True
            att_reason = "UNKNOWN_FACE"

        results.append({
            "bounding_box": {"x": x, "y": y, "width": w, "height": h},
            "status": rec_status,
            "student_id": student_id,
            "student_code": student_code,
            "student_name": rec["student_name"],
            "confidence": confidence,
            "debounced": debounced,
            "event_created": event_created,
            "attendance_created": att_created,
            "attendance_status": att_status,
            "attendance_id": att_id,
            "attendance_reason": att_reason,
        })

    return {
        "success": True,
        "camera_identifier": camera_identifier,
        "faces_detected": len(faces),
        "results": results,
        "message": f"Processed {len(faces)} face(s)",
    }
