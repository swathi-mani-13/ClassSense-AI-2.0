"""Subject master-data endpoints.

Authorization:
  - ADMIN: full management of subjects.
  - HOD: subjects in their own department.
  - CLASS_ADVISOR: read-only access to subjects in their department.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.auth import (
    assert_department_access,
    require_active_user,
    require_roles,
)
from app.database import get_db
from app.models.subject import Subject
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.subject import SubjectCreate, SubjectRead, SubjectUpdate
from app.services.crud_service import (
    get_department_or_404,
    paginate,
    pagination_params,
)
from app.services.master_data_service import scope_department_statement

router = APIRouter(prefix="/api/v1/subjects", tags=["subjects"])


@router.post(
    "",
    response_model=SubjectRead,
    status_code=status.HTTP_201_CREATED,
)
def create_subject(
    payload: SubjectCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Subject:
    """Create a subject (ADMIN only). Subject code must be unique."""
    if db.scalar(select(Subject).where(Subject.code == payload.code)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A subject with this code already exists",
        )
    department = get_department_or_404(db, payload.department_id)
    if not department.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department is not active",
        )
    subject = Subject(**payload.model_dump())
    db.add(subject)
    db.commit()
    db.refresh(subject)
    return subject
@router.get("", response_model=PaginatedResponse[SubjectRead])
def list_subjects(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
    page: int = 1,
    page_size: int = 20,
    department_id: int | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> dict:
    """List subjects, scoped to the caller's department access."""
    page, page_size = pagination_params(page=page, page_size=page_size)
    statement = select(Subject).order_by(Subject.id)
    statement = scope_department_statement(statement, current_user, Subject.department_id)
    if department_id is not None:
        if (
            current_user.role is UserRole.ADMIN
            or department_id == current_user.department_id
        ):
            statement = statement.where(Subject.department_id == department_id)
        else:
            statement = statement.where(Subject.id == -1)
    if is_active is not None:
        statement = statement.where(Subject.is_active.is_(is_active))
    if search:
        like = f"%{search}%"
        statement = statement.where(
            or_(Subject.code.ilike(like), Subject.name.ilike(like))
        )
    rows, total, current_page, total_pages = paginate(db, statement, page, page_size)
    return {
        "items": rows,
        "total": total,
        "page": current_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.get("/{subject_id}", response_model=SubjectRead)
def get_subject(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> Subject:
    """Get one subject with department access enforced."""
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subject not found",
        )
    assert_department_access(current_user, subject.department_id)
    return subject
@router.patch("/{subject_id}", response_model=SubjectRead)
def update_subject(
    subject_id: int,
    payload: SubjectUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Subject:
    """Update a subject (ADMIN only). Code uniqueness is enforced."""
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subject not found",
        )
    if payload.code is not None and payload.code != subject.code:
        if db.scalar(select(Subject).where(Subject.code == payload.code)):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A subject with this code already exists",
            )
        subject.code = payload.code
    if payload.department_id is not None:
        get_department_or_404(db, payload.department_id)
        subject.department_id = payload.department_id
    for field in ("name", "credits", "is_active"):
        if getattr(payload, field, None) is not None:
            setattr(subject, field, getattr(payload, field))
    db.commit()
    db.refresh(subject)
    return subject