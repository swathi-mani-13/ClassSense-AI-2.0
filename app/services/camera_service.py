"""Camera management service (Stage 7 backend integration layer).

Business logic for registering and looking up cameras. Authorization is
enforced server-side from the authenticated user's database relationships —
never from client-supplied ``department_id``/``section_id``. This service
reuses the existing Stage 3 scoping helpers from ``app.core.auth`` instead of
duplicating authorization logic.
"""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import (
    assert_class_access,
    assert_department_access,
    department_scope,
)
from app.models.academic import Section
from app.models.audit import AuditLog
from app.models.camera import Camera
from app.models.department import Department
from app.models.user import User, UserRole
from app.schemas.camera import CameraCreate, CameraStatus, CameraUpdate
from app.services.crud_service import (
    ensure_department_active,
    get_academic_year_or_404,
    get_department_or_404,
    paginate,
    pagination_params,
)

# Audit actions for camera management.
CAMERA_CREATED = "CAMERA_CREATED"
CAMERA_UPDATED = "CAMERA_UPDATED"
CAMERA_DELETED = "CAMERA_DEACTIVATED"


def list_cameras(
    db: Session,
    current_user: User,
    page: int,
    page_size: int,
) -> dict:
    """List cameras visible to the authenticated user (scoped, paged)."""
    stmt = select(Camera).where(Camera.is_active.is_(True))
    if current_user.role is not UserRole.ADMIN:
        dept_scope = department_scope(current_user)
        stmt = stmt.where(Camera.department_id == dept_scope)
        if current_user.role is UserRole.CLASS_ADVISOR:
            from app.services.master_data_service import assigned_section_ids

            assigned = assigned_section_ids(db, current_user)
            if assigned:
                stmt = stmt.where(
                    (Camera.section_id.in_(assigned)) | (Camera.section_id.is_(None))
                )
            else:
                stmt = stmt.where(Camera.id == -1)  # empty page
    rows, total, cur, total_pages = paginate(db, stmt, page, page_size)
    return {
        "items": [_to_read(r) for r in rows],
        "total": total,
        "page": cur,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def get_camera(db: Session, camera_id: int, current_user: User) -> dict:
    """Fetch a single camera, enforcing the caller's department/section scope."""
    camera = db.get(Camera, camera_id)
    if camera is None or not camera.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found",
        )
    if current_user.role is not UserRole.ADMIN:
        if not _has_department_access(current_user, camera.department_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to this camera is forbidden",
            )
        if (
            current_user.role is UserRole.CLASS_ADVISOR
            and camera.section_id is not None
        ):
            section = db.get(Section, camera.section_id)
            if section is None or not _is_assigned(current_user, db, section):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access to this camera is forbidden",
                )
        return _to_read(camera)


def create_camera(db: Session, current_user: User, payload: CameraCreate) -> dict:
    """Register a new camera within the caller's authorized scope."""
    department = (
        get_department_or_404(db, payload.department_id)
        if payload.department_id
        else None
    )
    if department is not None:
        ensure_department_active(department)
        assert_department_access(current_user, department.id)

    if payload.section_id is not None:
        section = db.get(Section, payload.section_id)
        if section is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Section not found",
            )
        if not section.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Section is not active",
            )
        if department is not None and section.department_id != department.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Section does not belong to the specified department",
            )
        assert_class_access(current_user, section, db)

    existing = db.scalar(
        select(func.count())
        .select_from(Camera)
        .where(Camera.camera_identifier == payload.camera_identifier)
    )
    if existing > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Camera identifier '{payload.camera_identifier}' already exists",
        )

    status_val = payload.status.value if isinstance(payload.status, CameraStatus) else payload.status
    camera = Camera(
        camera_identifier=payload.camera_identifier,
        name=payload.name,
        location=payload.location,
        section_id=payload.section_id,
        department_id=payload.department_id,
        is_active=payload.is_active,
        status=status_val,
    )
    db.add(camera)
    db.flush()
    db.refresh(camera)
    _record_audit(db, CAMERA_CREATED, current_user, camera, "created")
    db.commit()
    db.refresh(camera)
    return _to_read(camera)


