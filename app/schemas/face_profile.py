"""Student face-profile Pydantic schemas (Stage 5 foundation)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class StudentFaceProfileRead(BaseModel):
    """Read-only view of a student's face-enrollment profile.

    ``image_path`` is a safe RELATIVE media path (never an absolute server
    filesystem path).
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    image_path: str
    status: str
    created_at: datetime
    updated_at: datetime