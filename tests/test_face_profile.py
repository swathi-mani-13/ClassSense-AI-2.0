"""Stage 5 tests: student face-profile / reference-photo foundation.

NO face recognition is exercised here - only secure photo storage and
authorization. Temporary media is written under pytest ``tmp_path``.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Student, StudentFaceProfile
from app.models.face_profile import FaceEnrollmentStatus


# Minimal valid magic-byte payloads (not real images; enough for type checks).
_MINI_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64 + b"\xff\xd9"
_MINI_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
_MINI_WEBP = b"RIFF" + (80).to_bytes(4, "little") + b"WEBP" + b"\x00" * 64
_MINI_GIF = b"GIF89a" + b"\x00" * 32  # rejected type


def _create_student(client, admin_headers, student_id: str = "720725115901") -> int:
    resp = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "student_id": student_id,
            "full_name": "Photo Student",
            "department_id": 1,
            "section_id": 1,
            "academic_year_id": 1,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _upload(client, headers, student_db_id: int, content: bytes, filename: str):
    return client.post(
        f"/api/v1/students/{student_db_id}/face-profile",
        headers=headers,
        files={"file": (filename, content, "application/octet-stream")},
    )


def test_student_photo_upload(client, admin_headers, tmp_path, monkeypatch):
    media = tmp_path / "media"
    monkeypatch.setattr(settings, "MEDIA_DIR", str(media))

    sid = _create_student(client, admin_headers, "720725115901")
    resp = _upload(client, admin_headers, sid, _MINI_JPEG, "photo.jpg")
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["student_id"] == sid
    assert body["status"] == FaceEnrollmentStatus.PENDING.value
    assert body["image_path"].startswith("faces/student_")
    assert body["image_path"].endswith(".jpg")
    assert not Path(body["image_path"]).is_absolute()


def test_invalid_image_type_rejected(client, admin_headers, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_DIR", str(tmp_path / "media"))
    sid = _create_student(client, admin_headers, "701725115902")
    resp = _upload(client, admin_headers, sid, _MINI_GIF, "photo.gif")
    assert resp.status_code == 400
    assert resp.json()["detail"]["error_code"] == "INVALID_IMAGE_TYPE"


def test_extension_content_mismatch_rejected(client, admin_headers, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_DIR", str(tmp_path / "media"))
    sid = _create_student(client, admin_headers, "701725115903")
    resp = _upload(client, admin_headers, sid, _MINI_JPEG, "photo.png")
    assert resp.status_code == 400
    assert resp.json()["detail"]["error_code"] == "CORRUPT_OR_MISMATCHED_IMAGE"


def test_oversized_image_rejected(client, admin_headers, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setattr(settings, "MAX_PHOTO_UPLOAD_BYTES", 100)
    sid = _create_student(client, admin_headers, "701725115904")
    big = _MINI_JPEG + b"\x00" * 200
    resp = _upload(client, admin_headers, sid, big, "big.jpg")
    assert resp.status_code == 400
    assert resp.json()["detail"]["error_code"] == "IMAGE_TOO_LARGE"


def test_face_profile_created_and_readable(
    client, admin_headers, tmp_path, monkeypatch, db_engine
):
    monkeypatch.setattr(settings, "MEDIA_DIR", str(tmp_path / "media"))
    sid = _create_student(client, admin_headers, "720725115905")
    upload = _upload(client, admin_headers, sid, _MINI_PNG, "face.png")
    assert upload.status_code == 201

    read = client.get(f"/api/v1/students/{sid}/face-profile", headers=admin_headers)
    assert read.status_code == 200
    body = read.json()
    assert body["student_id"] == sid
    assert body["status"] == "PENDING"
    assert body["image_path"].endswith(".png")

    with Session(db_engine) as db:
        profile = db.scalar(
            select(StudentFaceProfile).where(StudentFaceProfile.student_id == sid)
        )
        assert profile is not None
        assert profile.status is FaceEnrollmentStatus.PENDING


def test_face_profile_png_and_webp(client, admin_headers, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_DIR", str(tmp_path / "media"))
    sid = _create_student(client, admin_headers, "701725115906")
    r1 = _upload(client, admin_headers, sid, _MINI_PNG, "a.png")
    assert r1.status_code == 201
    r2 = _upload(client, admin_headers, sid, _MINI_WEBP, "b.webp")
    assert r2.status_code == 201
    assert r2.json()["image_path"].endswith(".webp")


def test_hod_can_upload_own_department_photo(
    client, admin_headers, hod_headers, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "MEDIA_DIR", str(tmp_path / "media"))
    sid = _create_student(client, admin_headers, "701725115907")
    resp = _upload(client, hod_headers, sid, _MINI_JPEG, "hod.jpg")
    assert resp.status_code == 201


def test_ca_can_upload_assigned_section_photo(
    client, admin_headers, ca_headers, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "MEDIA_DIR", str(tmp_path / "media"))
    sid = _create_student(client, admin_headers, "701725115908")
    resp = _upload(client, ca_headers, sid, _MINI_JPEG, "ca.jpg")
    assert resp.status_code == 201


def test_ca_cannot_upload_unassigned_section_photo(
    client, admin_headers, ca_headers, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "MEDIA_DIR", str(tmp_path / "media"))
    resp = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "student_id": "701725115909",
            "full_name": "Section B Student",
            "department_id": 1,
            "section_id": 2,
            "academic_year_id": 1,
        },
    )
    assert resp.status_code == 201
    sid = resp.json()["id"]
    upload = _upload(client, ca_headers, sid, _MINI_JPEG, "ca_b.jpg")
    assert upload.status_code == 403


def test_filename_not_trusted_as_path(client, admin_headers, tmp_path, monkeypatch):
    media = tmp_path / "media"
    monkeypatch.setattr(settings, "MEDIA_DIR", str(media))
    sid = _create_student(client, admin_headers, "701725115910")
    evil_name = "../../../etc/passwd.jpg"
    resp = _upload(client, admin_headers, sid, _MINI_JPEG, evil_name)
    assert resp.status_code == 201
    path = resp.json()["image_path"]
    assert ".." not in path
    assert path.startswith("faces/student_")
    assert (media / path).is_file()


def test_missing_face_profile_returns_404(client, admin_headers):
    sid = _create_student(client, admin_headers, "701725115911")
    resp = client.get(f"/api/v1/students/{sid}/face-profile", headers=admin_headers)
    assert resp.status_code == 404