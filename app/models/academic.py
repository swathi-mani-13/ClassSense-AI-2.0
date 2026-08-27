"""Academic year and section models."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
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


class AcademicYear(Base):
    """An academic year such as 2026-2027.

    Exactly one active academic year may be flagged as the current one at a
    time (enforced in the service/API layer, never solely by the client).
    """

    __tablename__ = "academic_years"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), default=func.now()
    )

    sections: Mapped[list["Section"]] = relationship(back_populates="academic_year")


class Section(Base):
    """A class section (e.g. 2nd Year AI & ML A) within a department and year."""

    __tablename__ = "sections"
    __table_args__ = (
        UniqueConstraint(
            "department_id",
            "academic_year_id",
            "year_level",
            "name",
            name="uq_section_department_year_level_name",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    year_level: Mapped[int] = mapped_column(Integer, nullable=False)
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id"), nullable=False, index=True
    )
    academic_year_id: Mapped[int] = mapped_column(
        ForeignKey("academic_years.id"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), default=func.now()
    )

    department: Mapped["Department"] = relationship(back_populates="sections")
    academic_year: Mapped["AcademicYear"] = relationship(back_populates="sections")
    students: Mapped[list["Student"]] = relationship(back_populates="section")
    advisor_assignments: Mapped[list["SectionAdvisorAssignment"]] = relationship(
        back_populates="section"
    )