"""Class Advisor section/class assignments.

Class Advisors may be assigned one or more sections (classes). Access to a
section's data is granted only when an active assignment exists for the
logged-in user.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class SectionAdvisorAssignment(Base):
    """Links a Class Advisor user account to a section they advise."""

    __tablename__ = "section_advisor_assignments"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "section_id",
            name="uq_section_advisor_user_section",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )
    section_id: Mapped[int] = mapped_column(
        ForeignKey("sections.id"), nullable=False, index=True
    )
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id"), nullable=False, index=True
    )
    assignment_label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="advisor_assignments")
    section: Mapped["Section"] = relationship(back_populates="advisor_assignments")
    department: Mapped["Department"] = relationship()