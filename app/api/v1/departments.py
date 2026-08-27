"""Department master-data endpoints (create/read/update, soft-deactivate).

Authorization:
  - ADMIN: create/read/update/deactivate any department.
  - HOD / CLASS_ADVISOR: read-only, scoped to their own department.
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
from app.models.department import Department
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.department import (
    DepartmentCreate,
    DepartmentRead,
    DepartmentUpdate,
)
from app.services.crud_service import paginate, pagination_params
from app.services.master_data_service import scope_department_statement

router = APIRouter(prefix="/api/v1/departments", tags=["departments"])


@router.post(
    "",
    response_model=DepartmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Department:
    """Create a new department (ADMIN only). The code must be unique."""
    if db.scalar(select(Department).where(Department.code == payload.code)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this code already exists",
        )
    department = Department(
        name=payload.name,
        code=payload.code,
        description=payload.description,
    )
    db.add(department)
    db.commit()
    db.refresh(department)
    return department


@router.get("", response_model=PaginatedResponse[DepartmentRead])
def list_departments(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
) -> dict:
    """List departments, paginated and scoped to the caller's department access."""
    page, page_size = pagination_params(page=page, page_size=page_size)
    statement = select(Department).order_by(Department.id)
    statement = scope_department_statement(statement, current_user, Department.id)
    if search:
        like = f"%{search}%"
        statement = statement.where(
            or_(Department.name.ilike(like), Department.code.ilike(like))
        )
    rows, total, current_page, total_pages = paginate(db, statement, page, page_size)
    return {
        "items": rows,
        "total": total,
        "page": current_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.get("/{department_id}", response_model=DepartmentRead)
def get_department(
    department_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> Department:
    """Get one department by ID, enforcing backend department access."""
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found",
        )
    assert_department_access(current_user, department.id)
    return department


@router.patch("/{department_id}", response_model=DepartmentRead)
def update_department(
    department_id: int,
    payload: DepartmentUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Department:
    """Update a department (ADMIN only). Code uniqueness is enforced."""
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found",
        )
    if payload.code is not None and payload.code != department.code:
        if db.scalar(select(Department).where(Department.code == payload.code)):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A department with this code already exists",
            )
        department.code = payload.code
    for field in ("name", "description", "is_active"):
        value = getattr(payload, field, None)
        if value is not None:
            setattr(department, field, value)
    db.commit()
    db.refresh(department)
    return department