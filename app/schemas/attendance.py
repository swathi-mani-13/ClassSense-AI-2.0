"""Pydantic schemas for Attendance recording & decision engine (Stage 11 backend)."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.attendance import AttendanceSource, AttendanceStatus


class AttendanceRecordCreate(BaseModel):
    """Payload to manually record or override student attendance."""

    student_id: int
    attendance_date: date | None = None
    status: AttendanceStatus = AttendanceStatus.PRESENT
    source: AttendanceSource = AttendanceSource.MANUAL
    remarks: str | None = Field(None, max_length=255)


class AttendanceRecordRead(BaseModel):
    """Public read representation of an attendance record."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: int
    student_id: int
    student_code: str
    attendance_date: date
    marked_at: datetime
    status: AttendanceStatus
    source: AttendanceSource
    camera_id: str | None = None
    camera_context: str | None = None
    monitoring_event_id: int | None = None
    section_id: int | None = None
    department_id: int | None = None
    remarks: str | None = None
    created_at: datetime
    updated_at: datetime


class AttendanceDecisionResponse(BaseModel):
    """Response summary returned by recognition pipeline after attendance evaluation."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    attendance_created: bool
    status: AttendanceStatus | None = None
    attendance_id: int | None = None
    reason: str
    student_id: int | None = None
    student_code: str | None = None
