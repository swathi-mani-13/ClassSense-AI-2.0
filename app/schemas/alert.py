"""Pydantic schemas for administrative alerts (Stage 9 backend)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.alert import AlertSeverity, AlertStatus, AlertType


class AlertCreateInternal(BaseModel):
    """Internal creation payload for an administrative alert."""

    alert_type: AlertType
    severity: AlertSeverity = AlertSeverity.WARNING
    camera_id: str | None = Field(None, max_length=100)
    camera_fk: int | None = None
    student_id: int | None = None
    section_id: int | None = None
    department_id: int | None = None
    message: str = Field(..., min_length=1, max_length=500)


class AlertRead(BaseModel):
    """Public read representation of an administrative alert."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: int
    alert_type: AlertType
    severity: AlertSeverity
    status: AlertStatus
    camera_id: str | None = None
    camera_fk: int | None = None
    student_id: int | None = None
    section_id: int | None = None
    department_id: int | None = None
    message: str
    created_at: datetime
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None
    acknowledged_by: int | None = None
    resolved_by: int | None = None


class AlertActionResponse(BaseModel):
    """Response payload after acknowledging or resolving an alert."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: int
    status: AlertStatus
    acknowledged_at: datetime | None = None
    acknowledged_by: int | None = None
    resolved_at: datetime | None = None
    resolved_by: int | None = None
    message: str
