"""Stage 6 recognition-integration endpoints.

POST /api/v1/recognition/events  ingest a recognition result from the other
                                 team's pipeline.
GET  /api/v1/recognition/events  list recent recognition events (scoped).

Authorization is always derived from the authenticated database user: ADMIN
college-wide, HOD own department, CLASS_ADVISOR assigned sections. The request
never carries role/department/student-name/attendance fields.
"""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import require_active_user, require_roles
from app.database import get_db
from app.models.recognition import RecognitionEvent
from app.models.user import User, UserRole
from app.schemas.recognition import RecognitionEventCreate, RecognitionEventRead
from app.services.crud_service import paginate, pagination_params
from app.services.recognition_service import create_recognition_event

router = APIRouter(prefix="/api/v1/recognition", tags=["recognition"])

_INGEST_ROLES = (UserRole.ADMIN, UserRole.HOD, UserRole.CLASS_ADVISOR)


@router.post(
    "/events",
    response_model=RecognitionEventRead,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a face-recognition result",
    description=(
        "Accepts a recognition event (official student_id + confidence + "
        "camera/class context) from the recognition pipeline. The backend "
        "resolves the student, classifies confidence against the configured "
        "threshold, authorizes the caller from database relationships, and "
        "persists the event for the attendance engine. Creates only evidence - "
        "never attendance."
    ),
)
def submit_recognition_event(
    payload: RecognitionEventCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*_INGEST_ROLES)),
) -> dict:
    ip_address = request.client.host if request.client else None
    return create_recognition_event(db, current_user, payload, ip_address)


@router.get(
    "/events",
    response_model=dict,
    summary="List recognition events (scoped)",
    description=(
        "ADMIN sees all events; HOD sees events in their department; "
        "CLASS_ADVISOR sees events for their assigned sections."
    ),
)
def list_recognition_events(
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    page, page_size = pagination_params(page=page, page_size=page_size)
    statement = select(RecognitionEvent).order_by(RecognitionEvent.id.desc())
    if current_user.role is UserRole.HOD:
        statement = statement.where(
            RecognitionEvent.department_id == current_user.department_id
        )
    elif current_user.role is UserRole.CLASS_ADVISOR:
        from app.services.master_data_service import assigned_section_ids

        assigned = assigned_section_ids(db, current_user)
        if assigned:
            statement = statement.where(RecognitionEvent.section_id.in_(assigned))
        else:
            statement = statement.where(RecognitionEvent.id == -1)

    rows, total, current_page, total_pages = paginate(db, statement, page, page_size)
    return {
        "items": [
            {
                "event_id": r.id,
                "student_id": r.student_id,
                "student_name": r.student_name,
                "confidence": r.confidence,
                "camera_id": r.camera_id,
                "status": r.status.value if hasattr(r.status, "value") else r.status,
                "recognized_at": r.recognized_at,
                "department_id": r.department_id,
                "section_id": r.section_id,
                "duplicate": r.duplicate,
            }
            for r in rows
        ],
        "total": total,
        "page": current_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }