"""Department Pydantic schemas (create/read/update)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DepartmentCreate(BaseModel):
    """Payload for creating a new department."""

    name: str = Field(..., min_length=1, max_length=120)
    code: str = Field(..., min_length=1, max_length=20)
    description: str | None = Field(None, max_length=500)


class DepartmentUpdate(BaseModel):
    """Payload for updating a department (all fields optional)."""

    name: str | None = Field(None, min_length=1, max_length=120)
    code: str | None = Field(None, min_length=1, max_length=20)
    description: str | None = Field(None, max_length=500)
    is_active: bool | None = None


class DepartmentRead(BaseModel):
    """Read-only view of a department."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime