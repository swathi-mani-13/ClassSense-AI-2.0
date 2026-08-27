"""Stage 11 Attendance Management & Recording endpoints.

GET  /api/v1/attendance                          List attendance records (scoped, filtered).
POST /api/v1/attendance                          Manually record or override student attendance.
GET  /api/v1/attendance/{id}                     Fetch single attendance record details.
GET  /api/v1/students/{student_id}/attendance    Student attendance history.
GET  /api/v1/sections/{section_id}/attendance    Section attendance list.

Authorization: ADMIN college-wide; HOD own department; CLASS_ADVISOR assigned sections.
"""

from __future__ import annotations

from datetime import date
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.auth import require_active_user
from app.database import get_db
from app.models.user import User
from app.schemas.attendance import AttendanceRecordCreate, AttendanceRecordRead
from app.services.attendance_service import (
    create_manual_attendance,
    get_attendance_record,
    list_attendance_records,
)
from app.services.crud_service import pagination_params

router = APIRouter(prefix="/api/v1/attendance", tags=["attendance"])


@router.get(
    "",
    response_model=dict,
    summary="List attendance records (scoped)",
    description=(
        "ADMIN sees all attendance; HOD sees department attendance; "
        "CLASS_ADVISOR sees assigned section attendance. Supports filtering by "
        "student_id, section_id, department_id, date, date-range, status, and source."
    ),
)
def api_list_attendance(
    student_id: int | None = Query(None, description="Filter by student database ID"),
    section_id: int | None = Query(None, description="Filter by section ID"),
    department_id: int | None = Query(None, description="Filter by department ID"),
    attendance_date: date | None = Query(None, description="Filter by specific attendance date (YYYY-MM-DD)"),
    start_date: date | None = Query(None, description="ISO start date filter"),
    end_date: date | None = Query(None, description="ISO end date filter"),
    status: str | None = Query(None, description="Filter by status (PRESENT, LATE, ABSENT)"),
    source: str | None = Query(None, description="Filter by source (FACE_RECOGNITION, MANUAL, SYSTEM)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    page, page_size = pagination_params(page=page, page_size=page_size)
    return list_attendance_records(
        db=db,
        current_user=current_user,
        student_id=student_id,
        section_id=section_id,
        department_id=department_id,
        attendance_date=attendance_date,
        start_date=start_date,
        end_date=end_date,
        status_filter=status,
        source_filter=source,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=AttendanceRecordRead,
    status_code=status.HTTP_201_CREATED,
    summary="Record or override manual attendance",
    description="Manually record or update student attendance within caller's scope.",
)
def api_create_manual_attendance(
    payload: AttendanceRecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return create_manual_attendance(db, current_user, payload)


@router.get(
    "/{attendance_id}",
    response_model=AttendanceRecordRead,
    summary="Get attendance record",
    description="Fetch single attendance record by ID within caller's authorized scope.",
)
def api_get_attendance_record(
    attendance_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return get_attendance_record(db, attendance_id, current_user)
