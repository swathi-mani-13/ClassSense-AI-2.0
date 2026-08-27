"""Recognition-event ingestion service (Stage 6 integration layer)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import assert_class_access, assert_department_access
from app.core.config import settings
from app.models.recognition import RecognitionEvent, RecognitionStatus
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.recognition import RecognitionEventCreate
from app.services.attendance_integration import handoff_recognized_event
from app.services.auth_service import record_audit

RECOGNITION_ACCEPTED = "RECOGNITION_ACCEPTED"
RECOGNITION_REJECTED = "RECOGNITION_REJECTED"
UNKNOWN_FACE = "UNKNOWN_FACE"


def create_recognition_event(db, current_user, payload, ip_address) -> dict:
    """Validate, authorize and persist a recognition event."""
    student_id = (payload.student_id or "").strip() or None

    # --- Unknown face: never auto-create a Student. ---
    if student_id is None:
        event = RecognitionEvent(
            student_fk=None,
            student_id=None,
            student_name=None,
            confidence=payload.confidence,
            camera_id=payload.camera_id,
            section_id=None,
            department_id=current_user.department_id,
            status=RecognitionStatus.UNKNOWN,
            duplicate=False,
            submitted_by=current_user.id,
            recognized_at=payload.recognized_at or datetime.now(timezone.utc),
        )
        db.add(event)
        db.flush()
        record_audit(
            db,
            action=UNKNOWN_FACE,
            status_value="SUCCESS",
            user=current_user,
            department_id=current_user.department_id,
            ip_address=ip_address,
            detail=f"camera={payload.camera_id}; confidence={payload.confidence}",
        )
        db.commit()
        db.refresh(event)
        return handoff_recognized_event(_to_response(event))

    # --- Resolve official student identity (never auto-create). ---
    student = db.scalar(select(Student).where(Student.student_id == student_id))
    if student is None:
        record_audit(
            db,
            action=RECOGNITION_REJECTED,
            status_value="FAILURE",
            user=current_user,
            department_id=current_user.department_id,
            ip_address=ip_address,
            detail=f"student_id={student_id}; reason=STUDENT_NOT_FOUND",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    if not student.is_active:
        record_audit(
            db,
            action=RECOGNITION_REJECTED,
            status_value="FAILURE",
            user=current_user,
            department_id=student.department_id,
            ip_address=ip_address,
            detail=f"student_id={student_id}; reason=STUDENT_INACTIVE",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Student is not active.",
        )

    # --- Class-context consistency (client value is never trusted). ---
    if payload.section_id is not None:
        if student.section_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Student has no assigned section; cannot verify class context.",
            )
        if payload.section_id != student.section_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="section_id does not match the student's assigned section.",
            )

    # --- Authorization from DB relationships, never client-supplied. ---
    _authorize_current_user(db, current_user, student)

    # --- Classify confidence against the configured (never hard-coded) threshold. ---
    status_kind = (
        RecognitionStatus.RECOGNIZED
        if payload.confidence >= settings.RECOGNITION_CONFIDENCE_THRESHOLD
        else RecognitionStatus.LOW_CONFIDENCE
    )

    # --- Metadata-only duplicate indicator (no attendance dedup). ---
    is_duplicate = _has_recent_event(db, student.id)

    event = RecognitionEvent(
        student_fk=student.id,
        student_id=student.student_id,
        student_name=student.full_name,
        confidence=payload.confidence,
        camera_id=payload.camera_id,
        section_id=student.section_id,
        department_id=student.department_id,
        status=status_kind,
        duplicate=is_duplicate,
        submitted_by=current_user.id,
        recognized_at=payload.recognized_at or datetime.now(timezone.utc),
    )
    db.add(event)
    db.flush()
    record_audit(
        db,
        action=RECOGNITION_ACCEPTED,
        status_value="SUCCESS",
        user=current_user,
        department_id=student.department_id,
        ip_address=ip_address,
        detail=(
            f"student_id={student_id}; role={current_user.role.value}; "
            f"camera={payload.camera_id}; confidence={payload.confidence}; "
            f"status={status_kind.value}; duplicate={is_duplicate}"
        )[:500],
    )
    db.commit()
    db.refresh(event)
    return handoff_recognized_event(_to_response(event))


def _authorize_current_user(db: Session, current_user: User, student: Student) -> None:
    """Authorize a recognition event for a resolved student.

    - ADMIN: college-wide.
    - HOD: same department.
    - CLASS_ADVISOR: must be actively assigned to the student's section.
    """
    if current_user.role is UserRole.ADMIN:
        return
    if current_user.role is UserRole.HOD:
        assert_department_access(current_user, student.department_id)
        return
    # CLASS_ADVISOR
    if student.section_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student has no assigned section; Class Advisor access cannot be verified.",
        )
    assert_class_access(current_user, student.section, db)


def _has_recent_event(db: Session, student_fk: int) -> bool:
    """True when the same student already has a recent recognition event."""
    window = datetime.now(timezone.utc) - timedelta(
        seconds=settings.RECOGNITION_DUPLICATE_WINDOW_SECONDS
    )
    count = db.scalar(
        select(func.count())
        .select_from(RecognitionEvent)
        .where(
            RecognitionEvent.student_fk == student_fk,
            RecognitionEvent.created_at >= window,
        )
    )
    return bool(count and count > 0)


def _to_response(event) -> dict:
    """Map the ORM row to the clean public response dict."""
    return {
        "event_id": event.id,
        "student_id": event.student_id,
        "student_name": event.student_name,
        "confidence": event.confidence,
        "camera_id": event.camera_id,
        "status": event.status.value if hasattr(event.status, "value") else event.status,
        "recognized_at": event.recognized_at,
        "department_id": event.department_id,
        "section_id": event.section_id,
        "duplicate": event.duplicate,
    }