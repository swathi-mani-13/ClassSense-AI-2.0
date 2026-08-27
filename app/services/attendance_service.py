"""Attendance Decision Engine & Recording Service (Stage 11 backend).

Business logic for:
1. Converting recognized student events to attendance records
2. Daily duplicate prevention ((student_id, attendance_date) uniqueness)
3. Preserving traceability (event_id, camera_id, student_id)
4. Manual attendance creation & administrative query scoping
5. Audit logging (ATTENDANCE_MARKED, MANUAL_ATTENDANCE_RECORDED)
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import assert_class_access, assert_department_access
from app.models.academic import Section
from app.models.attendance import (
    AttendanceRecord,
    AttendanceSource,
    AttendanceStatus,
)
from app.models.audit import AuditLog
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.attendance import AttendanceRecordCreate
from app.services.crud_service import paginate, pagination_params
from app.services.master_data_service import assigned_section_ids

ATTENDANCE_MARKED = "ATTENDANCE_MARKED"
MANUAL_ATTENDANCE_RECORDED = "MANUAL_ATTENDANCE_RECORDED"


def process_attendance_decision(
    db: Session,
    student_id: int,
    camera_id: str | None = None,
    camera_context: str | None = None,
    monitoring_event_id: int | None = None,
    attendance_date: date | None = None,
    status_val: AttendanceStatus = AttendanceStatus.PRESENT,
    source: AttendanceSource = AttendanceSource.FACE_RECOGNITION,
    current_user: User | None = None,
    remarks: str | None = None,
) -> tuple[AttendanceRecord, bool, str]:
    """Evaluate attendance decision and create record if not already marked for the date.

    Returns:
        (record: AttendanceRecord, created: bool, reason: str)
    """
    student = db.get(Student, student_id)
    if student is None or not student.is_active:
        return None, False, "STUDENT_NOT_FOUND"

    target_date = attendance_date or date.today()

    # Duplicate check: check if attendance for (student_id, attendance_date) already exists
    existing = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.student_id == student.id,
            AttendanceRecord.attendance_date == target_date,
        )
    )

    if existing:
        return existing, False, "ALREADY_MARKED"

    # Status & Source value resolution
    st_val = status_val.value if isinstance(status_val, AttendanceStatus) else status_val
    src_val = source.value if isinstance(source, AttendanceSource) else source

    record = AttendanceRecord(
        student_id=student.id,
        student_code=student.student_id,
        attendance_date=target_date,
        marked_at=datetime.now(timezone.utc),
        status=st_val,
        source=src_val,
        camera_id=camera_id,
        camera_context=camera_context,
        monitoring_event_id=monitoring_event_id,
        section_id=student.section_id,
        department_id=student.department_id,
        remarks=remarks,
    )
    db.add(record)
    db.flush()
    db.refresh(record)

    action = (
        MANUAL_ATTENDANCE_RECORDED
        if src_val == AttendanceSource.MANUAL.value
        else ATTENDANCE_MARKED
    )
    actor_info = current_user.full_name if current_user else "SYSTEM_RECOGNITION"

    _record_audit(
        db,
        action,
        current_user,
        f"attendance_id={record.id}; student_code={student.student_id}; "
        f"date={target_date}; status={st_val}; source={src_val}; actor={actor_info}",
        student.department_id,
    )

    db.commit()
    db.refresh(record)
    return record, True, "MARKED_PRESENT"


def create_manual_attendance(
    db: Session,
    current_user: User,
    payload: AttendanceRecordCreate,
) -> dict:
    """Manually record or update student attendance within caller's scope."""
    student = db.get(Student, payload.student_id)
    if student is None or not student.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found or inactive",
        )

    _assert_student_access(current_user, student, db)

    record, created, reason = process_attendance_decision(
        db=db,
        student_id=student.id,
        attendance_date=payload.attendance_date,
        status_val=payload.status,
        source=payload.source,
        current_user=current_user,
        remarks=payload.remarks,
    )

    if not created:
        # Update existing record status & remarks if override requested
        st_val = payload.status.value if isinstance(payload.status, AttendanceStatus) else payload.status
        src_val = payload.source.value if isinstance(payload.source, AttendanceSource) else payload.source
        record.status = st_val
        record.source = src_val
        if payload.remarks:
            record.remarks = payload.remarks
        db.flush()
        _record_audit(
            db,
            MANUAL_ATTENDANCE_RECORDED,
            current_user,
            f"attendance_id={record.id}; student_code={student.student_id}; "
            f"updated_status={st_val}; remarks={payload.remarks}",
            student.department_id,
        )
        db.commit()
        db.refresh(record)

    return _attendance_to_dict(record)


def list_attendance_records(
    db: Session,
    current_user: User,
    student_id: int | None = None,
    section_id: int | None = None,
    department_id: int | None = None,
    attendance_date: date | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    status_filter: str | None = None,
    source_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """List attendance records visible to caller's scope with filters."""
    stmt = select(AttendanceRecord).order_by(AttendanceRecord.id.desc())

    # RBAC scope filtering
    if current_user.role is UserRole.HOD:
        stmt = stmt.where(AttendanceRecord.department_id == current_user.department_id)
    elif current_user.role is UserRole.CLASS_ADVISOR:
        assigned = assigned_section_ids(db, current_user)
        if assigned:
            stmt = stmt.where(AttendanceRecord.section_id.in_(assigned))
        else:
            stmt = stmt.where(AttendanceRecord.id == -1)

    # Filter parameters
    if student_id:
        stmt = stmt.where(AttendanceRecord.student_id == student_id)
    if section_id:
        stmt = stmt.where(AttendanceRecord.section_id == section_id)
    if department_id:
        stmt = stmt.where(AttendanceRecord.department_id == department_id)
    if attendance_date:
        stmt = stmt.where(AttendanceRecord.attendance_date == attendance_date)
    if start_date:
        stmt = stmt.where(AttendanceRecord.attendance_date >= start_date)
    if end_date:
        stmt = stmt.where(AttendanceRecord.attendance_date <= end_date)
    if status_filter:
        stmt = stmt.where(AttendanceRecord.status == status_filter)
    if source_filter:
        stmt = stmt.where(AttendanceRecord.source == source_filter)

    rows, total, cur_page, total_pages = paginate(db, stmt, page, page_size)
    return {
        "items": [_attendance_to_dict(r) for r in rows],
        "total": total,
        "page": cur_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def get_attendance_record(db: Session, attendance_id: int, current_user: User) -> dict:
    """Fetch single attendance record, asserting caller's scope."""
    record = db.get(AttendanceRecord, attendance_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attendance record not found",
        )

    _assert_attendance_access(current_user, record, db)
    return _attendance_to_dict(record)


# --- Internal Scoping and Helper Functions ---

def _assert_student_access(user: User, student: Student, db: Session) -> None:
    if user.role is UserRole.ADMIN:
        return
    if student.department_id != user.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this student attendance is forbidden",
        )
    if user.role is UserRole.CLASS_ADVISOR:
        assigned = assigned_section_ids(db, user)
        if student.section_id not in assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this student attendance is forbidden",
            )


def _assert_attendance_access(user: User, record: AttendanceRecord, db: Session) -> None:
    if user.role is UserRole.ADMIN:
        return
    if record.department_id is not None and record.department_id != user.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this attendance record is forbidden",
        )
    if user.role is UserRole.CLASS_ADVISOR and record.section_id is not None:
        assigned = assigned_section_ids(db, user)
        if record.section_id not in assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this attendance record is forbidden",
            )


def _record_audit(
    db: Session,
    action: str,
    user: User | None,
    detail: str,
    department_id: int | None = None,
) -> None:
    entry = AuditLog(
        user_id=user.id if user else None,
        role=user.role.value if user and hasattr(user.role, "value") else (str(user.role) if user else "SYSTEM"),
        department_id=department_id or (user.department_id if user else None),
        action=action,
        status="SUCCESS",
        detail=detail,
        ip_address=None,
    )
    db.add(entry)


def _attendance_to_dict(r: AttendanceRecord) -> dict:
    return {
        "id": r.id,
        "student_id": r.student_id,
        "student_code": r.student_code,
        "attendance_date": r.attendance_date,
        "marked_at": r.marked_at,
        "status": r.status.value if hasattr(r.status, "value") else str(r.status),
        "source": r.source.value if hasattr(r.source, "value") else str(r.source),
        "camera_id": r.camera_id,
        "camera_context": r.camera_context,
        "monitoring_event_id": r.monitoring_event_id,
        "section_id": r.section_id,
        "department_id": r.department_id,
        "remarks": r.remarks,
        "created_at": r.created_at,
        "updated_at": r.updated_at,
    }
