"""Live Monitoring & Alert service (Stage 9 backend).

Provides business logic for monitoring events, camera health monitoring, alert
lifecycle management (open, acknowledge, resolve), RBAC scope isolation, audit
logging, and deterministic anomaly detection triggers.
"""

from __future__ import annotations

from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import assert_class_access, assert_department_access, department_scope
from app.models.academic import Section
from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertType
from app.models.audit import AuditLog
from app.models.camera import Camera, CameraStatus
from app.models.monitoring import (
    MonitoringEvent,
    MonitoringEventStatus,
    MonitoringEventType,
)
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.monitoring import CameraHealthUpdate, MonitoringEventCreate
from app.services.crud_service import paginate, pagination_params
from app.services.master_data_service import assigned_section_ids

# Audit log action constants
ALERT_CREATED = "ALERT_CREATED"
ALERT_ACKNOWLEDGED = "ALERT_ACKNOWLEDGED"
ALERT_RESOLVED = "ALERT_RESOLVED"
MONITORING_EVENT_RECORDED = "MONITORING_EVENT_RECORDED"
CAMERA_HEALTH_CHANGED = "CAMERA_HEALTH_CHANGED"


def record_monitoring_event(
    db: Session,
    payload: MonitoringEventCreate,
    current_user: User | None = None,
) -> dict:
    """Record a camera/student monitoring event and trigger alerts if warranted."""
    # Scope validation if performed by a staff user
    if current_user is not None and current_user.role is not UserRole.ADMIN:
        if payload.department_id is not None:
            assert_department_access(current_user, payload.department_id)
        if payload.section_id is not None:
            sec = db.get(Section, payload.section_id)
            if sec:
                assert_class_access(current_user, sec, db)

    # Resolve camera FK if identifier is provided
    camera_fk = payload.camera_fk
    camera_obj = None
    if payload.camera_id and camera_fk is None:
        camera_obj = db.scalar(
            select(Camera).where(Camera.camera_identifier == payload.camera_id)
        )
        if camera_obj:
            camera_fk = camera_obj.id

    # Resolve student FK if code is provided
    student_fk = payload.student_id
    student_obj = None
    if payload.student_code and student_fk is None:
        student_obj = db.scalar(
            select(Student).where(Student.student_id == payload.student_code)
        )
        if student_obj:
            student_fk = student_obj.id
    elif student_fk is not None:
        student_obj = db.get(Student, student_fk)

    dept_id = payload.department_id
    sec_id = payload.section_id
    if student_obj:
        if dept_id is None:
            dept_id = student_obj.department_id
        if sec_id is None:
            sec_id = student_obj.section_id
    elif camera_obj:
        if dept_id is None:
            dept_id = camera_obj.department_id
        if sec_id is None:
            sec_id = camera_obj.section_id

    event_time = payload.event_time or datetime.now(timezone.utc)
    event_status = (
        payload.status.value
        if isinstance(payload.status, MonitoringEventStatus)
        else payload.status
    )
    event_type = (
        payload.event_type.value
        if isinstance(payload.event_type, MonitoringEventType)
        else payload.event_type
    )

    event = MonitoringEvent(
        camera_id=payload.camera_id,
        camera_fk=camera_fk,
        student_id=student_fk,
        student_code=payload.student_code or (student_obj.student_id if student_obj else None),
        section_id=sec_id,
        department_id=dept_id,
        event_type=event_type,
        event_time=event_time,
        confidence=payload.confidence,
        status=event_status,
        details=payload.details,
        metadata_json=payload.metadata_json,
    )
    db.add(event)
    db.flush()
    db.refresh(event)

    # Auto-trigger alerts based on event type
    _process_event_alerts(db, event)

    if current_user:
        _record_audit(
            db,
            MONITORING_EVENT_RECORDED,
            current_user,
            f"event_id={event.id}; type={event.event_type}; status={event.status}",
            dept_id,
        )

    db.commit()
    db.refresh(event)
    return _monitoring_event_to_dict(event)


