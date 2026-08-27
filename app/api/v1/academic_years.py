"""Academic year master-data endpoints.

Authorization:
  - ADMIN: create/update/deactivate academic years.
  - HOD / CLASS_ADVISOR: read-only (academic years are college-wide metadata).

Business rules:
  - Exactly one academic year may be ``is_current`` (enforced here).
  - Years are soft-deactivated (``is_active=False``); never destroyed.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import require_active_user, require_roles
from app.database import get_db
from app.models.academic import AcademicYear
from app.models.user import User, UserRole
from app.schemas.academic import (
    AcademicYearCreate,
    AcademicYearRead,
    AcademicYearUpdate,
)
from app.schemas.common import PaginatedResponse
from app.services.crud_service import (
    paginate,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/academic-years", tags=["academic-years"])


def _clear_current_year(db: Session, except_id: int | None = None) -> None:
    """Unset ``is_current`` on all years (optionally excluding one)."""
    statement = select(AcademicYear).where(AcademicYear.is_current.is_(True))
    if except_id is not None:
        statement = statement.where(AcademicYear.id != except_id)
    for year in db.scalars(statement):
        year.is_current = False


@router.post(
    "",
    response_model=AcademicYearRead,
    status_code=status.HTTP_201_CREATED,
)
def create_academic_year(
    payload: AcademicYearCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> AcademicYear:
    """Create an academic year. Only one may be the current year."""
    if db.scalar(select(AcademicYear).where(AcademicYear.name == payload.name)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An academic year with this name already exists",
        )
    if payload.end_date <= payload.start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_date must be after start_date",
        )
    if payload.is_current:
        _clear_current_year(db)
    year = AcademicYear(
        name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_current=payload.is_current,
    )
    db.add(year)
    db.commit()
    db.refresh(year)
    return year


@router.get("", response_model=PaginatedResponse[AcademicYearRead])
def list_academic_years(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_active_user),
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
) -> dict:
    """List academic years (paginated)."""
    page, page_size = pagination_params(page=page, page_size=page_size)
    statement = select(AcademicYear).order_by(AcademicYear.id)
    if search:
        statement = statement.where(AcademicYear.name.ilike(f"%{search}%"))
    rows, total, current_page, total_pages = paginate(db, statement, page, page_size)
    return {
        "items": rows,
        "total": total,
        "page": current_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.get("/{year_id}", response_model=AcademicYearRead)
def get_academic_year(
    year_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_active_user),
) -> AcademicYear:
    """Get one academic year."""
    year = db.get(AcademicYear, year_id)
    if year is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found",
        )
    return year


@router.patch("/{year_id}", response_model=AcademicYearRead)
def update_academic_year(
    year_id: int,
    payload: AcademicYearUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> AcademicYear:
    """Update an academic year (ADMIN only). Preserves history via deactivation."""
    year = db.get(AcademicYear, year_id)
    if year is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic year not found",
        )
    if payload.name is not None and payload.name != year.name:
        if db.scalar(select(AcademicYear).where(AcademicYear.name == payload.name)):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An academic year with this name already exists",
            )
        year.name = payload.name
    if payload.start_date is not None:
        year.start_date = payload.start_date
    if payload.end_date is not None:
        year.end_date = payload.end_date
    if year.end_date <= year.start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_date must be after start_date",
        )
    if payload.is_current is True:
        _clear_current_year(db, except_id=year.id)
        year.is_current = True
    if payload.is_current is False:
        year.is_current = False
    if payload.is_active is not None:
        year.is_active = payload.is_active
    db.commit()
    db.refresh(year)
    return year