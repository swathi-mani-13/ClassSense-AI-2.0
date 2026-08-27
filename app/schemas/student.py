"""Student Pydantic schemas (create/read/update)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class StudentCreate(BaseModel):
    """Payload for creating a student record."""

    student_id: str = Field(..., min_length=1, max_length=50)
    roll_number: str | None = Field(None, max_length=50)
    full_name: str = Field(..., min_length=1, max_length=150)
    email: str | None = Field(None, max_length=255)
    phone: str | None = Field(None, max_length=20)
    department_id: int
    section_id: int | None = None
    academic_year_id: int | None = None
    admission_year: int | None = Field(None, ge=1900, le=2100)
    photo_path: str | None = Field(None, max_length=500)


class StudentUpdate(BaseModel):
    """Payload for updating a student (all fields optional)."""

    student_id: str | None = Field(None, min_length=1, max_length=50)
    roll_number: str | None = Field(None, max_length=50)
    full_name: str | None = Field(None, min_length=1, max_length=150)
    email: str | None = Field(None, max_length=255)
    phone: str | None = Field(None, max_length=20)
    department_id: int | None = None
    section_id: int | None = None
    academic_year_id: int | None = None
    admission_year: int | None = Field(None, ge=1900, le=2100)
    photo_path: str | None = Field(None, max_length=500)
    is_active: bool | None = None


class StudentRead(BaseModel):
    """Read-only view of a student."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: str
    roll_number: str | None
    full_name: str
    email: str | None
    phone: str | None
    department_id: int
    section_id: int | None
    academic_year_id: int | None
    admission_year: int | None
    photo_path: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime