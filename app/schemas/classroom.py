"""Classroom Pydantic schemas (create/read/update)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ClassroomCreate(BaseModel):
    """Payload for creating a classroom."""

    name: str = Field(..., min_length=1, max_length=100)
    building: str | None = Field(None, max_length=100)
    floor: int | None = Field(None, ge=0)
    room_number: str = Field(..., min_length=1, max_length=20)
    department_id: int | None = None
    capacity: int | None = Field(None, ge=0)


class ClassroomUpdate(BaseModel):
    """Payload for updating a classroom (all fields optional)."""

    name: str | None = Field(None, min_length=1, max_length=100)
    building: str | None = Field(None, max_length=100)
    floor: int | None = Field(None, ge=0)
    room_number: str | None = Field(None, min_length=1, max_length=20)
    department_id: int | None = None
    capacity: int | None = Field(None, ge=0)
    is_active: bool | None = None


class ClassroomRead(BaseModel):
    """Read-only classroom view."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    building: str | None
    floor: int | None
    room_number: str
    department_id: int | None
    capacity: int | None
    is_active: bool
    created_at: datetime
    updated_at: datetime