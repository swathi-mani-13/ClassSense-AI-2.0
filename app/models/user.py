"""User model - the common staff login identity.

No authentication logic lives here yet; this only persists accounts and
their role/department scoping for future authorization.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class UserRole(str, enum.Enum):
    """The only software login roles in the college system.

    Students and Subject Staff do NOT hold web-login roles. Students have no
    authentication at all; Subject Staff are staff/profile records only.
    """

    ADMIN = "ADMIN"
    HOD = "HOD"
    CLASS_ADVISOR = "CLASS_ADVISOR"


class User(Base):
    """A staff login identity used by all three roles (one common system).

    ``employee_id`` is the official college ID used as a login identifier.
    ``department_id`` is nullable because an ADMIN may be college-wide; HOD
    and CLASS_ADVISOR always belong to one department.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    role: Mapped[UserRole] = mapped_column(nullable=False)
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id"), nullable=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    department: Mapped["Department | None"] = relationship(back_populates="users")
    staff: Mapped["Staff | None"] = relationship(back_populates="user")
    advisor_assignments: Mapped[list["SectionAdvisorAssignment"]] = relationship(
        back_populates="user"
    )
    hod_assignments: Mapped[list["HodAssignment"]] = relationship(
        back_populates="user"
    )