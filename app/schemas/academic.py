"""Academic year Pydantic schemas (create/read/update)."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class AcademicYearCreate(BaseModel):
    """Payload for creating a new academic year."""

    name: str = Field(..., min_length=1, max_length=50)
    start_date: date
    end_date: date
    is_current: bool = False


class AcademicYearUpdate(BaseModel):
    """Payload for updating an academic year (all fields optional)."""

    name: str | None = Field(None, min_length=1, max_length=50)
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool | None = None
    is_active: bool | None = None


class AcademicYearRead(BaseModel):
    """Read-only view of an academic year."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    start_date: date
    end_date: date
    is_current: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime