"""Stage 6 tests: recognition-event integration layer."""

from __future__ import annotations

from app.core.security import create_access_token
from app.models import AuditLog, RecognitionEvent, Student, User
from sqlalchemy import select
from sqlalchemy.orm import Session

DEPT_AIML = 1
DEPT_CSE = 2
SECTION_AIML_A = 1
SECTION_AIML_B = 2
SECTION_CSE_A = 3
def _create_student(
    client,
    admin_headers,
    student_id: str,
    department_id: int,
    section_id: int | None,
) -> int:
    resp = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "student_id": student_id,
            "full_name": f"Student {student_id}",
            "department_id": department_id,
            "section_id": section_id,
            "academic_year_id": 1,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _post_event(client, headers, payload: dict):
    return client.post("/api/v1/recognition/events", headers=headers, json=payload)


def _event_count(db_engine) -> int:
    with Session(db_engine) as db:
        return len(list(db.scalars(select(RecognitionEvent))))


def _audit_actions(db_engine) -> list[str]:
    with Session(db_engine) as db:
        return list(db.scalars(select(AuditLog.action).order_by(AuditLog.id)))


def test_valid_recognition_event(client, admin_headers, db_engine):
    _create_student(client, admin_headers, "720725115301", DEPT_AIML, SECTION_AIML_A)
    resp = _post_event(
        client,
        admin_headers,
        {
            "student_id": "720725115301",
            "confidence": 96.4,
            "camera_id": "CAM-01",
            "section_id": SECTION_AIML_A,
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "RECOGNIZED"
    assert body["student_id"] == "720725115301"
    assert body["student_name"] == "Student 720725115301"
    assert body["confidence"] == 96.4
    assert body["department_id"] == DEPT_AIML
    assert body["section_id"] == SECTION_AIML_A
    assert body["duplicate"] is False


def test_low_confidence_event(client, admin_headers):
    _create_student(client, admin_headers, "720725115302", DEPT_AIML, SECTION_AIML_A)
    resp = _post_event(
        client,
        admin_headers,
        {"student_id": "720725115302", "confidence": 54.0, "camera_id": "CAM-01"},
    )
    assert resp.status_code == 201
    assert resp.json()["status"] == "LOW_CONFIDENCE"


def test_admin_college_wide_access(client, admin_headers):
    _create_student(client, admin_headers, "720725104301", DEPT_CSE, SECTION_CSE_A)
    resp = _post_event(
        client,
        admin_headers,
        {"student_id": "720725104301", "confidence": 99.9, "section_id": SECTION_CSE_A},
    )
    assert resp.status_code == 201
    assert resp.json()["department_id"] == DEPT_CSE
def test_unknown_student_id(client, admin_headers):
    resp = _post_event(
        client, admin_headers, {"student_id": "999999999999", "confidence": 95.0}
    )
    assert resp.status_code == 404


def test_invalid_confidence_high(client, admin_headers):
    resp = _post_event(client, admin_headers, {"confidence": 150.0})
    assert resp.status_code == 422


def test_invalid_confidence_low(client, admin_headers):
    resp = _post_event(client, admin_headers, {"confidence": -3.0})
    assert resp.status_code == 422


def test_unknown_face(client, admin_headers, db_engine):
    before = _event_count(db_engine)
    resp = _post_event(
        client,
        admin_headers,
        {"student_id": None, "confidence": 41.2, "camera_id": "CAM-LOBBY"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "UNKNOWN"
    assert body["student_id"] is None
    assert body["student_name"] is None
    assert _event_count(db_engine) == before + 1
    with Session(db_engine) as db:
        assert db.scalar(select(Student).where(Student.student_id.is_(None))) is None


def test_missing_authentication(client):
    resp = _post_event(client, {}, {"confidence": 95.0})
    assert resp.status_code in (401, 403)


def test_invalid_token(client):
    resp = _post_event(
        client,
        {"Authorization": "Bearer not-a-valid-token"},
        {"confidence": 95.0},
    )
    assert resp.status_code in (401, 403)


def test_inactive_user_rejected(client, db_engine):
    with Session(db_engine) as db:
        inactive = db.scalar(select(User).where(User.is_active.is_(False)))
        assert inactive is not None
        token = create_access_token(inactive.id, inactive.role.value, inactive.department_id)
    headers = {"Authorization": f"Bearer {token}"}
    resp = _post_event(client, headers, {"confidence": 95.0})
    assert resp.status_code == 403
def test_hod_own_department(client, admin_headers, hod_headers):
    _create_student(client, admin_headers, "720725115303", DEPT_AIML, SECTION_AIML_B)
    resp = _post_event(
        client,
        hod_headers,
        {"student_id": "720725115303", "confidence": 91.0, "section_id": SECTION_AIML_B},
    )
    assert resp.status_code == 201
    assert resp.json()["department_id"] == DEPT_AIML


def test_hod_cross_department_rejected(client, admin_headers, hod_headers):
    _create_student(client, admin_headers, "720725104302", DEPT_CSE, SECTION_CSE_A)
    resp = _post_event(
        client,
        hod_headers,
        {"student_id": "720725104302", "confidence": 95.0, "section_id": SECTION_CSE_A},
    )
    assert resp.status_code == 403


def test_ca_assigned_section(client, admin_headers, ca_headers):
    _create_student(client, admin_headers, "720725115306", DEPT_AIML, SECTION_AIML_A)
    resp = _post_event(
        client,
        ca_headers,
        {"student_id": "720725115306", "confidence": 93.0, "section_id": SECTION_AIML_A},
    )
    assert resp.status_code == 201


def test_ca_unassigned_section_rejected(client, admin_headers, ca_headers):
    _create_student(client, admin_headers, "720725115307", DEPT_AIML, SECTION_AIML_B)
    resp = _post_event(
        client,
        ca_headers,
        {"student_id": "720725115307", "confidence": 93.0, "section_id": SECTION_AIML_B},
    )
    assert resp.status_code == 403


def test_section_context_mismatch(client, admin_headers):
    _create_student(client, admin_headers, "720725115308", DEPT_AIML, SECTION_AIML_A)
    resp = _post_event(
        client,
        admin_headers,
        {"student_id": "720725115308", "confidence": 95.0, "section_id": SECTION_AIML_B},
    )
    assert resp.status_code == 409
def test_audit_event_created(client, admin_headers, db_engine):
    _create_student(client, admin_headers, "720725115309", DEPT_AIML, SECTION_AIML_A)
    resp = _post_event(
        client,
        admin_headers,
        {"student_id": "720725115309", "confidence": 97.0, "camera_id": "CAM-07"},
    )
    assert resp.status_code == 201
    actions = _audit_actions(db_engine)
    assert "RECOGNITION_ACCEPTED" in actions
    with Session(db_engine) as db:
        audit = db.scalar(
            select(AuditLog).where(AuditLog.action == "RECOGNITION_ACCEPTED")
        )
        assert audit is not None
        assert "720725115309" in audit.detail
        assert "97.0" in audit.detail


def test_rejected_student_audit(client, admin_headers, db_engine):
    resp = _post_event(client, admin_headers, {"student_id": "nope", "confidence": 90.0})
    assert resp.status_code == 404
    assert "RECOGNITION_REJECTED" in _audit_actions(db_engine)


def test_recognition_event_persisted(client, admin_headers, db_engine):
    _create_student(client, admin_headers, "720725115310", DEPT_AIML, SECTION_AIML_A)
    resp = _post_event(
        client,
        admin_headers,
        {"student_id": "720725115310", "confidence": 98.5, "camera_id": "CAM-08"},
    )
    assert resp.status_code == 201
    with Session(db_engine) as db:
        event = db.scalar(select(RecognitionEvent).order_by(RecognitionEvent.id.desc()))
        assert event is not None
        assert event.student_id == "720725115310"
        assert event.confidence == 98.5
        assert event.camera_id == "CAM-08"
        assert event.status == "RECOGNIZED"


def test_duplicate_indicator_on_second_event(client, admin_headers):
    _create_student(client, admin_headers, "720725115311", DEPT_AIML, SECTION_AIML_A)
    first = _post_event(
        client,
        admin_headers,
        {"student_id": "720725115311", "confidence": 96.0},
    )
    assert first.status_code == 201
    assert first.json()["duplicate"] is False
    second = _post_event(
        client,
        admin_headers,
        {"student_id": "720725115311", "confidence": 97.0},
    )
    assert second.status_code == 201
    assert second.json()["duplicate"] is True


def test_history_list_scoped(client, admin_headers, hod_headers):
    _create_student(client, admin_headers, "720725115312", DEPT_AIML, SECTION_AIML_A)
    ok = _post_event(
        client,
        admin_headers,
        {"student_id": "720725115312", "confidence": 96.0},
    )
    assert ok.status_code == 201
    listed = client.get("/api/v1/recognition/events", headers=admin_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1
    hod_listed = client.get("/api/v1/recognition/events", headers=hod_headers)
    assert hod_listed.status_code == 200
    assert hod_listed.json()["total"] >= 1