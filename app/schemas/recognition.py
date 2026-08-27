"""Recognition-integration Pydantic schemas (Stage 6).

Only the minimal fields a recognition pipeline must/can send are accepted.
Anything sensitive (role, department_id, student name, attendance status) is
intentionally NOT part of the request: it is resolved from the database
server-side.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RecognitionEventCreate(BaseModel):
    """Payload the other team's recognition pipeline sends.

    ``student_id`` is the OFFICIAL college-issued student ID (may be null to
    report an unknown face). ``confidence`` is 0-100. ``section_id`` is an
    optional class-context check the backend verifies for consistency.
    """

    student_id: str | None = Field(None, min_length=1, max_length=50)
    confidence: float = Field(..., ge=0.0, le=100.0)
    camera_id: str | None = Field(None, min_length=1, max_length=64)
    section_id: int | None = None
    recognized_at: datetime | None = None


class RecognitionEventRead(BaseModel):
    """Clean response to the recognition pipeline / frontend.

    ``student_name`` and ``department_id`` are resolved from the database and
    are never echoed from the client. No passwords/secrets are exposed.
    """

    model_config = ConfigDict(from_attributes=True)

    event_id: int
    student_id: str | None
    student_name: str | None
    confidence: float | None
    camera_id: str | None
    status: str
    recognized_at: datetime | None
    department_id: int | None
    section_id: int | None
    duplicate: bool