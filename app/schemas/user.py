"""User Pydantic schemas (create/read) - no authentication logic."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.user import UserRole


class UserCreate(BaseModel):
    """Payload for creating a login account."""

    employee_id: str = Field(..., min_length=1, max_length=50)
    email: str = Field(..., min_length=1, max_length=255)
    full_name: str = Field(..., min_length=1, max_length=150)
    password: str = Field(..., min_length=8, max_length=200)
    role: UserRole
    department_id: int | None = None


class UserRead(BaseModel):
    """Read-only view of a user. Never contains a password or hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: str
    email: str
    full_name: str
    role: UserRole
    department_id: int | None
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime