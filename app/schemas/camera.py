"""Pydantic schemas for the Camera registry (Stage 7 integration layer).

No sensitive data (no video frames, no face data, no credentials) is ever
exposed through these schemas.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class CameraStatus(str, Enum):
    """Mirror of :class:`app.models.camera.CameraStatus`."""

    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    ERROR = "ERROR"
    INACTIVE = "INACTIVE"


class CameraContext(str, Enum):
    """Mirror of :class:`app.models.camera.CameraContext`."""

    ENTRANCE = "ENTRANCE"
    CLASSROOM = "CLASSROOM"


class CameraBase(BaseModel):
    """Fields shared by create and update operations."""

    camera_identifier: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=150)
    location: str | None = Field(None, max_length=255)
    section_id: int | None = None
    department_id: int | None = None
    is_active: bool = True
    status: CameraStatus = CameraStatus.ONLINE
    camera_source: str | None = "LAPTOP_WEBCAM"
    camera_context: CameraContext = CameraContext.ENTRANCE


class CameraCreate(CameraBase):
    """Payload to register a new camera.

    ``department_id`` and ``section_id`` are validated against the caller's
    scope server-side — the value here is never trusted as authoritative for
    authorization.
    """


class CameraUpdate(BaseModel):
    """Partial update: all fields optional."""

    model_config = ConfigDict(use_enum_values=True)

    camera_identifier: str | None = Field(None, min_length=1, max_length=100)
    name: str | None = Field(None, min_length=1, max_length=150)
    location: str | None = Field(None, max_length=255)
    section_id: int | None = None
    department_id: int | None = None
    is_active: bool | None = None
    status: CameraStatus | None = None
    camera_source: str | None = None
    camera_context: CameraContext | None = None


class CameraRead(BaseModel):
    """Public representation of a camera."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: int
    camera_identifier: str
    name: str
    location: str | None = None
    section_id: int | None = None
    department_id: int | None = None
    is_active: bool
    status: CameraStatus
    camera_source: str | None = None
    camera_context: CameraContext = CameraContext.ENTRANCE