"""Subject Pydantic schemas (create/read/update)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SubjectCreate(BaseModel):
    """Payload for creating a subject."""

    code: str = Field(..., min_length=1, max_length=20)
    name: str = Field(..., min_length=1, max_length=200)
    department_id: int
    credits: int = Field(0, ge=0, le=50)


class SubjectUpdate(BaseModel):
    """Payload for updating a subject (all fields optional)."""

    code: str | None = Field(None, min_length=1, max_length=20)
    name: str | None = Field(None, min_length=1, max_length=200)
    department_id: int | None = None
    credits: int | None = Field(None, ge=0, le=50)
    is_active: bool | None = None


class SubjectRead(BaseModel):
    """Read-only subject view."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    department_id: int
    credits: int
    is_active: bool
    created_at: datetime
    updated_at: datetime