"""Face Recognition Service (Stage 10 backend).

Provides local face representation extraction and similarity matching against
enrolled student reference photos stored in the database/media repository.
Uses OpenCV normalized feature vector and histogram correlation comparison.
Zero paid/cloud dependencies.
"""

from __future__ import annotations

from pathlib import Path
import cv2
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.face_profile import FaceEnrollmentStatus, StudentFaceProfile
from app.models.student import Student


def _extract_face_features(crop: np.ndarray) -> np.ndarray | None:
    """Extract a normalized 128-dim feature vector from a face crop."""
    if crop is None or crop.size == 0:
        return None

    try:
        if len(crop.shape) == 3:
            gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        else:
            gray = crop

        # Resize to fixed standard 64x64 face crop
        resized = cv2.resize(gray, (64, 64))
        equalized = cv2.equalizeHist(resized)

        # Compute normalized histogram across 64 intensity bins
        hist = cv2.calcHist([equalized], [0], None, [64], [0, 256])
        cv2.normalize(hist, hist, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)

        # Also extract downsampled spatial feature vector (64 values)
        spatial = cv2.resize(equalized, (8, 8)).flatten().astype(np.float32)
        spatial = spatial / (np.linalg.norm(spatial) + 1e-6)

        # Combine histogram and spatial features into 128-dimensional vector
        vec = np.hstack([hist.flatten(), spatial])
        return vec
    except Exception:
        return None


def calculate_face_similarity(crop1: np.ndarray, crop2: np.ndarray) -> float:
    """Calculate similarity percentage (0.0 to 100.0) between two face crops."""
    v1 = _extract_face_features(crop1)
    v2 = _extract_face_features(crop2)
    if v1 is None or v2 is None:
        return 0.0

    try:
        # Cosine similarity between feature vectors
        dot = np.dot(v1, v2)
        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)
        if norm1 <= 0 or norm2 <= 0:
            return 0.0

        cos_sim = dot / (norm1 * norm2)
        # Scale cosine similarity (-1..1) to 0..100 percentage score
        score = max(0.0, min(100.0, float((cos_sim + 1.0) / 2.0 * 100.0)))
        return round(score, 2)
    except Exception:
        return 0.0


def recognize_face_crop(
    db: Session,
    face_crop: np.ndarray,
    department_id: int | None = None,
    section_id: int | None = None,
    threshold: float | None = None,
) -> dict:
    """Match a detected face crop against enrolled students.

    Returns:
        {
            "status": "RECOGNIZED" | "UNKNOWN",
            "student_id": int | None,
            "student_code": str | None,
            "student_name": str | None,
            "confidence": float (0.0 to 100.0),
            "department_id": int | None,
            "section_id": int | None,
        }
    """
    effective_threshold = threshold if threshold is not None else settings.FACE_RECOGNITION_THRESHOLD

    if face_crop is None or face_crop.size == 0:
        return {
            "status": "UNKNOWN",
            "student_id": None,
            "student_code": None,
            "student_name": None,
            "confidence": 0.0,
            "department_id": None,
            "section_id": None,
        }

    # Query active enrolled student profiles
    stmt = (
        select(StudentFaceProfile, Student)
        .join(Student, Student.id == StudentFaceProfile.student_id)
        .where(
            Student.is_active.is_(True),
            StudentFaceProfile.status.in_([FaceEnrollmentStatus.ENROLLED, FaceEnrollmentStatus.PENDING]),
        )
    )

    if department_id is not None:
        stmt = stmt.where(Student.department_id == department_id)
    if section_id is not None:
        stmt = stmt.where(Student.section_id == section_id)

    records = db.execute(stmt).all()

    best_match_student: Student | None = None
    best_score: float = 0.0
    media_base = Path(settings.MEDIA_DIR).resolve()

    for profile, student in records:
        if not profile.image_path:
            continue

        ref_file = (media_base / profile.image_path).resolve()
        if not ref_file.is_file():
            continue

        ref_img = cv2.imread(str(ref_file))
        if ref_img is None or ref_img.size == 0:
            continue

        sim = calculate_face_similarity(face_crop, ref_img)
        if sim > best_score:
            best_score = sim
            best_match_student = student

    if best_match_student and best_score >= effective_threshold:
        return {
            "status": "RECOGNIZED",
            "student_id": best_match_student.id,
            "student_code": best_match_student.student_id,
            "student_name": best_match_student.full_name,
            "confidence": best_score,
            "department_id": best_match_student.department_id,
            "section_id": best_match_student.section_id,
        }

    return {
        "status": "UNKNOWN",
        "student_id": None,
        "student_code": None,
        "student_name": None,
        "confidence": best_score,
        "department_id": department_id,
        "section_id": section_id,
    }
