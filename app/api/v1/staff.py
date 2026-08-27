"""Staff master-data endpoints.

Authorization:
  - ADMIN: full management of any staff profile.
  - HOD: staff in their own department.
  - CLASS_ADVISOR: read-only staff in their department.

``staff_id`` is the REAL college-issued faculty ID (unique). Staff records do
not create login accounts; only ADMIN/HOD/CLASS_ADVISOR users authenticate.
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
from app.models.staff import Staff
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.staff import StaffCreate, StaffRead, StaffUpdate
from app.services.crud_service import (
    get_department_or_404,
    paginate,
    pagination_params,
)
from app.services.master_data_service import scope_department_statement

router = APIRouter(prefix="/api/v1/staff", tags=["staff"])


def _validate_staff_links(db: Session, payload) -> None:
    """Validate department and user references for a staff profile."""
    if payload.department_id is not None:
        department = get_department_or_404(db, payload.department_id)
        if not department.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Department is not active",
            )
    if payload.user_id is not None:
        user = db.get(User, payload.user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User account not found",
            )
        if (
            payload.department_id is not None
            and user.department_id is not None
            and user.department_id != payload.department_id
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User account belongs to a different department",
            )


@router.post(
    "",
    response_model=StaffRead,
    status_code=status.HTTP_201_CREATED,
)
def create_staff(
    payload: StaffCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Staff:
    """Create a staff profile (ADMIN only). staff_id must be unique."""
    if db.scalar(select(Staff).where(Staff.staff_id == payload.staff_id)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A staff member with this ID already exists",
        )
    if payload.user_id is not None and db.scalar(
        select(Staff).where(Staff.user_id == payload.user_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A staff profile already exists for this user",
        )
    _validate_staff_links(db, payload)
    staff = Staff(**payload.model_dump())
    db.add(staff)
    db.commit()
    db.refresh(staff)
    return staff


@router.get("", response_model=PaginatedResponse[StaffRead])
def list_staff(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
    page: int = 1,
    page_size: int = 20,
    department_id: int | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> dict:
    """List staff, scoped to the caller's department access."""
    page, page_size = pagination_params(page=page, page_size=page_size)
    statement = select(Staff).order_by(Staff.id)
    statement = scope_department_statement(statement, current_user, Staff.department_id)
    if department_id is not None:
        if (
            current_user.role is UserRole.ADMIN
            or department_id == current_user.department_id
        ):
            statement = statement.where(Staff.department_id == department_id)
        else:
            statement = statement.where(Staff.id == -1)
    if is_active is not None:
        statement = statement.where(Staff.is_active.is_(is_active))
    if search:
        like = f"%{search}%"
        statement = statement.where(
            or_(Staff.staff_id.ilike(like), Staff.name.ilike(like))
        )
    rows, total, current_page, total_pages = paginate(db, statement, page, page_size)
    return {
        "items": rows,
        "total": total,
        "page": current_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.get("/{staff_id}", response_model=StaffRead)
def get_staff(
    staff_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> Staff:
    """Get one staff profile by numeric ID with department access enforced."""
    staff = db.get(Staff, staff_id)
    if staff is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff member not found",
        )
    if staff.department_id is not None:
        assert_department_access(current_user, staff.department_id)
    elif current_user.role is not UserRole.ADMIN:
        # Unassigned staff are only visible to ADMIN.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this staff member is forbidden",
        )
    return staff


@router.patch("/{staff_id}", response_model=StaffRead)
def update_staff(
    staff_id: int,
    payload: StaffUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Staff:
    """Update a staff profile (ADMIN only)."""
    staff = db.get(Staff, staff_id)
    if staff is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff member not found",
        )
    for field in ("name", "email", "designation", "phone", "is_active"):
        if getattr(payload, field, None) is not None:
            setattr(staff, field, getattr(payload, field))
    if payload.department_id is not None:
        get_department_or_404(db, payload.department_id)
        staff.department_id = payload.department_id
    if payload.user_id is not None:
        if db.scalar(
            select(Staff).where(
                Staff.user_id == payload.user_id, Staff.id != staff.id
            )
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A staff profile already exists for this user",
            )
        staff.user_id = payload.user_id
    db.commit()
    db.refresh(staff)
    return staff