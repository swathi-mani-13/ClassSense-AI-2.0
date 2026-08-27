"""Student face-profile / reference-photo service (Stage 5 foundation).

NO face detection, matching or recognition happens here. This module only
safely stores a student's reference photo and its enrollment metadata so a
future AI stage can process it.

Security:
- File type is checked by extension AND magic bytes (JPEG/PNG/WEBP only).
- Size is capped by ``settings.MAX_PHOTO_UPLOAD_BYTES``.
- Filenames are fully server-generated: ``student_<db_id>_<uuid>.<ext>``.
- The client-supplied name is metadata only - NEVER a filesystem path.
- Only a safe RELATIVE path under ``MEDIA_DIR`` is stored in the database.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.face_profile import FaceEnrollmentStatus, StudentFaceProfile
from app.models.student import Student

# extension -> media type (content itself is verified via magic bytes)
ALLOWED_IMAGE_TYPES: dict[str, str] = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}

_JPEG_MAGIC = b"\xff\xd8\xff"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_WEBP_MAGIC = b"WEBP"  # at offset 8 inside a RIFF container

E_INVALID_IMAGE_TYPE = "INVALID_IMAGE_TYPE"
E_IMAGE_TOO_LARGE = "IMAGE_TOO_LARGE"
E_CORRUPT_IMAGE = "CORRUPT_OR_MISMATCHED_IMAGE"


def _detect_extension(content: bytes, declared_ext: str) -> str:
    """Return the trusted extension derived from magic bytes.

    The declared extension must agree with the actual content; anything else
    is rejected rather than guessed.
    """
    if content.startswith(_PNG_MAGIC):
        detected = "png"
    elif content.startswith(_JPEG_MAGIC):
        detected = "jpg"
    elif (
        len(content) >= 12
        and content[0:4] == b"RIFF"
        and content[8:12] == _WEBP_MAGIC
    ):
        detected = "webp"
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_code": E_INVALID_IMAGE_TYPE,
                "message": "Only JPEG, PNG or WEBP images are supported.",
            },
        )

    compatible = declared_ext == detected or {
        declared_ext,
        detected,
    } == {"jpg", "jpeg"}
    if not compatible:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_code": E_CORRUPT_IMAGE,
                "message": "File content does not match its extension.",
            },
        )
    return detected


def _faces_dir() -> Path:
    """Resolve (and create) the safe storage directory for face photos."""
    base = Path(settings.MEDIA_DIR).resolve()
    faces = (base / "faces").resolve()
    # Defence-in-depth: the directory must stay inside MEDIA_DIR.
    if faces != base / "faces":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Invalid media configuration.",
        )
    faces.mkdir(parents=True, exist_ok=True)
    return faces


def save_student_photo(
    db: Session,
    student: Student,
    file_name: str | None,
    content: bytes,
) -> StudentFaceProfile:
    """Validate + store a reference photo and upsert the face profile."""
    ext = ""
    if file_name and "." in file_name:
        ext = file_name.rsplit(".", 1)[-1].strip().lower()
    if ext not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_code": E_INVALID_IMAGE_TYPE,
                "message": "Only .jpg, .jpeg, .png or .webp images are allowed.",
            },
        )

    max_bytes = settings.MAX_PHOTO_UPLOAD_BYTES
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_code": E_IMAGE_TOO_LARGE,
                "message": f"Image exceeds the maximum size of {max_bytes} bytes.",
            },
        )

    detected_ext = _detect_extension(content, ext)

    faces_dir = _faces_dir()
    safe_name = f"student_{student.id}_{uuid.uuid4().hex}.{detected_ext}"
    target = faces_dir / safe_name

    relative_path = f"faces/{safe_name}"
    profile = db.scalar(
        select(StudentFaceProfile).where(StudentFaceProfile.student_id == student.id)
    )
    old_relative: str | None = None
    if profile is None:
        profile = StudentFaceProfile(
            student_id=student.id,
            image_path=relative_path,
            status=FaceEnrollmentStatus.PENDING,
            original_file_name=(file_name or "")[-255:] or None,
        )
        db.add(profile)
    else:
        old_relative = profile.image_path
        profile.image_path = relative_path
        profile.status = FaceEnrollmentStatus.PENDING
        profile.original_file_name = (file_name or "")[-255:] or None

    target.write_bytes(content)
    db.commit()
    db.refresh(profile)

    # Best-effort cleanup of the replaced image (only inside the faces dir).
    if old_relative:
        try:
            old_path = (Path(settings.MEDIA_DIR).resolve() / old_relative).resolve()
            if old_path.parent == faces_dir and old_path.is_file():
                old_path.unlink()
        except OSError:
            pass  # non-fatal housekeeping failure

    return profile


def get_face_profile_or_404(db: Session, student_id: int) -> StudentFaceProfile:
    """Return a student's face profile or raise 404."""
    profile = db.scalar(
        select(StudentFaceProfile).where(StudentFaceProfile.student_id == student_id)
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No face profile exists for this student.",
        )
    return profile