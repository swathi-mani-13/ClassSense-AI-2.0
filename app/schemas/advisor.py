"""Advisor assignment Pydantic schemas (create/read)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AdvisorAssignmentCreate(BaseModel):
    """Payload for assigning a Class Advisor to a section."""

    user_id: int
    section_id: int
    department_id: int
    assignment_label: str | None = Field(None, max_length=100)


class AdvisorAssignmentRead(BaseModel):
    """Read-only view of a section-advisor assignment."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    section_id: int
    department_id: int
    assignment_label: str | None
    is_active: bool
    created_at: datetime