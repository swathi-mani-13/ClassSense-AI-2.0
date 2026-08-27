"""Stage 9 Alert Management endpoints.

GET  /api/v1/alerts                   List administrative alerts (scoped, filtered).
GET  /api/v1/alerts/{id}              Get detailed information for one alert.
POST /api/v1/alerts/{id}/acknowledge  Acknowledge an open alert.
POST /api/v1/alerts/{id}/resolve      Resolve an open/acknowledged alert.

Authorization: ADMIN college-wide; HOD own department; CLASS_ADVISOR assigned sections.
"""

from __future__ import annotations

from datetime import datetime
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.auth import require_active_user
from app.database import get_db
from app.models.user import User
from app.schemas.alert import AlertActionResponse, AlertRead
from app.services.crud_service import pagination_params
from app.services.monitoring_service import (
    acknowledge_alert,
    get_alert,
    list_alerts,
    resolve_alert,
)

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])


@router.get(
    "",
    response_model=dict,
    summary="List administrative alerts (scoped)",
    description=(
        "ADMIN sees all alerts; HOD sees department alerts; "
        "CLASS_ADVISOR sees assigned section alerts. Supports filtering by "
        "status, severity, alert_type, camera_id, student_id, and section_id."
    ),
)
def api_list_alerts(
    status: str | None = Query(None, description="Filter by status (OPEN, ACKNOWLEDGED, RESOLVED)"),
    severity: str | None = Query(None, description="Filter by severity (INFO, WARNING, CRITICAL)"),
    alert_type: str | None = Query(None, description="Filter by alert type"),
    camera_id: str | None = Query(None, description="Filter by camera identifier"),
    student_id: int | None = Query(None, description="Filter by student ID"),
    section_id: int | None = Query(None, description="Filter by section ID"),
    start_time: datetime | None = Query(None, description="ISO start timestamp filter"),
    end_time: datetime | None = Query(None, description="ISO end timestamp filter"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    page, page_size = pagination_params(page=page, page_size=page_size)
    return list_alerts(
        db=db,
        current_user=current_user,
        status_filter=status,
        severity_filter=severity,
        alert_type_filter=alert_type,
        camera_id=camera_id,
        student_id=student_id,
        section_id=section_id,
        start_time=start_time,
        end_time=end_time,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{alert_id}",
    response_model=AlertRead,
    summary="Get alert details",
    description="Fetch single alert by ID within caller's authorized scope.",
)
def api_get_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return get_alert(db, alert_id, current_user)


@router.post(
    "/{alert_id}/acknowledge",
    response_model=AlertActionResponse,
    summary="Acknowledge an alert",
    description="Mark an alert as ACKNOWLEDGED and record acknowledging user & timestamp.",
)
def api_acknowledge_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return acknowledge_alert(db, alert_id, current_user)


@router.post(
    "/{alert_id}/resolve",
    response_model=AlertActionResponse,
    summary="Resolve an alert",
    description="Mark an alert as RESOLVED and record resolving user & timestamp.",
)
def api_resolve_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return resolve_alert(db, alert_id, current_user)
