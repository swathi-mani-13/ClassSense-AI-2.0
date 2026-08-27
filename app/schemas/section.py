"""Section Pydantic schemas (create/read/update)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SectionCreate(BaseModel):
    """Payload for creating a new section."""

    name: str = Field(..., min_length=1, max_length=100)
    year_level: int = Field(..., ge=1, le=6)
    department_id: int
    academic_year_id: int


class SectionUpdate(BaseModel):
    """Payload for updating a section (all fields optional)."""

    name: str | None = Field(None, min_length=1, max_length=100)
    year_level: int | None = Field(None, ge=1, le=6)
    department_id: int | None = None
    academic_year_id: int | None = None
    is_active: bool | None = None


class SectionRead(BaseModel):
    """Read-only view of a section."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    year_level: int
    department_id: int
    academic_year_id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime