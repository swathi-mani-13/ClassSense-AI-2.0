"""Authentication Pydantic schemas (login, token, logged-in user)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.user import UserRole


class LoginRequest(BaseModel):
    """Credentials for the single common login endpoint.

    ``identifier`` may be an official email, an official college ID, or an
    official faculty (staff) ID. The backend derives the role automatically.
    """

    identifier: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=1, max_length=255)


class TokenResponse(BaseModel):
    """Successful login response. Never includes a password or hash."""

    access_token: str
    token_type: str = "bearer"
    user_id: int
    role: UserRole
    department_id: int | None
    staff_id: str


class MeResponse(BaseModel):
    """Current authenticated user profile."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: str
    email: str
    full_name: str
    role: UserRole
    department_id: int | None
    is_active: bool
    last_login_at: datetime | None
    staff_id: str


class LogoutResponse(BaseModel):
    """Response to a logout request.

    JWT access tokens are stateless; removing the client copy does not
    invalidate an already-issued token server-side. This endpoint records a
    LOGOUT audit event and documents that token revocation/blacklisting is a
    future capability for this architecture.
    """

    message: str