def list_monitoring_events(
    db: Session,
    current_user: User,
    camera_id: str | None = None,
    student_id: int | None = None,
    event_type: str | None = None,
    status_filter: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """List monitoring events visible to caller's scope with optional filters."""
    stmt = select(MonitoringEvent).order_by(MonitoringEvent.id.desc())

    # RBAC scope filtering
    if current_user.role is UserRole.HOD:
        stmt = stmt.where(MonitoringEvent.department_id == current_user.department_id)
    elif current_user.role is UserRole.CLASS_ADVISOR:
        assigned = assigned_section_ids(db, current_user)
        if assigned:
            stmt = stmt.where(MonitoringEvent.section_id.in_(assigned))
        else:
            stmt = stmt.where(MonitoringEvent.id == -1)

    # Additional query filters
    if camera_id:
        stmt = stmt.where(MonitoringEvent.camera_id == camera_id)
    if student_id:
        stmt = stmt.where(MonitoringEvent.student_id == student_id)
    if event_type:
        stmt = stmt.where(MonitoringEvent.event_type == event_type)
    if status_filter:
        stmt = stmt.where(MonitoringEvent.status == status_filter)
    if start_time:
        stmt = stmt.where(MonitoringEvent.event_time >= start_time)
    if end_time:
        stmt = stmt.where(MonitoringEvent.event_time <= end_time)

    rows, total, cur_page, total_pages = paginate(db, stmt, page, page_size)
    return {
        "items": [_monitoring_event_to_dict(r) for r in rows],
        "total": total,
        "page": cur_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def get_camera_events(
    db: Session,
    camera_id_param: str | int,
    current_user: User,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """Get monitoring events for a specific camera, checking scope."""
    # Find camera entity if exists
    camera = None
    if isinstance(camera_id_param, int) or (isinstance(camera_id_param, str) and camera_id_param.isdigit()):
        camera = db.get(Camera, int(camera_id_param))
    if camera is None and isinstance(camera_id_param, str):
        camera = db.scalar(select(Camera).where(Camera.camera_identifier == camera_id_param))

    if camera:
        _assert_camera_access(current_user, camera, db)

    stmt = select(MonitoringEvent).order_by(MonitoringEvent.id.desc())
    if camera:
        stmt = stmt.where(
            (MonitoringEvent.camera_fk == camera.id)
            | (MonitoringEvent.camera_id == camera.camera_identifier)
        )
    else:
        stmt = stmt.where(MonitoringEvent.camera_id == str(camera_id_param))

    # Apply RBAC restriction
    if current_user.role is UserRole.HOD:
        stmt = stmt.where(MonitoringEvent.department_id == current_user.department_id)
    elif current_user.role is UserRole.CLASS_ADVISOR:
        assigned = assigned_section_ids(db, current_user)
        if assigned:
            stmt = stmt.where(MonitoringEvent.section_id.in_(assigned))
        else:
            stmt = stmt.where(MonitoringEvent.id == -1)

    rows, total, cur_page, total_pages = paginate(db, stmt, page, page_size)
    return {
        "items": [_monitoring_event_to_dict(r) for r in rows],
        "total": total,
        "page": cur_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def get_student_events(
    db: Session,
    student_id: int,
    current_user: User,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """Get monitoring events for a specific student, checking scope."""
    student = db.get(Student, student_id)
    if student is None or not student.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found",
        )

    _assert_student_access(current_user, student, db)

    stmt = select(MonitoringEvent).where(
        (MonitoringEvent.student_id == student.id)
        | (MonitoringEvent.student_code == student.student_id)
    ).order_by(MonitoringEvent.id.desc())

    rows, total, cur_page, total_pages = paginate(db, stmt, page, page_size)
    return {
        "items": [_monitoring_event_to_dict(r) for r in rows],
        "total": total,
        "page": cur_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def update_camera_health(
    db: Session,
    current_user: User,
    camera_id: int,
    payload: CameraHealthUpdate,
) -> dict:
    """Update camera status, record health change event, and create alert if needed."""
    camera = db.get(Camera, camera_id)
    if camera is None or not camera.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found",
        )

    _assert_camera_access(current_user, camera, db)

    old_status = camera.status.value if hasattr(camera.status, "value") else str(camera.status)
    new_status_val = payload.status.value if hasattr(payload.status, "value") else str(payload.status)

    camera.status = new_status_val
    db.flush()
    db.refresh(camera)

    # Determine monitoring event type
    if new_status_val == CameraStatus.OFFLINE.value:
        event_type = MonitoringEventType.CAMERA_OFFLINE.value
        event_status = MonitoringEventStatus.ALERT.value
    elif new_status_val in (CameraStatus.DEGRADED.value, CameraStatus.ERROR.value):
        event_type = MonitoringEventType.CAMERA_DEGRADED.value
        event_status = MonitoringEventStatus.WARNING.value
    elif new_status_val == CameraStatus.ONLINE.value:
        event_type = MonitoringEventType.CAMERA_RECOVERED.value
        event_status = MonitoringEventStatus.NORMAL.value
    else:
        event_type = MonitoringEventType.CAMERA_DEGRADED.value
        event_status = MonitoringEventStatus.WARNING.value

    detail_msg = f"Camera status changed from {old_status} to {new_status_val}"
    if payload.details:
        detail_msg += f": {payload.details}"

    event = MonitoringEvent(
        camera_id=camera.camera_identifier,
        camera_fk=camera.id,
        section_id=camera.section_id,
        department_id=camera.department_id,
        event_type=event_type,
        event_time=datetime.now(timezone.utc),
        status=event_status,
        details=detail_msg,
    )
    db.add(event)
    db.flush()

    # Generate alert if camera went OFFLINE, DEGRADED, or ERROR
    if new_status_val in (CameraStatus.OFFLINE.value, CameraStatus.ERROR.value, CameraStatus.DEGRADED.value):
        severity = (
            AlertSeverity.CRITICAL.value
            if new_status_val in (CameraStatus.OFFLINE.value, CameraStatus.ERROR.value)
            else AlertSeverity.WARNING.value
        )
        alert_type = (
            AlertType.CAMERA_OFFLINE.value
            if new_status_val == CameraStatus.OFFLINE.value
            else AlertType.SYSTEM_ERROR.value
        )
        alert = Alert(
            alert_type=alert_type,
            severity=severity,
            status=AlertStatus.OPEN.value,
            camera_id=camera.camera_identifier,
            camera_fk=camera.id,
            section_id=camera.section_id,
            department_id=camera.department_id,
            message=f"Camera '{camera.name}' ({camera.camera_identifier}) changed status to {new_status_val}",
        )
        db.add(alert)
        db.flush()
        _record_audit(
            db,
            ALERT_CREATED,
            current_user,
            f"alert_id={alert.id}; type={alert.alert_type}; camera={camera.camera_identifier}",
            camera.department_id,
        )

    _record_audit(
        db,
        CAMERA_HEALTH_CHANGED,
        current_user,
        f"camera_id={camera.id}; status={new_status_val}; detail={detail_msg}",
        camera.department_id,
    )

    db.commit()
    db.refresh(camera)
    return {
        "id": camera.id,
        "camera_identifier": camera.camera_identifier,
        "name": camera.name,
        "location": camera.location,
        "status": camera.status.value if hasattr(camera.status, "value") else camera.status,
        "section_id": camera.section_id,
        "department_id": camera.department_id,
        "updated_at": camera.updated_at,
    }


def get_cameras_health(db: Session, current_user: User) -> list[dict]:
    """Retrieve operational status for cameras visible to current user."""
    stmt = select(Camera).where(Camera.is_active.is_(True))
    if current_user.role is not UserRole.ADMIN:
        dept_scope = department_scope(current_user)
        stmt = stmt.where(Camera.department_id == dept_scope)
        if current_user.role is UserRole.CLASS_ADVISOR:
            assigned = assigned_section_ids(db, current_user)
            if assigned:
                stmt = stmt.where(
                    (Camera.section_id.in_(assigned)) | (Camera.section_id.is_(None))
                )
            else:
                stmt = stmt.where(Camera.id == -1)

    cameras = db.scalars(stmt).all()
    return [
        {
            "id": c.id,
            "camera_identifier": c.camera_identifier,
            "name": c.name,
            "location": c.location,
            "status": c.status.value if hasattr(c.status, "value") else c.status,
            "section_id": c.section_id,
            "department_id": c.department_id,
            "updated_at": c.updated_at,
        }
        for c in cameras
    ]


def list_alerts(
    db: Session,
    current_user: User,
    status_filter: str | None = None,
    severity_filter: str | None = None,
    alert_type_filter: str | None = None,
    camera_id: str | None = None,
    student_id: int | None = None,
    section_id: int | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """List administrative alerts visible to caller's scope with filters."""
    stmt = select(Alert).order_by(Alert.id.desc())

    # RBAC scope filtering
    if current_user.role is UserRole.HOD:
        stmt = stmt.where(Alert.department_id == current_user.department_id)
    elif current_user.role is UserRole.CLASS_ADVISOR:
        assigned = assigned_section_ids(db, current_user)
        if assigned:
            stmt = stmt.where(Alert.section_id.in_(assigned))
        else:
            stmt = stmt.where(Alert.id == -1)

    # Additional query filters
    if status_filter:
        stmt = stmt.where(Alert.status == status_filter)
    if severity_filter:
        stmt = stmt.where(Alert.severity == severity_filter)
    if alert_type_filter:
        stmt = stmt.where(Alert.alert_type == alert_type_filter)
    if camera_id:
        stmt = stmt.where(Alert.camera_id == camera_id)
    if student_id:
        stmt = stmt.where(Alert.student_id == student_id)
    if section_id:
        stmt = stmt.where(Alert.section_id == section_id)
    if start_time:
        stmt = stmt.where(Alert.created_at >= start_time)
    if end_time:
        stmt = stmt.where(Alert.created_at <= end_time)

    rows, total, cur_page, total_pages = paginate(db, stmt, page, page_size)
    return {
        "items": [_alert_to_dict(r) for r in rows],
        "total": total,
        "page": cur_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def get_alert(db: Session, alert_id: int, current_user: User) -> dict:
    """Fetch single alert, asserting RBAC scope."""
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )

    _assert_alert_access(current_user, alert, db)
    return _alert_to_dict(alert)


def acknowledge_alert(db: Session, alert_id: int, current_user: User) -> dict:
    """Acknowledge an open alert."""
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )

    _assert_alert_access(current_user, alert, db)

    now = datetime.now(timezone.utc)
    alert.status = AlertStatus.ACKNOWLEDGED.value
    alert.acknowledged_at = now
    alert.acknowledged_by = current_user.id

    db.flush()
    _record_audit(
        db,
        ALERT_ACKNOWLEDGED,
        current_user,
        f"alert_id={alert.id}; status=ACKNOWLEDGED; acknowledged_by={current_user.id}",
        alert.department_id,
    )
    db.commit()
    db.refresh(alert)
    return {
        "id": alert.id,
        "status": alert.status.value if hasattr(alert.status, "value") else alert.status,
        "acknowledged_at": alert.acknowledged_at,
        "acknowledged_by": alert.acknowledged_by,
        "resolved_at": alert.resolved_at,
        "resolved_by": alert.resolved_by,
        "message": f"Alert {alert.id} successfully acknowledged by {current_user.full_name}",
    }


def resolve_alert(db: Session, alert_id: int, current_user: User) -> dict:
    """Resolve an open or acknowledged alert."""
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )

    _assert_alert_access(current_user, alert, db)

    now = datetime.now(timezone.utc)
    alert.status = AlertStatus.RESOLVED.value
    alert.resolved_at = now
    alert.resolved_by = current_user.id
    if alert.acknowledged_at is None:
        alert.acknowledged_at = now
        alert.acknowledged_by = current_user.id

    db.flush()
    _record_audit(
        db,
        ALERT_RESOLVED,
        current_user,
        f"alert_id={alert.id}; status=RESOLVED; resolved_by={current_user.id}",
        alert.department_id,
    )
    db.commit()
    db.refresh(alert)
    return {
        "id": alert.id,
        "status": alert.status.value if hasattr(alert.status, "value") else alert.status,
        "acknowledged_at": alert.acknowledged_at,
        "acknowledged_by": alert.acknowledged_by,
        "resolved_at": alert.resolved_at,
        "resolved_by": alert.resolved_by,
        "message": f"Alert {alert.id} successfully resolved by {current_user.full_name}",
    }


# --- Anomaly Detection Foundation Helpers ---

def check_rapid_repeat_detections(
    db: Session,
    student_id: int,
    camera_id: str,
    window_seconds: int = 60,
) -> bool:
    """Check if the same student was repeatedly detected in a short time window."""
    events = db.scalars(
        select(MonitoringEvent).where(
            MonitoringEvent.student_id == student_id,
            MonitoringEvent.camera_id == camera_id,
        ).order_by(MonitoringEvent.event_time.desc()).limit(5)
    ).all()
    if len(events) >= 2:
        diff = (events[0].event_time - events[1].event_time).total_seconds()
        if abs(diff) < window_seconds:
            return True
    return False


def check_conflicting_locations(
    db: Session,
    student_id: int,
    window_minutes: int = 5,
) -> bool:
    """Check if a student was detected at two different cameras within a short interval."""
    events = db.scalars(
        select(MonitoringEvent).where(
            MonitoringEvent.student_id == student_id,
            MonitoringEvent.camera_id.isnot(None),
        ).order_by(MonitoringEvent.event_time.desc()).limit(2)
    ).all()
    if len(events) == 2:
        if events[0].camera_id != events[1].camera_id:
            diff = (events[0].event_time - events[1].event_time).total_seconds()
            if abs(diff) < (window_minutes * 60):
                return True
    return False


def check_low_attendance_threshold(
    db: Session,
    section_id: int,
    present_count: int,
    total_students: int,
    threshold_percentage: float = 75.0,
) -> bool:
    """Check if attendance percentage falls below a configured threshold."""
    if total_students <= 0:
        return False
    percentage = (present_count / total_students) * 100.0
    return percentage < threshold_percentage


# --- Internal Helper Functions ---

def _process_event_alerts(db: Session, event: MonitoringEvent) -> None:
    """Auto-generate an alert if the event represents a critical condition."""
    alert_type_map = {
        MonitoringEventType.CAMERA_OFFLINE.value: (AlertType.CAMERA_OFFLINE.value, AlertSeverity.CRITICAL.value),
        MonitoringEventType.UNKNOWN_FACE_DETECTED.value: (AlertType.UNKNOWN_FACE.value, AlertSeverity.WARNING.value),
        MonitoringEventType.ATTENDANCE_ANOMALY.value: (AlertType.ATTENDANCE_ANOMALY.value, AlertSeverity.WARNING.value),
        MonitoringEventType.DUPLICATE_DETECTION.value: (AlertType.DUPLICATE_DETECTION.value, AlertSeverity.INFO.value),
        MonitoringEventType.LOW_ATTENDANCE_WARNING.value: (AlertType.LOW_ATTENDANCE.value, AlertSeverity.WARNING.value),
        MonitoringEventType.STUDENT_ABSENCE_DETECTED.value: (AlertType.ABSENCE_DETECTED.value, AlertSeverity.INFO.value),
    }

    key = event.event_type.value if hasattr(event.event_type, "value") else str(event.event_type)
    if key in alert_type_map:
        a_type, severity = alert_type_map[key]
        msg = f"Alert generated from event {event.id} ({key})"
        if event.details:
            msg += f": {event.details}"
        alert = Alert(
            alert_type=a_type,
            severity=severity,
            status=AlertStatus.OPEN.value,
            camera_id=event.camera_id,
            camera_fk=event.camera_fk,
            student_id=event.student_id,
            section_id=event.section_id,
            department_id=event.department_id,
            message=msg,
        )
        db.add(alert)
        db.flush()


def _assert_camera_access(user: User, camera: Camera, db: Session) -> None:
    if user.role is UserRole.ADMIN:
        return
    if camera.department_id is not None and camera.department_id != user.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this camera is forbidden",
        )
    if user.role is UserRole.CLASS_ADVISOR and camera.section_id is not None:
        assigned = assigned_section_ids(db, user)
        if camera.section_id not in assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this camera is forbidden",
            )


def _assert_student_access(user: User, student: Student, db: Session) -> None:
    if user.role is UserRole.ADMIN:
        return
    if student.department_id != user.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this student is forbidden",
        )
    if user.role is UserRole.CLASS_ADVISOR:
        assigned = assigned_section_ids(db, user)
        if student.section_id not in assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this student is forbidden",
            )


