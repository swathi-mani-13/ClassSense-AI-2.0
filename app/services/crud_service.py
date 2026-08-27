"""Reusable CRUD / pagination / validation helpers for master-data services."""

from math import ceil

from fastapi import HTTPException, Query, status
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models.academic import AcademicYear
from app.models.department import Department
from app.models.user import UserRole


def pagination_params(
    page: int = Query(1, ge=1, description="Page number, 1-based"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (1-100)"),
) -> tuple[int, int]:
    """Validate and normalise common pagination query parameters."""
    return page, page_size


def paginate(
    db: Session,
    statement: Select,
    page: int,
    page_size: int,
) -> tuple[list, int, int, int]:
    """Execute a count + page query and return (items, total, page, total_pages).

    ``page`` and ``page_size`` MUST already be within validated bounds.
    """
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = list(
        db.scalars(
            statement.offset((page - 1) * page_size).limit(page_size)
        )
    )
    total_pages = ceil(total / page_size) if total else 0
    return rows, total, page, total_pages


# --- Model lookup helpers with clear 404 semantics ---


def get_department_or_404(db: Session, department_id: int) -> Department:
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found",
        )
    return department


def get_academic_year_or_404(db: Session, year_id: int) -> AcademicYear:
    year = db.get(AcademicYear, year_id)
    if year is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found",
        )
    return year


def ensure_department_active(department: Department) -> None:
    """Reject creating dependent records under a deactivated department."""
    if not department.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department is not active",
        )


def ensure_academic_year_active(year: AcademicYear) -> None:
    if not year.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Academic year is not active",
        )


def role_is_admin(role: UserRole) -> bool:
    return role is UserRole.ADMIN