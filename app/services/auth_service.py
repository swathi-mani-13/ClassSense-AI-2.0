"""Authentication service: user lookup, login, logout and audit helpers."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, verify_password
from app.models.audit import AuditLog
from app.models.staff import Staff
from app.models.user import User

# Audit actions / statuses for authentication events.
LOGIN_SUCCESS = "LOGIN_SUCCESS"
LOGIN_FAILURE = "LOGIN_FAILURE"
LOGOUT = "LOGOUT"


def record_audit(
    db: Session,
    *,
    action: str,
    status_value: str,
    user: User | None = None,
    department_id: int | None = None,
    ip_address: str | None = None,
    detail: str | None = None,
) -> None:
    """Append an audit entry. Caller is responsible for committing."""
    db.add(
        AuditLog(
            user_id=user.id if user else None,
            role=user.role.value if user else None,
            department_id=(
                department_id
                if department_id is not None
                else (user.department_id if user else None)
            ),
            action=action,
            status=status_value,
            detail=detail,
            ip_address=ip_address,
        )
    )


def find_user_by_identifier(db: Session, identifier: str) -> User | None:
    """Locate a user by official email or official college/staff ID.

    Acceptable identifiers:
      * user.email (official email)
      * user.employee_id (official staff ID carried on the account)
      * staff.staff_id (official faculty ID on the linked staff record)
    """
    identifier = (identifier or "").strip()
    if not identifier:
        return None

    if "@" in identifier:
        return db.scalar(select(User).where(User.email == identifier))

    user = db.scalar(select(User).where(User.employee_id == identifier))
    if user is not None:
        return user

    return db.scalar(
        select(User).join(Staff, Staff.user_id == User.id).where(Staff.staff_id == identifier)
    )


def authenticate_user(
    db: Session,
    identifier: str,
    password: str,
    ip_address: str | None = None,
) -> User | None:
    """Validate credentials and record audit for the login attempt.

    Returns the user on success, or ``None`` on any failure. The API returns a
    single generic message so we never reveal whether an identifier exists.
    """
    user = find_user_by_identifier(db, identifier)

    if user is None:
        record_audit(
            db,
            action=LOGIN_FAILURE,
            status_value="FAILURE",
            ip_address=ip_address,
            detail="Unknown identifier",
        )
        db.commit()
        return None

    if not verify_password(password, user.password_hash):
        record_audit(
            db,
            action=LOGIN_FAILURE,
            status_value="FAILURE",
            user=user,
            department_id=user.department_id,
            ip_address=ip_address,
            detail="Invalid password",
        )
        db.commit()
        return None

    if not user.is_active:
        record_audit(
            db,
            action=LOGIN_FAILURE,
            status_value="INACTIVE",
            user=user,
            department_id=user.department_id,
            ip_address=ip_address,
            detail="Inactive account",
        )
        db.commit()
        return None

    user.last_login_at = datetime.now(timezone.utc)
    record_audit(
        db,
        action=LOGIN_SUCCESS,
        status_value="SUCCESS",
        user=user,
        department_id=user.department_id,
        ip_address=ip_address,
    )
    db.add(user)
    db.commit()
    return user


def issue_token(user: User) -> str:
    """Create a signed access token for the given user."""
    return create_access_token(user.id, user.role.value, user.department_id)


def resolve_public_id(user: User) -> str:
    """Return the official staff ID (staff record) or the account employee ID."""
    if user.staff is not None:
        return user.staff.staff_id
    return user.employee_id