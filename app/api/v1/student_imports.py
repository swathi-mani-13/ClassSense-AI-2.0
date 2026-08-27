"""Stage 5 endpoints: student bulk import + student face-profile foundation.

Authorization (always derived from the authenticated database user):
    - ADMIN: import into any department; manage any student's photo.
    - HOD: import into / manage photos of their OWN department only.
    - CLASS_ADVISOR: import into / manage photos of ASSIGNED sections only.

This router is registered BEFORE the students CRUD router in ``main.py`` so
that static paths such as ``GET /students/imports`` are never shadowed by the
``GET /students/{student_id}`` detail route.
"""

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import require_active_user, require_roles
from app.database import get_db
from app.models.face_profile import StudentFaceProfile
from app.models.student import Student
from app.models.student_import import StudentImport
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.face_profile import StudentFaceProfileRead
from app.schemas.student_import import (
    ImportConfirmRequest,
    ImportPreviewResponse,
    ImportResultResponse,
    StudentImportRead,
)
from app.services.crud_service import paginate, pagination_params
from app.services.master_data_service import assert_student_access
from app.services.student_face_service import (
    get_face_profile_or_404,
    save_student_photo,
)
from app.services.student_import_service import build_preview, confirm_import

router = APIRouter(prefix="/api/v1/students", tags=["students"])

_IMPORT_ROLES = (UserRole.ADMIN, UserRole.HOD, UserRole.CLASS_ADVISOR)


def _get_student_or_404(db: Session, student_id: int) -> Student:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found",
        )
    return student


@router.post(
    "/import/preview",
    response_model=ImportPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Preview a student bulk-import file (CSV/XLSX)",
    description=(
        "Uploads a college dataset, validates every row against master data "
        "and duplicates, and returns a preview. Nothing is imported yet. The "
        "response carries a short-lived signed `import_token` that must be "
        "sent to `/import/confirm`."
    ),
)
def preview_import(
    file: UploadFile = File(..., description="CSV or XLSX dataset"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*_IMPORT_ROLES)),
) -> ImportPreviewResponse:
    content = file.file.read()
    data = build_preview(db, current_user, content, file.filename or "")
    return ImportPreviewResponse(**data)


@router.post(
    "/import/confirm",
    response_model=ImportResultResponse,
    status_code=status.HTTP_200_OK,
    summary="Confirm a previewed student bulk import",
    description=(
        "Accepts only the signed token returned by the preview endpoint. All "
        "rows are revalidated against the live database and inserted in a "
        "single transaction (all-or-nothing)."
    ),
)
def confirm_student_import(
    payload: ImportConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*_IMPORT_ROLES)),
) -> ImportResultResponse:
    ip_address = request.client.host if request.client else None
    result = confirm_import(db, current_user, payload.import_token, ip_address)
    return ImportResultResponse(**result)


@router.get(
    "/imports",
    response_model=PaginatedResponse[StudentImportRead],
    summary="List student-import history",
    description=(
        "ADMIN sees all imports, HOD sees imports within their department, "
        "CLASS_ADVISOR sees their own imports."
    ),
)
def list_imports(
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> dict:
    page, page_size = pagination_params(page=page, page_size=page_size)
    statement = select(StudentImport).order_by(StudentImport.id.desc())
    if current_user.role is UserRole.HOD:
        statement = statement.where(StudentImport.department_id == current_user.department_id)
    elif current_user.role is UserRole.CLASS_ADVISOR:
        # Advisors only see their own import history.
        statement = statement.where(StudentImport.uploaded_by == current_user.id)

    rows, total, current_page, total_pages = paginate(db, statement, page, page_size)
    return {
        "items": rows,
        "total": total,
        "page": current_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.post(
    "/{student_id}/face-profile",
    response_model=StudentFaceProfileRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a student reference photo (face-enrollment foundation)",
    description=(
        "Stores a JPEG/PNG/WEBP reference image for future AI processing. "
        "NO recognition is performed. ADMIN: any student; HOD: own "
        "department; CLASS_ADVISOR: assigned sections."
    ),
)
def upload_face_profile(
    student_id: int,
    request: Request,
    db: Session = Depends(get_db),
    file: UploadFile = File(..., description="JPEG, PNG or WEBP image (max 5 MB)"),
    current_user: User = Depends(require_roles(*_IMPORT_ROLES)),
) -> StudentFaceProfile:
    student = _get_student_or_404(db, student_id)
    # Reuses the existing per-student authorization rules (Stage 3/4).
    assert_student_access(current_user, student, db)

    content = file.file.read()
    profile = save_student_photo(db, student, file.filename, content)
    return profile


@router.get(
    "/{student_id}/face-profile",
    response_model=StudentFaceProfileRead,
    summary="Get a student's face-enrollment profile",
)
def read_face_profile(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> StudentFaceProfile:
    student = _get_student_or_404(db, student_id)
    assert_student_access(current_user, student, db)
    return get_face_profile_or_404(db, student_id)