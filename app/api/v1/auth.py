"""Authentication endpoints: login, logout and current-user profile."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, require_active_user
from app.database import get_db
from app.models.user import User
from app.schemas.auth import LogoutResponse, LoginRequest, MeResponse, TokenResponse
from app.services.auth_service import (
    LOGOUT,
    authenticate_user,
    issue_token,
    record_audit,
    resolve_public_id,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Common login for ADMIN / HOD / CLASS_ADVISOR.

    The role is derived from the account in the database, never from the
    client. Student accounts do not exist and can never log in.
    """
    ip_address = request.client.host if request.client else None
    user = authenticate_user(db, payload.identifier, payload.password, ip_address)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    return TokenResponse(
        access_token=issue_token(user),
        user_id=user.id,
        role=user.role,
        department_id=user.department_id,
        staff_id=resolve_public_id(user),
    )


@router.post("/logout", response_model=LogoutResponse)
def logout(
    current_user: User = Depends(require_active_user),
    request: Request = None,
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """Record a LOGOUT audit event.

    JWT access tokens are stateless; clearing the client copy does not revoke
    the token server-side. This architecture is ready for a future token
    blacklist/revocation mechanism, but does not fake revocation here.
    """
    ip_address = request.client.host if (request and request.client) else None
    record_audit(
        db,
        action=LOGOUT,
        status_value="SUCCESS",
        user=current_user,
        department_id=current_user.department_id,
        ip_address=ip_address,
    )
    db.commit()
    return LogoutResponse(
        message="Logged out. The access token is stateless and remains valid until it "
        "expires; token revocation/blacklisting is a future capability."
    )


@router.get("/me", response_model=MeResponse)
def read_me(current_user: User = Depends(require_active_user)) -> MeResponse:
    """Return the profile of the currently authenticated user."""
    return MeResponse(
        id=current_user.id,
        employee_id=current_user.employee_id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        department_id=current_user.department_id,
        is_active=current_user.is_active,
        last_login_at=current_user.last_login_at,
        staff_id=resolve_public_id(current_user),
    )