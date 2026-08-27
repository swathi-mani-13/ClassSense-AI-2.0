"""Stage 10 Laptop Webcam & Recognition endpoints.

GET  /api/v1/webcam/status                 Webcam status & availability check.
POST /api/v1/webcam/test                   Safe webcam capture & connection diagnostic test.
POST /api/v1/webcam/capture-and-recognize  Capture webcam frame, run detection/recognition, generate monitoring events.

Authorization: ADMIN, HOD, CLASS_ADVISOR.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.auth import require_active_user
from app.database import get_db
from app.models.user import User
from app.services.recognition_pipeline_service import (
    process_webcam_frame_and_recognize,
)
from app.services.webcam_service import (
    get_webcam_status,
    test_webcam_connection,
)

router = APIRouter(prefix="/api/v1/webcam", tags=["webcam"])


@router.get(
    "/status",
    response_model=dict,
    summary="Webcam availability status",
    description="Check whether local laptop webcam is available and query resolution properties.",
)
def api_webcam_status(
    device_index: int | None = Query(None, description="Optional webcam device index override"),
    current_user: User = Depends(require_active_user),
) -> dict:
    return get_webcam_status(device_index)


@router.post(
    "/test",
    response_model=dict,
    summary="Test webcam connection",
    description="Safely test opening the webcam, capturing one diagnostic frame, and releasing hardware.",
)
def api_webcam_test(
    device_index: int | None = Query(None, description="Optional webcam device index override"),
    current_user: User = Depends(require_active_user),
) -> dict:
    return test_webcam_connection(device_index)


@router.post(
    "/capture-and-recognize",
    response_model=dict,
    summary="Capture frame & run face recognition",
    description=(
        "Triggers single-frame webcam capture, detects faces, matches against "
        "enrolled student reference photos, and records Stage 9 monitoring events."
    ),
)
def api_capture_and_recognize(
    camera_identifier: str = Query("WEBCAM_0", description="Camera identifier reference string"),
    device_index: int | None = Query(None, description="Optional webcam device index override"),
    cooldown_seconds: int | None = Query(None, description="Optional duplicate debouncing cooldown window in seconds"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return process_webcam_frame_and_recognize(
        db=db,
        current_user=current_user,
        camera_identifier=camera_identifier,
        device_index=device_index,
        cooldown_seconds=cooldown_seconds,
    )
