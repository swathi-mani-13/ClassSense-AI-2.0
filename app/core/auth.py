"""Reusable authentication and authorization dependencies.

These dependencies are shared by all protected API routers so that
authentication / authorization is not re-implemented inside each route.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.database import get_db
from app.models.academic import Section
from app.models.advisor import SectionAdvisorAssignment
from app.models.user import User, UserRole

_bearer = HTTPBearer(auto_error=False)


def _unauthenticated() -> HTTPException:
    """Return a generic 401 response without revealing account existence."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the authenticated user from the Bearer token.

    The authoritative role/department always comes from this database row,
    never from the client, the token claims, or the request body.
    """
    if credentials is None:
        raise _unauthenticated()

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload.get("sub", ""))
    except (JWTError, TypeError, ValueError):
        raise _unauthenticated()

    user = db.get(User, user_id)
    if user is None:
        raise _unauthenticated()
    return user


def require_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated account is still active (403 otherwise)."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )
    return current_user


def require_roles(*roles: UserRole):
    """Dependency factory: allow only the given roles, else 403.

    Usage::

        Depends(require_roles(UserRole.ADMIN))
        Depends(require_roles(UserRole.ADMIN, UserRole.HOD))
    """

    def _dependency(current_user: User = Depends(require_active_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return _dependency


def department_scope(user: User) -> int | None:
    """Return the ID of the single department a user may access.

    ``ADMIN`` returns ``None`` (college-wide). HOD and CLASS_ADVISOR return
    their own department, derived from the authenticated user — never from the
    frontend.
    """
    if user.role is UserRole.ADMIN:
        return None
    return user.department_id


def has_department_access(user: User, department_id: int) -> bool:
    """Backend-enforced department access rule."""
    scope = department_scope(user)
    return scope is None or scope == department_id


def assert_department_access(user: User, department_id: int) -> None:
    """Raise 403 Forbidden when the user may not access the department."""
    if not has_department_access(user, department_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this department is forbidden",
        )


def assert_class_access(
    current_user: User,
    section: Section,
    db: Session,
) -> None:
    """Authorize access to a single section/class.

    - ADMIN: any class.
    - HOD: any class in their own department.
    - CLASS_ADVISOR: only classes they are explicitly assigned to.
    """
    if current_user.role is UserRole.ADMIN:
        return

    if section.department_id != current_user.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this class is forbidden",
        )

    if current_user.role is UserRole.HOD:
        return

    if current_user.role is UserRole.CLASS_ADVISOR:
        assignment = db.scalar(
            select(SectionAdvisorAssignment).where(
                SectionAdvisorAssignment.user_id == current_user.id,
                SectionAdvisorAssignment.section_id == section.id,
                SectionAdvisorAssignment.is_active.is_(True),
            )
        )
        if assignment is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this class is forbidden",
            )
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access to this class is forbidden",
    )