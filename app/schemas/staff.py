"""Staff Pydantic schemas (create/read/update)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class StaffCreate(BaseModel):
    """Payload for creating a staff profile."""

    user_id: int | None = None
    staff_id: str = Field(..., min_length=1, max_length=50)
    name: str | None = Field(None, max_length=150)
    email: str | None = Field(None, max_length=255)
    department_id: int | None = None
    designation: str | None = Field(None, max_length=150)
    phone: str | None = Field(None, max_length=20)


class StaffUpdate(BaseModel):
    """Payload for updating a staff profile (all fields optional)."""

    name: str | None = Field(None, min_length=1, max_length=150)
    email: str | None = Field(None, max_length=255)
    user_id: int | None = None
    department_id: int | None = None
    designation: str | None = Field(None, max_length=150)
    phone: str | None = Field(None, max_length=20)
    is_active: bool | None = None


class StaffRead(BaseModel):
    """Read-only view of a staff profile."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    staff_id: str
    name: str | None
    email: str | None
    user_id: int | None
    department_id: int | None
    designation: str | None
    phone: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime