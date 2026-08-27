"""Monitoring event model (Stage 9 backend live monitoring layer).

Stores camera-driven and student activity events (recognitions, presence, entry,
absence, camera status changes, anomalies, duplicate detection).
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class MonitoringEventType(str, enum.Enum):
    """Types of camera/student monitoring events."""

    STUDENT_RECOGNIZED = "STUDENT_RECOGNIZED"
    UNKNOWN_FACE_DETECTED = "UNKNOWN_FACE_DETECTED"
    ENTRY_DETECTED = "ENTRY_DETECTED"
    CLASSROOM_PRESENCE_DETECTED = "CLASSROOM_PRESENCE_DETECTED"
    STUDENT_ABSENCE_DETECTED = "STUDENT_ABSENCE_DETECTED"
    CAMERA_OFFLINE = "CAMERA_OFFLINE"
    CAMERA_RECOVERED = "CAMERA_RECOVERED"
    CAMERA_DEGRADED = "CAMERA_DEGRADED"
    ATTENDANCE_ANOMALY = "ATTENDANCE_ANOMALY"
    DUPLICATE_DETECTION = "DUPLICATE_DETECTION"
    LOW_ATTENDANCE_WARNING = "LOW_ATTENDANCE_WARNING"
    SUSPICIOUS_ATTENDANCE_PATTERN = "SUSPICIOUS_ATTENDANCE_PATTERN"


class MonitoringEventStatus(str, enum.Enum):
    """Classification/severity status of a monitoring event."""

    NORMAL = "NORMAL"
    WARNING = "WARNING"
    ALERT = "ALERT"
    FLAGGED = "FLAGGED"


class MonitoringEvent(Base):
    """A persisted monitoring event capturing camera or student activity."""

    __tablename__ = "monitoring_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    # External camera identifier string (e.g. "CAM_ROOM_101")
    camera_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    # Optional integer foreign key to registered camera
    camera_fk: Mapped[int | None] = mapped_column(
        ForeignKey("cameras.id"), nullable=True, index=True
    )
    # Foreign key to student
    student_id: Mapped[int | None] = mapped_column(
        ForeignKey("students.id"), nullable=True, index=True
    )
    # Official college student_id string snapshot (e.g. "STU001")
    student_code: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    section_id: Mapped[int | None] = mapped_column(
        ForeignKey("sections.id"), nullable=True, index=True
    )
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id"), nullable=True, index=True
    )
    event_type: Mapped[MonitoringEventType] = mapped_column(
        String(50), nullable=False, index=True
    )
    event_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[MonitoringEventStatus] = mapped_column(
        String(20), nullable=False, default=MonitoringEventStatus.NORMAL
    )
    details: Mapped[str | None] = mapped_column(String(500), nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    camera: Mapped["Camera | None"] = relationship()
    student: Mapped["Student | None"] = relationship()
    section: Mapped["Section | None"] = relationship()
    department: Mapped["Department | None"] = relationship()