def update_camera(
    db: Session,
    current_user: User,
    camera_id: int,
    payload: CameraUpdate,
) -> dict:
    """Update a camera's metadata within the caller's scope."""
    camera = db.get(Camera, camera_id)
    if camera is None or not camera.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found",
        )
    if current_user.role is not UserRole.ADMIN:
        assert_department_access(current_user, camera.department_id)
        if (
            current_user.role is UserRole.CLASS_ADVISOR
            and camera.section_id is not None
        ):
            section = db.get(Section, camera.section_id)
            if section is None or not _is_assigned(current_user, db, section):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access to this camera is forbidden",
                )

    update_data = payload.model_dump(exclude_unset=True)
    if "status" in update_data and isinstance(update_data["status"], CameraStatus):
        update_data["status"] = update_data["status"].value
    if "department_id" in update_data and update_data["department_id"] is not None:
        new_dept = get_department_or_404(db, update_data["department_id"])
        ensure_department_active(new_dept)
        if current_user.role is not UserRole.ADMIN:
            assert_department_access(current_user, new_dept.id)
    if "section_id" in update_data and update_data["section_id"] is not None:
        section = db.get(Section, update_data["section_id"])
        if section is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Section not found",
            )
        assert_class_access(current_user, section, db)
    if "camera_identifier" in update_data:
        existing = db.scalar(
            select(Camera.id).where(
                Camera.camera_identifier == str(update_data["camera_identifier"]),
                Camera.id != camera_id,
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Camera identifier '{payload.camera_identifier}' already exists",
            )

    for field, value in update_data.items():
        setattr(camera, field, value)
    db.flush()
    db.refresh(camera)
    _record_audit(db, CAMERA_UPDATED, current_user, camera, "updated")
    db.commit()
    db.refresh(camera)
    return _to_read(camera)


def deactivate_camera(
    db: Session,
    current_user: User,
    camera_id: int,
) -> None:
    """Soft-delete (deactivate) a camera within the caller's scope."""
    camera = db.get(Camera, camera_id)
    if camera is None or not camera.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found",
        )
    if current_user.role is not UserRole.ADMIN:
        assert_department_access(current_user, camera.department_id)
        if (
            current_user.role is UserRole.CLASS_ADVISOR
            and camera.section_id is not None
        ):
            section = db.get(Section, camera.section_id)
            if section is None or not _is_assigned(current_user, db, section):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access to this camera is forbidden",
                )
    camera.is_active = False
    camera.status = CameraStatus.INACTIVE.value
    _record_audit(db, CAMERA_DELETED, current_user, camera, "deactivated")
    db.commit()


def _has_department_access(user: User, department_id: int | None) -> bool:
    """Admin or matching department — reuse the Stage 3 rule."""
    if user.role is UserRole.ADMIN:
        return True
    if department_id is None:
        return False
    scope = department_scope(user)
    return scope is not None and scope == department_id


def _is_assigned(current_user: User, db: Session, section: Section) -> bool:
    if current_user.role is UserRole.ADMIN:
        return True
    if current_user.role is UserRole.HOD:
        return section.department_id == current_user.department_id
    from app.services.master_data_service import assigned_section_ids

    return section.id in assigned_section_ids(db, current_user)


def _to_read(camera: Camera) -> dict:
    return {
        "id": camera.id,
        "camera_identifier": camera.camera_identifier,
        "name": camera.name,
        "location": camera.location,
        "section_id": camera.section_id,
        "department_id": camera.department_id,
        "is_active": camera.is_active,
        "status": camera.status.value if hasattr(camera.status, "value") else camera.status,
    }


def _record_audit(
    db: Session,
    action: str,
    user: User,
    camera: Camera,
    verb: str,
) -> None:
    """Append an AuditLog entry for a camera-management action."""
    entry = AuditLog(
        user_id=user.id,
        role=user.role.value if hasattr(user.role, "value") else str(user.role),
        department_id=camera.department_id,
        action=action,
        status="SUCCESS",
        detail=(
            f"camera_id={camera.id}; identifier={camera.camera_identifier}; "
            f"{verb} by {user.full_name}"
        ),
        ip_address=None,
    )
    db.add(entry)
