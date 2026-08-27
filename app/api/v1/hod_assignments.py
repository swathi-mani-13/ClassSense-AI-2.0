"""HOD assignment endpoints.

Authorization:
  - ADMIN: create/change/remove HOD assignments.
  - HOD / CLASS_ADVISOR: read-only view (own scope only).

Business rules:
  - The assigned user must have the HOD role.
  - Only one ACTIVE HOD assignment per department at a time.
  - An HOD has exactly one department; previous active assignments for the
    same user are deactivated when a new one is created.
  - Assigning also syncs ``user.department_id`` so HOD access derives from the
    authoritative department.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import require_active_user, require_roles
from app.database import get_db
from app.models.department import Department
from app.models.hod_assignment import HodAssignment
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.hod_assignment import (
    HodAssignmentCreate,
    HodAssignmentRead,
)
from app.services.crud_service import paginate, pagination_params

router = APIRouter(prefix="/api/v1/hod-assignments", tags=["hod-assignments"])


@router.post(
    "",
    response_model=HodAssignmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_hod_assignment(
    payload: HodAssignmentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> HodAssignment:
    """Assign an HOD to a department (ADMIN only)."""
    user = db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    if user.role is not UserRole.HOD:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned user does not have the HOD role",
        )
    department = db.get(Department, payload.department_id)
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found",
        )
    if not department.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department is not active",
        )
    existing_active = db.scalar(
        select(HodAssignment).where(
            HodAssignment.department_id == department.id,
            HodAssignment.is_active.is_(True),
        )
    )
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This department already has an active HOD assignment",
        )
    # Deactivate any other active assignments for this HOD (one dept each).
    for old in db.scalars(
        select(HodAssignment).where(
            HodAssignment.user_id == user.id, HodAssignment.is_active.is_(True)
        )
    ):
        old.is_active = False
    assignment = HodAssignment(user_id=user.id, department_id=department.id)
    db.add(assignment)
    # Keep the user's scope consistent with the assignment.
    user.department_id = department.id
    db.commit()
    db.refresh(assignment)
    return assignment


@router.get("", response_model=PaginatedResponse[HodAssignmentRead])
def list_hod_assignments(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
    page: int = 1,
    page_size: int = 20,
    department_id: int | None = None,
) -> dict:
    """List HOD assignments scoped to the caller's role."""
    page, page_size = pagination_params(page=page, page_size=page_size)
    statement = select(HodAssignment).order_by(HodAssignment.id)

    if current_user.role is UserRole.ADMIN:
        if department_id is not None:
            statement = statement.where(HodAssignment.department_id == department_id)
    elif current_user.role is UserRole.HOD:
        statement = statement.where(HodAssignment.user_id == current_user.id)
    else:  # CLASS_ADVISOR
        if current_user.department_id is not None:
            statement = statement.where(
                HodAssignment.department_id == current_user.department_id
            )
        else:
            statement = statement.where(HodAssignment.id == -1)

    rows, total, current_page, total_pages = paginate(db, statement, page, page_size)
    return {
        "items": rows,
        "total": total,
        "page": current_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.delete("/{assignment_id}", status_code=status.HTTP_200_OK)
def delete_hod_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    """Deactivate an HOD assignment (ADMIN only). History is preserved."""
    assignment = db.get(HodAssignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="HOD assignment not found",
        )
    assignment.is_active = False
    db.commit()
    return {"message": "HOD assignment deactivated", "id": assignment.id}