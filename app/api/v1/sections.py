"""Section master-data endpoints.

Authorization:
  - ADMIN: create/read/update/deactivate any section.
  - HOD: view sections in their own department.
  - CLASS_ADVISOR: view only their assigned sections.

Sections are scoped to (department, academic year, year level, name).
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import assert_class_access, require_active_user, require_roles
from app.database import get_db
from app.models.academic import Section
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.section import SectionCreate, SectionRead, SectionUpdate
from app.services.crud_service import (
    get_academic_year_or_404,
    get_department_or_404,
    paginate,
    pagination_params,
)
from app.services.master_data_service import scope_section_statement

router = APIRouter(prefix="/api/v1/sections", tags=["sections"])


def _section_exists(db: Session, department_id: int, year_id: int, year_level: int, name: str) -> bool:
    return (
        db.scalar(
            select(Section.id).where(
                Section.department_id == department_id,
                Section.academic_year_id == year_id,
                Section.year_level == year_level,
                Section.name == name,
            )
        )
        is not None
    )


@router.post(
    "",
    response_model=SectionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_section(
    payload: SectionCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Section:
    """Create a section (ADMIN only). Duplicate combinations are rejected."""
    department = get_department_or_404(db, payload.department_id)
    year = get_academic_year_or_404(db, payload.academic_year_id)
    if _section_exists(db, department.id, year.id, payload.year_level, payload.name):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A section with this department/year/level/name already exists",
        )
    section = Section(
        name=payload.name,
        year_level=payload.year_level,
        department_id=department.id,
        academic_year_id=year.id,
    )
    db.add(section)
    db.commit()
    db.refresh(section)
    return section
@router.get("", response_model=PaginatedResponse[SectionRead])
def list_sections(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
    page: int = 1,
    page_size: int = 20,
    department_id: int | None = None,
    academic_year_id: int | None = None,
    search: str | None = None,
) -> dict:
    """List sections, scoped to the caller's class/department access."""
    page, page_size = pagination_params(page=page, page_size=page_size)
    statement = select(Section).order_by(Section.id)

    if current_user.role is UserRole.ADMIN:
        if department_id is not None:
            statement = statement.where(Section.department_id == department_id)
    else:
        statement = scope_section_statement(statement, current_user, db, Section.id)

    if academic_year_id is not None:
        statement = statement.where(Section.academic_year_id == academic_year_id)
    if search:
        like = f"%{search}%"
        statement = statement.where(Section.name.ilike(like))

    rows, total, current_page, total_pages = paginate(db, statement, page, page_size)
    return {
        "items": rows,
        "total": total,
        "page": current_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.get("/{section_id}", response_model=SectionRead)
def get_section(
    section_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> Section:
    """Get one section with backend class-access enforcement."""
    section = db.get(Section, section_id)
    if section is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Section not found",
        )
    assert_class_access(current_user, section, db)
    return section
@router.patch("/{section_id}", response_model=SectionRead)
def update_section(
    section_id: int,
    payload: SectionUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Section:
    """Update a section (ADMIN only)."""
    section = db.get(Section, section_id)
    if section is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Section not found",
        )
    new_department_id = payload.department_id if payload.department_id is not None else section.department_id
    new_year_id = payload.academic_year_id if payload.academic_year_id is not None else section.academic_year_id
    new_level = payload.year_level if payload.year_level is not None else section.year_level
    new_name = payload.name if payload.name is not None else section.name
    get_department_or_404(db, new_department_id)
    get_academic_year_or_404(db, new_year_id)
    if _section_exists(db, new_department_id, new_year_id, new_level, new_name):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A section with this department/year/level/name already exists",
        )
    section.department_id = new_department_id
    section.academic_year_id = new_year_id
    section.year_level = new_level
    section.name = new_name
    if payload.is_active is not None:
        section.is_active = payload.is_active
    db.commit()
    db.refresh(section)
    return section