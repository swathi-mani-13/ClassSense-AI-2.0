"""Class Advisor assignment endpoints.

Authorization:
  - ADMIN: create and delete assignments.
  - HOD: view assignments within their department.
  - CLASS_ADVISOR: view their own assignments only.

Validation (backend-enforced):
  - The advisor user must exist and have the CLASS_ADVISOR role.
  - The section must exist.
  - The section must belong to the advisor's department.
  - Duplicate user+section assignment is rejected.
  - Class Advisors can never assign themselves (only ADMIN can create).
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import require_active_user, require_roles
from app.database import get_db
from app.models.academic import Section
from app.models.advisor import SectionAdvisorAssignment
from app.models.user import User, UserRole
from app.schemas.advisor import AdvisorAssignmentCreate, AdvisorAssignmentRead
from app.schemas.common import PaginatedResponse
from app.services.crud_service import paginate, pagination_params

router = APIRouter(prefix="/api/v1/advisor-assignments", tags=["advisor-assignments"])


@router.post(
    "",
    response_model=AdvisorAssignmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_advisor_assignment(
    payload: AdvisorAssignmentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> SectionAdvisorAssignment:
    """Assign a Class Advisor to a section (ADMIN only)."""
    advisor = db.get(User, payload.user_id)
    if advisor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Advisor user not found",
        )
    if advisor.role is not UserRole.CLASS_ADVISOR:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Advisor user does not have the CLASS_ADVISOR role",
        )
    section = db.get(Section, payload.section_id)
    if section is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Section not found",
        )
    if advisor.department_id is not None and section.department_id != advisor.department_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Section does not belong to the advisor's department",
        )
    if db.scalar(
        select(SectionAdvisorAssignment.id).where(
            SectionAdvisorAssignment.user_id == payload.user_id,
            SectionAdvisorAssignment.section_id == payload.section_id,
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This advisor is already assigned to that section",
        )
    assignment = SectionAdvisorAssignment(
        user_id=advisor.id,
        section_id=section.id,
        department_id=section.department_id,
        assignment_label=payload.assignment_label,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


@router.get("", response_model=PaginatedResponse[AdvisorAssignmentRead])
def list_advisor_assignments(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
    page: int = 1,
    page_size: int = 20,
    department_id: int | None = None,
) -> dict:
    """List advisor assignments scoped to the caller's role."""
    page, page_size = pagination_params(page=page, page_size=page_size)
    statement = select(SectionAdvisorAssignment).order_by(SectionAdvisorAssignment.id)

    if current_user.role is UserRole.ADMIN:
        if department_id is not None:
            statement = statement.where(
                SectionAdvisorAssignment.department_id == department_id
            )
    elif current_user.role is UserRole.HOD:
        statement = statement.where(
            SectionAdvisorAssignment.department_id == current_user.department_id
        )
    else:  # CLASS_ADVISOR -> own assignments only
        statement = statement.where(SectionAdvisorAssignment.user_id == current_user.id)

    rows, total, current_page, total_pages = paginate(db, statement, page, page_size)
    return {
        "items": rows,
        "total": total,
        "page": current_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.delete("/{assignment_id}", status_code=status.HTTP_200_OK)
def delete_advisor_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    """Remove (deactivate) an advisor assignment (ADMIN only)."""
    assignment = db.get(SectionAdvisorAssignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Advisor assignment not found",
        )
    assignment.is_active = False
    db.commit()
    return {"message": "Advisor assignment deactivated", "id": assignment.id}