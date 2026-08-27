"""Recognition-event model (Stage 6 integration layer).

This represents a single face-recognition RESULT reported by the other team's
recognition pipeline. It is evidence only - NOT attendance. Attendance/presence
decisions belong to the separate attendance engine (owned by another component)
and must never be invented here.

No camera / face-processing entities are modelled here; the camera is just an
opaque reference string. ``student_id`` is the OFFICIAL college-issued ID
(``students.student_id``), never a second identity system.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class RecognitionStatus(str, enum.Enum):
    """Classification of a recognition event (not an attendance decision)."""

    RECOGNIZED = "RECOGNIZED"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    UNKNOWN = "UNKNOWN"


class RecognitionEvent(Base):
    """A persisted face-recognition result ready for the attendance engine."""

    __tablename__ = "recognition_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Integer FK to students row; NULL only for genuine UNKNOWN-face events.
    student_fk: Mapped[int | None] = mapped_column(
        ForeignKey("students.id"), nullable=True, index=True
    )
    # Official college-issued student ID (from students.student_id); NULL for
    # UNKNOWN-face events. Resolved server-side - never trusted from input.
    student_id: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    # Name snapshot resolved from the database (never client-supplied).
    student_name: Mapped[str | None] = mapped_column(String(150), nullable=True)

    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    camera_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    section_id: Mapped[int | None] = mapped_column(
        ForeignKey("sections.id"), nullable=True, index=True
    )
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id"), nullable=True, index=True
    )
    status: Mapped[RecognitionStatus] = mapped_column(
        String(20), nullable=False, default=RecognitionStatus.UNKNOWN
    )
    # Lightweight deduplication indicator only (no attendance dedup here).
    duplicate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Who submitted the event (an authenticated staff login, or NULL for system).
    submitted_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    # Recorded at the recognition source when provided, else the ingest time.
    recognized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )