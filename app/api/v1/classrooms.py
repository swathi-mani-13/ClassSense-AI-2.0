"""Classroom master-data endpoints.

Authorization:
  - ADMIN: full management of classrooms.
  - HOD: classrooms in their own department.
  - CLASS_ADVISOR: read-only access to classrooms in their department.

``room_number`` is unique across the college. Camera fields are intentionally
NOT implemented (camera integration belongs to a later stage).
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
from app.models.classroom import Classroom
from app.models.user import User, UserRole
from app.schemas.classroom import ClassroomCreate, ClassroomRead, ClassroomUpdate
from app.schemas.common import PaginatedResponse
from app.services.crud_service import (
    get_department_or_404,
    paginate,
    pagination_params,
)
from app.services.master_data_service import scope_department_statement

router = APIRouter(prefix="/api/v1/classrooms", tags=["classrooms"])


@router.post(
    "",
    response_model=ClassroomRead,
    status_code=status.HTTP_201_CREATED,
)
def create_classroom(
    payload: ClassroomCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Classroom:
    """Create a classroom (ADMIN only). room_number must be unique."""
    if db.scalar(select(Classroom).where(Classroom.room_number == payload.room_number)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A classroom with this room number already exists",
        )
    if payload.department_id is not None:
        get_department_or_404(db, payload.department_id)
    classroom = Classroom(**payload.model_dump())
    db.add(classroom)
    db.commit()
    db.refresh(classroom)
    return classroom


@router.get("", response_model=PaginatedResponse[ClassroomRead])
def list_classrooms(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
    page: int = 1,
    page_size: int = 20,
    department_id: int | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> dict:
    """List classrooms, scoped to the caller's department access."""
    page, page_size = pagination_params(page=page, page_size=page_size)
    statement = select(Classroom).order_by(Classroom.id)
    statement = scope_department_statement(statement, current_user, Classroom.department_id)
    if department_id is not None:
        if (
            current_user.role is UserRole.ADMIN
            or department_id == current_user.department_id
        ):
            statement = statement.where(Classroom.department_id == department_id)
        else:
            statement = statement.where(Classroom.id == -1)
    if is_active is not None:
        statement = statement.where(Classroom.is_active.is_(is_active))
    if search:
        like = f"%{search}%"
        statement = statement.where(
            or_(Classroom.room_number.ilike(like), Classroom.name.ilike(like))
        )
    rows, total, current_page, total_pages = paginate(db, statement, page, page_size)
    return {
        "items": rows,
        "total": total,
        "page": current_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.patch("/{classroom_id}", response_model=ClassroomRead)
def update_classroom(
    classroom_id: int,
    payload: ClassroomUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Classroom:
    """Update a classroom (ADMIN only). room_number uniqueness is enforced."""
    classroom = db.get(Classroom, classroom_id)
    if classroom is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Classroom not found",
        )
    if payload.room_number is not None and payload.room_number != classroom.room_number:
        if db.scalar(select(Classroom).where(Classroom.room_number == payload.room_number)):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A classroom with this room number already exists",
            )
        classroom.room_number = payload.room_number
    if payload.department_id is not None:
        get_department_or_404(db, payload.department_id)
        classroom.department_id = payload.department_id
    for field in ("name", "building", "floor", "capacity", "is_active"):
        if getattr(payload, field, None) is not None:
            setattr(classroom, field, getattr(payload, field))
    db.commit()
    db.refresh(classroom)
    return classroom
@router.get("/{classroom_id}", response_model=ClassroomRead)
def get_classroom(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> Classroom:
    """Get one classroom with department access enforced."""
    classroom = db.get(Classroom, classroom_id)
    if classroom is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Classroom not found",
        )
    if classroom.department_id is not None:
        assert_department_access(current_user, classroom.department_id)
    elif current_user.role is not UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this classroom is forbidden",
        )
    return classroom