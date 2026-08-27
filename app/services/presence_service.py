"""Entrance & Classroom Presence Verification Service (Stage 12 backend).

Implements:
1. Entrance camera recognition workflow (ENTRY_DETECTED monitoring events)
2. Classroom presence verification with section membership validation
3. Section mismatch anomaly detection (ATTENDANCE_ANOMALY monitoring events)
4. Debounced event creation (ENTRY_EVENT_COOLDOWN_SECONDS, PRESENCE_EVENT_COOLDOWN_SECONDS)
5. Continuous presence last-seen foundation (PRESENT vs NOT_RECENTLY_DETECTED)
6. Integration with Stage 11 attendance decision engine
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.camera import Camera, CameraContext
from app.models.monitoring import MonitoringEvent, MonitoringEventType
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.monitoring import MonitoringEventCreate
from app.services.attendance_service import (
    AttendanceSource,
    process_attendance_decision,
)
from app.services.face_detection_service import detect_faces
from app.services.face_recognition_service import recognize_face_crop
from app.services.master_data_service import assigned_section_ids
from app.services.monitoring_service import record_monitoring_event
from app.services.webcam_service import capture_frame

ENTRY_EVENT_RECORDED = "ENTRY_EVENT_RECORDED"
CLASSROOM_PRESENCE_RECORDED = "CLASSROOM_PRESENCE_RECORDED"
ATTENDANCE_ANOMALY_DETECTED = "ATTENDANCE_ANOMALY_DETECTED"


def _is_event_debounced(
    db: Session,
    camera_id: str,
    student_id: int | None,
    event_type: str,
    cooldown_seconds: int,
) -> bool:
    """Check if the same student received the same event on the camera within cooldown."""
    if student_id is None:
        return False

    cutoff = datetime.now(timezone.utc) - timedelta(seconds=cooldown_seconds)
    recent = db.scalar(
        select(MonitoringEvent).where(
            MonitoringEvent.camera_id == camera_id,
            MonitoringEvent.student_id == student_id,
            MonitoringEvent.event_type == event_type,
            MonitoringEvent.created_at >= cutoff,
        ).limit(1)
    )
    return recent is not None


def _assert_camera_access(current_user: User, camera: Camera | None, db: Session) -> None:
    """Enforce HOD department and Class Advisor section access scoping on cameras."""
    if current_user.role is UserRole.ADMIN:
        return
    if camera and camera.department_id is not None and camera.department_id != current_user.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this camera is forbidden for your department scope",
        )
    if current_user.role is UserRole.CLASS_ADVISOR and camera and camera.section_id is not None:
        assigned = assigned_section_ids(db, current_user)
        if camera.section_id not in assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this camera is forbidden for your section scope",
            )


def process_entrance_webcam_frame(
    db: Session,
    current_user: User,
    camera_identifier: str,
    device_index: int | None = None,
    cooldown_seconds: int | None = None,
) -> dict:
    """Process webcam frame for an ENTRANCE context camera."""
    camera = db.scalar(select(Camera).where(Camera.camera_identifier == camera_identifier))
    if camera:
        _assert_camera_access(current_user, camera, db)

    success, frame, err = capture_frame(device_index)
    if not success or frame is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error_code": "WEBCAM_UNAVAILABLE", "message": err or "Failed to capture webcam frame"},
        )

    faces = detect_faces(frame)
    if not faces:
        return {
            "success": True,
            "camera_identifier": camera_identifier,
            "camera_context": "ENTRANCE",
            "faces_detected": 0,
            "recognized_students": [],
            "message": "No faces detected in frame",
        }

    cooldown = cooldown_seconds if cooldown_seconds is not None else settings.ENTRY_EVENT_COOLDOWN_SECONDS
    results = []

    for face in faces:
        x, y, w, h = face["x"], face["y"], face["width"], face["height"]
        h_frame, w_frame = frame.shape[:2]
        crop_y1, crop_y2 = max(0, y), min(h_frame, y + h)
        crop_x1, crop_x2 = max(0, x), min(w_frame, x + w)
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
            debounced = _is_event_debounced(
                db, camera_identifier, student_id, MonitoringEventType.ENTRY_DETECTED.value, cooldown
            )
            if not debounced:
                event_payload = MonitoringEventCreate(
                    camera_id=camera_identifier,
                    student_id=student_id,
                    student_code=student_code,
                    department_id=rec["department_id"],
                    section_id=rec["section_id"],
                    event_type=MonitoringEventType.ENTRY_DETECTED,
                    confidence=round(confidence / 100.0, 4) if confidence else None,
                    status="NORMAL",
                    details=f"Student '{rec['student_name']}' entrance entry detected ({confidence}%)",
                )
                mon_event_dict = record_monitoring_event(db, event_payload, current_user)
                event_created = True

                att_rec, att_created, att_reason = process_attendance_decision(
                    db=db,
                    student_id=student_id,
                    camera_id=camera_identifier,
                    camera_context="ENTRANCE",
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
            # Unknown face at entrance -> UNKNOWN_FACE_DETECTED monitoring event
            event_payload = MonitoringEventCreate(
                camera_id=camera_identifier,
                department_id=current_user.department_id,
                event_type=MonitoringEventType.UNKNOWN_FACE_DETECTED,
                confidence=round(confidence / 100.0, 4) if confidence else None,
                status="WARNING",
                details="Unknown face detected at entrance camera",
            )
            record_monitoring_event(db, event_payload, current_user)
            event_created = True
            att_reason = "UNKNOWN_FACE"

        results.append({
            "student_id": student_id,
            "student_code": student_code,
            "student_name": rec["student_name"],
            "recognition_status": rec_status,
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
        "camera_context": "ENTRANCE",
        "faces_detected": len(faces),
        "recognized_students": results,
        "message": f"Processed entrance recognition for {len(faces)} face(s)",
    }


def process_classroom_webcam_frame(
    db: Session,
    current_user: User,
    camera_identifier: str,
    device_index: int | None = None,
    cooldown_seconds: int | None = None,
) -> dict:
    """Process webcam frame for a CLASSROOM context camera with section validation."""
    camera = db.scalar(select(Camera).where(Camera.camera_identifier == camera_identifier))
    if camera:
        _assert_camera_access(current_user, camera, db)

    success, frame, err = capture_frame(device_index)
    if not success or frame is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error_code": "WEBCAM_UNAVAILABLE", "message": err or "Failed to capture webcam frame"},
        )

    faces = detect_faces(frame)
    if not faces:
        return {
            "success": True,
            "camera_identifier": camera_identifier,
            "camera_context": "CLASSROOM",
            "faces_detected": 0,
            "presence_results": [],
            "message": "No faces detected in frame",
        }

    cooldown = cooldown_seconds if cooldown_seconds is not None else settings.PRESENCE_EVENT_COOLDOWN_SECONDS
    results = []

    for face in faces:
        x, y, w, h = face["x"], face["y"], face["width"], face["height"]
        h_frame, w_frame = frame.shape[:2]
        crop_y1, crop_y2 = max(0, y), min(h_frame, y + h)
        crop_x1, crop_x2 = max(0, x), min(w_frame, x + w)
        face_crop = frame[crop_y1:crop_y2, crop_x1:crop_x2]

        rec = recognize_face_crop(db, face_crop)
        rec_status = rec["status"]
        student_id = rec["student_id"]
        student_code = rec["student_code"]
        confidence = rec["confidence"]

        presence_status = "UNKNOWN"
        debounced = False
        event_created = False
        att_created = False
        att_status = None
        att_id = None
        att_reason = "NOT_APPLICABLE"

        if rec_status == "RECOGNIZED" and student_id:
            student = db.get(Student, student_id)
            camera_section_id = camera.section_id if camera else None

            # SECTION MEMBERSHIP VALIDATION:
            if camera_section_id is not None and student is not None and student.section_id != camera_section_id:
                # Mismatch! Student belongs to another section -> generate ATTENDANCE_ANOMALY
                presence_status = "SECTION_MISMATCH_ANOMALY"
                event_payload = MonitoringEventCreate(
                    camera_id=camera_identifier,
                    student_id=student_id,
                    student_code=student_code,
                    department_id=student.department_id,
                    section_id=student.section_id,
                    event_type=MonitoringEventType.ATTENDANCE_ANOMALY,
                    confidence=round(confidence / 100.0, 4) if confidence else None,
                    status="ALERT",
                    details=(
                        f"Section mismatch anomaly: Student '{rec['student_name']}' (section_id={student.section_id}) "
                        f"detected in classroom camera scoped for section_id={camera_section_id}"
                    ),
                )
                record_monitoring_event(db, event_payload, current_user)
                event_created = True
                att_reason = "SECTION_MISMATCH_REJECTED"
            else:
                # Match or camera not section-scoped -> CLASSROOM_PRESENCE_DETECTED
                presence_status = "PRESENT"
                debounced = _is_event_debounced(
                    db, camera_identifier, student_id, MonitoringEventType.CLASSROOM_PRESENCE_DETECTED.value, cooldown
                )
                if not debounced:
                    event_payload = MonitoringEventCreate(
                        camera_id=camera_identifier,
                        student_id=student_id,
                        student_code=student_code,
                        department_id=rec["department_id"],
                        section_id=rec["section_id"],
                        event_type=MonitoringEventType.CLASSROOM_PRESENCE_DETECTED,
                        confidence=round(confidence / 100.0, 4) if confidence else None,
                        status="NORMAL",
                        details=f"Student '{rec['student_name']}' presence verified in classroom ({confidence}%)",
                    )
                    mon_event_dict = record_monitoring_event(db, event_payload, current_user)
                    event_created = True

                    att_rec, att_created, att_reason = process_attendance_decision(
                        db=db,
                        student_id=student_id,
                        camera_id=camera_identifier,
                        camera_context="CLASSROOM",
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
            # Unknown face -> UNKNOWN_FACE_DETECTED monitoring event
            event_payload = MonitoringEventCreate(
                camera_id=camera_identifier,
                department_id=current_user.department_id,
                event_type=MonitoringEventType.UNKNOWN_FACE_DETECTED,
                confidence=round(confidence / 100.0, 4) if confidence else None,
                status="WARNING",
                details="Unknown face detected in classroom camera",
            )
            record_monitoring_event(db, event_payload, current_user)
            event_created = True
            att_reason = "UNKNOWN_FACE"

        results.append({
            "student_id": student_id,
            "student_code": student_code,
            "student_name": rec["student_name"],
            "presence_status": presence_status,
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
        "camera_context": "CLASSROOM",
        "faces_detected": len(faces),
        "presence_results": results,
        "message": f"Processed classroom presence for {len(faces)} face(s)",
    }


def get_camera_presence_summary(
    db: Session,
    camera_identifier: str,
    current_user: User,
    threshold_seconds: int | None = None,
) -> dict:
    """Calculate continuous presence & last-seen status for a classroom camera."""
    camera = db.scalar(select(Camera).where(Camera.camera_identifier == camera_identifier))
    if camera:
        _assert_camera_access(current_user, camera, db)

    window = threshold_seconds if threshold_seconds is not None else settings.LAST_SEEN_THRESHOLD_SECONDS
    now = datetime.now(timezone.utc)

    # Query recent CLASSROOM_PRESENCE_DETECTED monitoring events for this camera
    stmt = (
        select(MonitoringEvent)
        .where(
            MonitoringEvent.camera_id == camera_identifier,
            MonitoringEvent.event_type == MonitoringEventType.CLASSROOM_PRESENCE_DETECTED.value,
        )
        .order_by(MonitoringEvent.created_at.desc())
    )

    events = db.scalars(stmt).all()

    last_seen_map: dict[int, tuple[datetime, str, str]] = {}
    for ev in events:
        if ev.student_id and ev.student_id not in last_seen_map:
            # First occurrence is the most recent due to desc order
            last_seen_map[ev.student_id] = (ev.created_at, ev.student_code or "", ev.details or "")

    presence_list = []
    # If camera has an assigned section_id, include enrolled students in the summary
    section_students = []
    if camera and camera.section_id:
        section_students = db.scalars(
            select(Student).where(Student.section_id == camera.section_id, Student.is_active == True)
        ).all()

    processed_student_ids = set()

    for s in section_students:
        processed_student_ids.add(s.id)
        if s.id in last_seen_map:
            last_dt, code, _ = last_seen_map[s.id]
            # Handle naive vs tz-aware dt comparison
            dt_cmp = last_dt if last_dt.tzinfo else last_dt.replace(tzinfo=timezone.utc)
            elapsed = int((now - dt_cmp).total_seconds())
            st = "PRESENT" if elapsed <= window else "NOT_RECENTLY_DETECTED"
            presence_list.append({
                "student_id": s.id,
                "student_code": s.student_id,
                "full_name": s.full_name,
                "last_seen_at": last_dt,
                "seconds_since_last_seen": elapsed,
                "presence_status": st,
            })
        else:
            presence_list.append({
                "student_id": s.id,
                "student_code": s.student_id,
                "full_name": s.full_name,
                "last_seen_at": None,
                "seconds_since_last_seen": None,
                "presence_status": "NOT_RECENTLY_DETECTED",
            })

    # Add any observed students not in section_students list
    for stu_id, (last_dt, code, details) in last_seen_map.items():
        if stu_id not in processed_student_ids:
            dt_cmp = last_dt if last_dt.tzinfo else last_dt.replace(tzinfo=timezone.utc)
            elapsed = int((now - dt_cmp).total_seconds())
            st = "PRESENT" if elapsed <= window else "NOT_RECENTLY_DETECTED"
            presence_list.append({
                "student_id": stu_id,
                "student_code": code,
                "full_name": None,
                "last_seen_at": last_dt,
                "seconds_since_last_seen": elapsed,
                "presence_status": st,
            })

    return {
        "camera_identifier": camera_identifier,
        "section_id": camera.section_id if camera else None,
        "threshold_seconds": window,
        "total_observed": len(presence_list),
        "present_count": sum(1 for p in presence_list if p["presence_status"] == "PRESENT"),
        "presence_summary": presence_list,
    }


def get_camera_entries(
    db: Session,
    camera_identifier: str,
    current_user: User,
    limit: int = 50,
) -> dict:
    """Retrieve recent entry events for an entrance camera."""
    camera = db.scalar(select(Camera).where(Camera.camera_identifier == camera_identifier))
    if camera:
        _assert_camera_access(current_user, camera, db)

    stmt = (
        select(MonitoringEvent)
        .where(
            MonitoringEvent.camera_id == camera_identifier,
            MonitoringEvent.event_type == MonitoringEventType.ENTRY_DETECTED.value,
        )
        .order_by(MonitoringEvent.id.desc())
        .limit(limit)
    )

    events = db.scalars(stmt).all()
    return {
        "camera_identifier": camera_identifier,
        "total": len(events),
        "items": [
            {
                "id": e.id,
                "camera_id": e.camera_id,
                "student_id": e.student_id,
                "student_code": e.student_code,
                "event_type": e.event_type,
                "event_time": e.event_time,
                "confidence": e.confidence,
                "status": e.status,
                "details": e.details,
            }
            for e in events
        ],
    }
