"""Pydantic schemas for live monitoring & camera health (Stage 9 backend)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.camera import CameraStatus
from app.models.monitoring import MonitoringEventStatus, MonitoringEventType


class MonitoringEventCreate(BaseModel):
    """Payload to record a new monitoring event."""

    camera_id: str | None = Field(None, max_length=100)
    camera_fk: int | None = None
    student_id: int | None = None
    student_code: str | None = Field(None, max_length=50)
    section_id: int | None = None
    department_id: int | None = None
    event_type: MonitoringEventType
    event_time: datetime | None = None
    confidence: float | None = Field(None, ge=0.0, le=1.0)
    status: MonitoringEventStatus = MonitoringEventStatus.NORMAL
    details: str | None = Field(None, max_length=500)
    metadata_json: str | None = Field(None, max_length=1000)


class MonitoringEventRead(BaseModel):
    """Public read representation of a monitoring event."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: int
    camera_id: str | None = None
    camera_fk: int | None = None
    student_id: int | None = None
    student_code: str | None = None
    section_id: int | None = None
    department_id: int | None = None
    event_type: MonitoringEventType
    event_time: datetime
    confidence: float | None = None
    status: MonitoringEventStatus
    details: str | None = None
    metadata_json: str | None = None
    created_at: datetime


class CameraHealthUpdate(BaseModel):
    """Payload to update operational health status of a camera."""

    status: CameraStatus
    details: str | None = Field(None, max_length=500)


class CameraHealthRead(BaseModel):
    """Public camera health summary."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: int
    camera_identifier: str
    name: str
    location: str | None = None
    status: CameraStatus
    section_id: int | None = None
    department_id: int | None = None
    updated_at: datetime | None = None