def _assert_alert_access(user: User, alert: Alert, db: Session) -> None:
    if user.role is UserRole.ADMIN:
        return
    if alert.department_id is not None and alert.department_id != user.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this alert is forbidden",
        )
    if user.role is UserRole.CLASS_ADVISOR and alert.section_id is not None:
        assigned = assigned_section_ids(db, user)
        if alert.section_id not in assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this alert is forbidden",
            )


def _record_audit(
    db: Session,
    action: str,
    user: User,
    detail: str,
    department_id: int | None = None,
) -> None:
    entry = AuditLog(
        user_id=user.id,
        role=user.role.value if hasattr(user.role, "value") else str(user.role),
        department_id=department_id or user.department_id,
        action=action,
        status="SUCCESS",
        detail=detail,
        ip_address=None,
    )
    db.add(entry)


def _monitoring_event_to_dict(e: MonitoringEvent) -> dict:
    return {
        "id": e.id,
        "camera_id": e.camera_id,
        "camera_fk": e.camera_fk,
        "student_id": e.student_id,
        "student_code": e.student_code,
        "section_id": e.section_id,
        "department_id": e.department_id,
        "event_type": e.event_type.value if hasattr(e.event_type, "value") else str(e.event_type),
        "event_time": e.event_time,
        "confidence": e.confidence,
        "status": e.status.value if hasattr(e.status, "value") else str(e.status),
        "details": e.details,
        "metadata_json": e.metadata_json,
        "created_at": e.created_at,
    }


def _alert_to_dict(a: Alert) -> dict:
    return {
        "id": a.id,
        "alert_type": a.alert_type.value if hasattr(a.alert_type, "value") else str(a.alert_type),
        "severity": a.severity.value if hasattr(a.severity, "value") else str(a.severity),
        "status": a.status.value if hasattr(a.status, "value") else str(a.status),
        "camera_id": a.camera_id,
        "camera_fk": a.camera_fk,
        "student_id": a.student_id,
        "section_id": a.section_id,
        "department_id": a.department_id,
        "message": a.message,
        "created_at": a.created_at,
        "acknowledged_at": a.acknowledged_at,
        "resolved_at": a.resolved_at,
        "acknowledged_by": a.acknowledged_by,
        "resolved_by": a.resolved_by,
    }
