"""Attendance Record model (Stage 11 backend attendance engine).

Stores daily student attendance status, recording source, timestamps,
camera context, section/department scopes, and link to the originating
MonitoringEvent.
"""

from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AttendanceStatus(str, enum.Enum):
    """Attendance status classifications."""

    PRESENT = "PRESENT"
    LATE = "LATE"
    ABSENT = "ABSENT"


class AttendanceSource(str, enum.Enum):
    """Source mode through which attendance was recorded."""

    FACE_RECOGNITION = "FACE_RECOGNITION"
    MANUAL = "MANUAL"
    SYSTEM = "SYSTEM"


class AttendanceRecord(Base):
    """A persisted attendance record for a student on a specific date."""

    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("student_id", "attendance_date", name="uq_student_daily_attendance"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"), nullable=False, index=True
    )
    # Official college student_id string snapshot (e.g. "STU001")
    student_code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # Local calendar date of attendance
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    # Timestamp when attendance was actually recorded
    marked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    status: Mapped[AttendanceStatus] = mapped_column(
        String(20), nullable=False, default=AttendanceStatus.PRESENT, index=True
    )
    source: Mapped[AttendanceSource] = mapped_column(
        String(30), nullable=False, default=AttendanceSource.FACE_RECOGNITION, index=True
    )
    camera_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    camera_context: Mapped[str | None] = mapped_column(String(50), nullable=True)
    monitoring_event_id: Mapped[int | None] = mapped_column(
        ForeignKey("monitoring_events.id"), nullable=True, index=True
    )
    section_id: Mapped[int | None] = mapped_column(
        ForeignKey("sections.id"), nullable=True, index=True
    )
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id"), nullable=True, index=True
    )
    remarks: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    student: Mapped["Student"] = relationship()
    section: Mapped["Section | None"] = relationship()
    department: Mapped["Department | None"] = relationship()
    monitoring_event: Mapped["MonitoringEvent | None"] = relationship()
