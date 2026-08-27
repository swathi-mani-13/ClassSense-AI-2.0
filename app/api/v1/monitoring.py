"""Stage 9 Live Monitoring endpoints.

GET  /api/v1/monitoring/events                List monitoring events (scoped, filtered).
POST /api/v1/monitoring/events                Record a monitoring event.
GET  /api/v1/monitoring/cameras               Camera health status overview (scoped).
POST /api/v1/monitoring/cameras/{id}/health   Update camera operational status & record health event.
GET  /api/v1/monitoring/cameras/{id}/events   Recent events for a specific camera.
GET  /api/v1/monitoring/students/{id}/events  Authorized monitoring events for a student.

Authorization: ADMIN college-wide; HOD own department; CLASS_ADVISOR assigned sections.
"""

from __future__ import annotations

from datetime import datetime
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.auth import require_active_user
from app.database import get_db
from app.models.user import User
from app.schemas.monitoring import (
    CameraHealthRead,
    CameraHealthUpdate,
    MonitoringEventCreate,
    MonitoringEventRead,
)
from app.services.crud_service import pagination_params
from app.services.monitoring_service import (
    get_camera_events,
    get_cameras_health,
    get_student_events,
    list_monitoring_events,
    record_monitoring_event,
    update_camera_health,
)

router = APIRouter(prefix="/api/v1/monitoring", tags=["monitoring"])


@router.get(
    "/events",
    response_model=dict,
    summary="List monitoring events (scoped)",
    description=(
        "ADMIN sees all events; HOD sees department events; "
        "CLASS_ADVISOR sees assigned section events. Supports filtering by "
        "camera_id, student_id, event_type, status, and date range."
    ),
)
def api_list_monitoring_events(
    camera_id: str | None = Query(None, description="Filter by camera identifier"),
    student_id: int | None = Query(None, description="Filter by student database ID"),
    event_type: str | None = Query(None, description="Filter by event type"),
    status: str | None = Query(None, description="Filter by event status"),
    start_time: datetime | None = Query(None, description="ISO start timestamp filter"),
    end_time: datetime | None = Query(None, description="ISO end timestamp filter"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    page, page_size = pagination_params(page=page, page_size=page_size)
    return list_monitoring_events(
        db=db,
        current_user=current_user,
        camera_id=camera_id,
        student_id=student_id,
        event_type=event_type,
        status_filter=status,
        start_time=start_time,
        end_time=end_time,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/events",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    summary="Record a monitoring event",
    description="Ingest or manually record a camera/student monitoring event.",
)
def api_record_monitoring_event(
    payload: MonitoringEventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return record_monitoring_event(db, payload, current_user)


@router.get(
    "/cameras",
    response_model=list[CameraHealthRead],
    summary="Camera health monitoring status (scoped)",
    description="Returns current operational status for all cameras visible to current user.",
)
def api_get_cameras_health(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> list[dict]:
    return get_cameras_health(db, current_user)


@router.post(
    "/cameras/{camera_id}/health",
    response_model=CameraHealthRead,
    summary="Update camera status & record health change",
    description="Update operational status (ONLINE, OFFLINE, DEGRADED, UNKNOWN, ERROR) for a camera.",
)
def api_update_camera_health(
    camera_id: int,
    payload: CameraHealthUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return update_camera_health(db, current_user, camera_id, payload)


@router.get(
    "/cameras/{camera_id}/events",
    response_model=dict,
    summary="Get recent events for a camera",
    description="Returns monitoring events for a specific camera endpoint.",
)
def api_get_camera_events(
    camera_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    page, page_size = pagination_params(page=page, page_size=page_size)
    return get_camera_events(
        db=db,
        camera_id_param=camera_id,
        current_user=current_user,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/students/{student_id}/events",
    response_model=dict,
    summary="Get authorized monitoring events for a student",
    description="Returns monitoring events associated with a specific student.",
)
def api_get_student_events(
    student_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    page, page_size = pagination_params(page=page, page_size=page_size)
    return get_student_events(
        db=db,
        student_id=student_id,
        current_user=current_user,
        page=page,
        page_size=page_size,
    )
