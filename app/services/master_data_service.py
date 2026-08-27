"""Master-data service: shared authorization scoping for list queries.

Keeps list/query authorization in one place: ADMIN sees everything, HOD sees
only own department, CLASS_ADVISOR sees only what they are assigned to. These
helpers are applied AFTER authentication (the current user is always from the
authoritative database row).
"""

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.auth import department_scope
from app.models.advisor import SectionAdvisorAssignment
from app.models.user import User, UserRole


def assigned_section_ids(db: Session, user: User) -> list[int]:
    """Return the IDs of sections this user actively advises (CA only).

    Returns an empty list for roles without advisor assignments.
    """
    if user.role is not UserRole.CLASS_ADVISOR:
        return []
    return list(
        db.scalars(
            select(SectionAdvisorAssignment.section_id).where(
                SectionAdvisorAssignment.user_id == user.id,
                SectionAdvisorAssignment.is_active.is_(True),
            )
        )
    )


def scope_department_statement(
    statement: Select,
    current_user: User,
    department_column,
) -> Select:
    """Restrict a query to the departments the user may access.

    ADMIN is unrestricted (returns the statement unchanged); HOD and
    CLASS_ADVISOR are scoped to ``current_user.department_id``. All the
    filtering happens inside this scope — it can never expand access.
    """
    scope = department_scope(current_user)
    if scope is not None:
        statement = statement.where(department_column == scope)
    return statement


def scope_section_statement(
    statement: Select,
    current_user: User,
    db: Session,
    section_id_column,
) -> Select:
    """Restrict a section-based query to the classes the user may access.

    - ADMIN: unrestricted.
    - HOD: sections in their own department.
    - CLASS_ADVISOR: only the sections they are actively assigned to.
    """
    if current_user.role is UserRole.ADMIN:
        return statement

    if current_user.role is UserRole.HOD:
        from app.models.academic import Section

        return statement.where(
            section_id_column.in_(
                select(Section.id).where(Section.department_id == current_user.department_id)
            )
        )

    # CLASS_ADVISOR
    assigned = assigned_section_ids(db, current_user)
    if not assigned:
        # Force an empty result set without leaking data.
        return statement.where(section_id_column.in_([-1]))
    return statement.where(section_id_column.in_(assigned))


def assert_student_access(current_user: User, student, db: Session) -> None:
    """Enforce backend access rules for a single student record.

    - ADMIN: any student.
    - HOD: students in their own department.
    - CLASS_ADVISOR: only students in a section they actively advise.
    """
    if current_user.role is UserRole.ADMIN:
        return
    if current_user.role is UserRole.HOD:
        from fastapi import HTTPException, status

        if student.department_id != current_user.department_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this student is forbidden",
            )
        return
    if current_user.role is UserRole.CLASS_ADVISOR:
        from fastapi import HTTPException, status

        if student.section_id not in assigned_section_ids(db, current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this student is forbidden",
            )
        return
    from fastapi import HTTPException, status

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access to this student is forbidden",
    )