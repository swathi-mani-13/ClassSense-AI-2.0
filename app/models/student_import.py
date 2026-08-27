"""Student bulk-import history model (Stage 5).

One row per import attempt: created at PREVIEW time, updated at CONFIRM
time. This is intentionally focused on student imports only - it is not a
generic document-management system. Uploaded file CONTENTS are never stored;
only safe metadata (original file name, type, row counters).
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class StudentImportStatus(str, enum.Enum):
    """Lifecycle of a student bulk-import operation."""

    PREVIEWED = "PREVIEWED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class StudentImport(Base):
    """History record for one student bulk-import operation."""

    __tablename__ = "student_imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    uploaded_by: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )
    # Department snapshot of the uploader (or targeted dept) at import time.
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id"), nullable=True, index=True
    )
    # Original file name is metadata only; never used as a filesystem path.
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_type: Mapped[str | None] = mapped_column(String(10), nullable=True)

    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    imported_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    status: Mapped[StudentImportStatus] = mapped_column(
        nullable=False, default=StudentImportStatus.PREVIEWED
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )