"""Camera model (Stage 7 backend integration layer).

A camera is a managed physical/virtual endpoint that reports to the other
team's face-recognition / AI pipeline. This model lets the backend identify
and authorize a camera (and the section it observes); it does NOT store
video frames, raw streams, or face-processing logic — those remain the AI
team's ownership. ``camera_identifier`` is the official external reference
(usually supplied by the camera/AI service); the integer ``id`` is the
internal primary key.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CameraStatus(str, enum.Enum):
    """Operational status of a registered camera (managed, not faked)."""

    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    ERROR = "ERROR"
    INACTIVE = "INACTIVE"
    DEGRADED = "DEGRADED"
    UNKNOWN = "UNKNOWN"


class CameraContext(str, enum.Enum):
    """Operational context of a camera (ENTRANCE vs CLASSROOM)."""

    ENTRANCE = "ENTRANCE"
    CLASSROOM = "CLASSROOM"


class Camera(Base):
    """A registered camera endpoint used by the recognition pipeline.

    ``camera_identifier`` is the official external reference string reported
    by the camera/AI service and accepted by Stage 6 recognition events as
    ``camera_id``. It is unique across the college so the backend can route
    and authorize recognition events by a real, scoped camera.
    """

    __tablename__ = "cameras"
    __table_args__ = (
        UniqueConstraint("camera_identifier", name="uq_cameras_identifier"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Official external reference (never used as a filesystem path). Unique.
    camera_identifier: Mapped[str] = mapped_column(
        String(100), nullable=False, unique=True, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Optional class context the camera observes. NULL => college-wide camera.
    section_id: Mapped[int | None] = mapped_column(
        ForeignKey("sections.id"), nullable=True, index=True
    )
    # Department the camera belongs to (or NULL for college-wide cameras).
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id"), nullable=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[CameraStatus] = mapped_column(
        String(20), nullable=False, default=CameraStatus.ONLINE
    )
    # Camera source concept: LAPTOP_WEBCAM, IP_CAMERA, USB_CAMERA, etc.
    camera_source: Mapped[str | None] = mapped_column(
        String(50), nullable=True, default="LAPTOP_WEBCAM"
    )
    # Camera context concept: ENTRANCE, CLASSROOM
    camera_context: Mapped[CameraContext] = mapped_column(
        String(50), nullable=False, default=CameraContext.ENTRANCE
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )