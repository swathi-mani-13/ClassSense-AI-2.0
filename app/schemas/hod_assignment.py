"""HOD assignment schemas (create/read)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class HodAssignmentCreate(BaseModel):
    """Payload for assigning an HOD to a department."""

    user_id: int
    department_id: int


class HodAssignmentRead(BaseModel):
    """Read-only HOD assignment view."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    department_id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime