"""Camera management endpoints (Stage 7 integration layer).

GET/POST/PATCH/DELETE /api/v1/cameras
GET  /api/v1/cameras/me   (scoped list of cameras the caller may use)

Authorization: ADMIN college-wide; HOD own department; CLASS_ADVISOR
only cameras relevant to their assigned sections. Client-supplied
``department_id``/``section_id`` are never trusted as authoritative —
access is derived from the authenticated database user and assignment
relationships.
"""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.auth import require_active_user
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.camera import CameraCreate, CameraRead, CameraUpdate
from app.services.camera_service import (
    create_camera,
    deactivate_camera,
    get_camera,
    list_cameras,
    update_camera,
)
from app.services.crud_service import pagination_params

router = APIRouter(prefix="/api/v1/cameras", tags=["cameras"])


@router.post(
    "",
    response_model=CameraRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new camera",
    description="Register a camera for the recognition pipeline. ADMIN creates "
    "college-wide; HOD/CLASS_ADVISOR must stay within their scoped department/section.",
)
def api_create_camera(
    payload: CameraCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return create_camera(db, current_user, payload)


@router.get(
    "",
    response_model=dict,
    summary="List cameras (scoped)",
    description="ADMIN sees all; HOD sees own department; CLASS_ADVISOR sees "
    "their assigned sections plus any college-wide cameras.",
)
def api_list_cameras(
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    page, page_size = pagination_params(page=page, page_size=page_size)
    return list_cameras(db, current_user, page, page_size)


@router.get(
    "/me",
    response_model=dict,
    summary="List my cameras",
    description="Convenience endpoint returning the cameras the authenticated "
    "user is authorized to manage.",
)
def api_my_cameras(
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    page, page_size = pagination_params(page=page, page_size=page_size)
    return list_cameras(db, current_user, page, page_size)


@router.get(
    "/{camera_id}",
    response_model=CameraRead,
    summary="Get a camera",
    description="Fetch a single camera within the caller's department/section scope.",
)
def api_get_camera(
    camera_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return get_camera(db, camera_id, current_user)


@router.patch(
    "/{camera_id}",
    response_model=CameraRead,
    summary="Update a camera",
    description="Update a camera's metadata within the caller's scope. All "
    "authorization is re-enforced server-side.",
)
def api_update_camera(
    camera_id: int,
    payload: CameraUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return update_camera(db, current_user, camera_id, payload)


@router.delete(
    "/{camera_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate a camera",
    description="Soft-deactivate a camera (marks is_active=false, status=INACTIVE).",
)
def api_delete_camera(
    camera_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> None:
    deactivate_camera(db, current_user, camera_id)


# --- Stage 12 Entrance & Classroom Processing Endpoints ---

from app.services.presence_service import (
    get_camera_entries,
    get_camera_presence_summary,
    process_classroom_webcam_frame,
    process_entrance_webcam_frame,
)


@router.post(
    "/{camera_id}/entrance/process",
    response_model=dict,
    summary="Process entrance camera frame",
    description="Capture webcam frame and execute ENTRANCE recognition workflow (ENTRY_DETECTED events).",
)
def api_process_entrance_camera(
    camera_id: str,
    device_index: int | None = None,
    cooldown_seconds: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return process_entrance_webcam_frame(
        db=db,
        current_user=current_user,
        camera_identifier=camera_id,
        device_index=device_index,
        cooldown_seconds=cooldown_seconds,
    )


@router.post(
    "/{camera_id}/classroom/process",
    response_model=dict,
    summary="Process classroom camera frame",
    description="Capture webcam frame and execute CLASSROOM presence workflow with section membership validation.",
)
def api_process_classroom_camera(
    camera_id: str,
    device_index: int | None = None,
    cooldown_seconds: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return process_classroom_webcam_frame(
        db=db,
        current_user=current_user,
        camera_identifier=camera_id,
        device_index=device_index,
        cooldown_seconds=cooldown_seconds,
    )


@router.get(
    "/{camera_id}/presence",
    response_model=dict,
    summary="Get camera presence summary",
    description="Query continuous presence & last-seen status for a classroom camera.",
)
def api_get_camera_presence(
    camera_id: str,
    threshold_seconds: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return get_camera_presence_summary(
        db=db,
        camera_identifier=camera_id,
        current_user=current_user,
        threshold_seconds=threshold_seconds,
    )


@router.get(
    "/{camera_id}/entries",
    response_model=dict,
    summary="Get camera entry events",
    description="Retrieve recent ENTRY_DETECTED events recorded by an entrance camera.",
)
def api_get_camera_entries(
    camera_id: str,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    return get_camera_entries(
        db=db,
        camera_identifier=camera_id,
        current_user=current_user,
        limit=limit,
    )