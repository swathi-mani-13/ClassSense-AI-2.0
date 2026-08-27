"""Alert model (Stage 9 backend live monitoring layer).

Represents actionable notifications/alerts for administration (HOD / Class Advisor).
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AlertSeverity(str, enum.Enum):
    """Alert priority level."""

    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class AlertStatus(str, enum.Enum):
    """Alert resolution lifecycle status."""

    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"


class AlertType(str, enum.Enum):
    """Categories of administrative alerts."""

    CAMERA_OFFLINE = "CAMERA_OFFLINE"
    UNKNOWN_FACE = "UNKNOWN_FACE"
    LOW_ATTENDANCE = "LOW_ATTENDANCE"
    ABSENCE_DETECTED = "ABSENCE_DETECTED"
    ATTENDANCE_ANOMALY = "ATTENDANCE_ANOMALY"
    DUPLICATE_DETECTION = "DUPLICATE_DETECTION"
    SYSTEM_ERROR = "SYSTEM_ERROR"


class Alert(Base):
    """A persisted administrative alert requiring monitoring or resolution."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    alert_type: Mapped[AlertType] = mapped_column(
        String(50), nullable=False, index=True
    )
    severity: Mapped[AlertSeverity] = mapped_column(
        String(20), nullable=False, default=AlertSeverity.WARNING, index=True
    )
    status: Mapped[AlertStatus] = mapped_column(
        String(20), nullable=False, default=AlertStatus.OPEN, index=True
    )
    camera_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    camera_fk: Mapped[int | None] = mapped_column(
        ForeignKey("cameras.id"), nullable=True, index=True
    )
    student_id: Mapped[int | None] = mapped_column(
        ForeignKey("students.id"), nullable=True, index=True
    )
    section_id: Mapped[int | None] = mapped_column(
        ForeignKey("sections.id"), nullable=True, index=True
    )
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id"), nullable=True, index=True
    )
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    acknowledged_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    resolved_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )

    camera: Mapped["Camera | None"] = relationship()
    student: Mapped["Student | None"] = relationship()
    section: Mapped["Section | None"] = relationship()
    department: Mapped["Department | None"] = relationship()
    acknowledged_by_user: Mapped["User | None"] = relationship(
        foreign_keys=[acknowledged_by]
    )
    resolved_by_user: Mapped["User | None"] = relationship(
        foreign_keys=[resolved_by]
    )
