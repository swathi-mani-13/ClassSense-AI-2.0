"""Student face-enrollment profile foundation (Stage 5).

NO face recognition is implemented here. This only stores enrollment
metadata (reference photo location + status) so future AI stages can attach
processing results. Raw face embeddings are deliberately NOT stored yet.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class FaceEnrollmentStatus(str, enum.Enum):
    """Face-enrollment lifecycle for a student."""

    NOT_ENROLLED = "NOT_ENROLLED"
    PENDING = "PENDING"
    ENROLLED = "ENROLLED"


class StudentFaceProfile(Base):
    """Reference-photo / face-enrollment metadata for one student.

    ``image_path`` stores ONLY a safe, server-generated RELATIVE path inside
    the media directory - never an absolute filesystem path and never a
    client-supplied file name. One profile per student; a new upload replaces
    the previous reference image.
    """

    __tablename__ = "student_face_profiles"
    __table_args__ = (
        UniqueConstraint("student_id", name="uq_student_face_profiles_student"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"), nullable=False, index=True
    )
    # Relative path under MEDIA_DIR, e.g. "faces/student_42_<uuid>.jpg".
    image_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[FaceEnrollmentStatus] = mapped_column(
        nullable=False, default=FaceEnrollmentStatus.PENDING
    )
    original_file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    student = relationship("Student")