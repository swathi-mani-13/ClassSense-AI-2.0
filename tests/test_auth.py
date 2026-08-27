"""Comprehensive authentication, authorization and audit tests."""

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import assert_class_access
from app.models import AuditLog, Department, Section, Student, User

from tests.conftest import ADMIN_LOGIN, CA_LOGIN, HOD_LOGIN, INACTIVE_LOGIN


# --- Login ---


def test_admin_login_success(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": ADMIN_LOGIN[0], "password": ADMIN_LOGIN[1]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["role"] == "ADMIN"
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert "password" not in body
    assert "password_hash" not in body


def test_hod_login_success(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": HOD_LOGIN[0], "password": HOD_LOGIN[1]},
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "HOD"
    assert resp.json()["department_id"] is not None


def test_class_advisor_login_success(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": CA_LOGIN[0], "password": CA_LOGIN[1]},
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "CLASS_ADVISOR"


def test_login_invalid_password(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": ADMIN_LOGIN[0], "password": "wrong-password"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid credentials"


def test_login_unknown_identifier(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": "nobody@college.edu", "password": "whatever"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid credentials"


def test_login_inactive_account(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": INACTIVE_LOGIN[0], "password": INACTIVE_LOGIN[1]},
    )
    assert resp.status_code == 401


def test_employee_id_login_works(client):
    """Official staff ID is accepted as a login identifier."""
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": "THODAIML", "password": HOD_LOGIN[1]},
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "HOD"


def test_student_cannot_login(client, db_engine):
    """Students are records only and have no login credentials."""
    with Session(db_engine) as s:
        dept = s.scalar(select(Department).where(Department.code == "AI_ML"))
        s.add(
            Student(
                student_id="720725115105",
                full_name="Student Example",
                department_id=dept.id,
            )
        )
        s.commit()
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": "720725115105", "password": "studentpass"},
    )
    assert resp.status_code == 401
# --- Token / current user ---


def test_auth_me(client, admin_headers):
    resp = client.get("/api/v1/auth/me", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["email"] == ADMIN_LOGIN[0]
    assert body["role"] == "ADMIN"
    assert body["staff_id"] == "ADMIN001"
    assert body["is_active"] is True


def test_missing_token_unauthorized(client):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_invalid_token_unauthorized(client):
    resp = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.jwt"})
    assert resp.status_code == 401


# --- Department authorization ---


def test_admin_can_access_any_department(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        cse = s.scalar(select(Department).where(Department.code == "CSE"))
        aiml = s.scalar(select(Department).where(Department.code == "AI_ML"))
        cse_id, aiml_id = cse.id, aiml.id
    assert client.get(f"/api/v1/departments/{cse_id}", headers=admin_headers).status_code == 200
    assert client.get(f"/api/v1/departments/{aiml_id}", headers=admin_headers).status_code == 200
    listed = client.get("/api/v1/departments", headers=admin_headers).json()
    assert {d["code"] for d in listed["items"]} == {"AI_ML", "CSE"}


def test_hod_can_access_own_department(client, db_engine, hod_headers):
    with Session(db_engine) as s:
        aiml = s.scalar(select(Department).where(Department.code == "AI_ML"))
        aiml_id = aiml.id
    resp = client.get(f"/api/v1/departments/{aiml_id}", headers=hod_headers)
    assert resp.status_code == 200
    assert resp.json()["code"] == "AI_ML"


def test_hod_cannot_access_another_department(client, db_engine, hod_headers):
    with Session(db_engine) as s:
        cse = s.scalar(select(Department).where(Department.code == "CSE"))
        cse_id = cse.id
    resp = client.get(f"/api/v1/departments/{cse_id}", headers=hod_headers)
    assert resp.status_code == 403
    listed = client.get("/api/v1/departments", headers=hod_headers).json()
    assert {d["code"] for d in listed["items"]} == {"AI_ML"}
# --- Class Advisor class isolation ---


def test_ca_can_access_assigned_class(db_engine):
    with Session(db_engine) as s:
        ca = s.scalar(select(User).where(User.email == CA_LOGIN[0]))
        assigned = s.scalar(select(Section).where(Section.name == "2nd Year AI & ML A"))
        assert_class_access(ca, assigned, s)  # must not raise


def test_ca_cannot_access_unassigned_class(db_engine):
    with Session(db_engine) as s:
        ca = s.scalar(select(User).where(User.email == CA_LOGIN[0]))
        unassigned = s.scalar(select(Section).where(Section.name == "2nd Year AI & ML B"))
        with pytest.raises(HTTPException) as exc:
            assert_class_access(ca, unassigned, s)
        assert exc.value.status_code == 403


def test_ca_cannot_access_another_department_class(db_engine):
    with Session(db_engine) as s:
        ca = s.scalar(select(User).where(User.email == CA_LOGIN[0]))
        other = s.scalar(select(Section).where(Section.name == "1st Year CSE A"))
        with pytest.raises(HTTPException) as exc:
            assert_class_access(ca, other, s)
        assert exc.value.status_code == 403


def test_hod_can_access_any_own_department_class(db_engine):
    with Session(db_engine) as s:
        hod = s.scalar(select(User).where(User.email == HOD_LOGIN[0]))
        section = s.scalar(select(Section).where(Section.name == "2nd Year AI & ML B"))
        assert_class_access(hod, section, s)  # HOD: any class in own department


def test_hod_cannot_access_other_department_class(db_engine):
    with Session(db_engine) as s:
        hod = s.scalar(select(User).where(User.email == HOD_LOGIN[0]))
        other = s.scalar(select(Section).where(Section.name == "1st Year CSE A"))
        with pytest.raises(HTTPException) as exc:
            assert_class_access(hod, other, s)
        assert exc.value.status_code == 403


# --- Audit + logout ---


def test_login_audit_event_created(client, db_engine):
    client.post(
        "/api/v1/auth/login",
        json={"identifier": ADMIN_LOGIN[0], "password": ADMIN_LOGIN[1]},
    )
    with Session(db_engine) as s:
        events = list(
            s.scalars(select(AuditLog).where(AuditLog.action == "LOGIN_SUCCESS"))
        )
    assert len(events) == 1
    assert events[0].role == "ADMIN"
    assert events[0].status == "SUCCESS"


def test_failed_login_audit_event_created(client, db_engine):
    client.post(
        "/api/v1/auth/login",
        json={"identifier": "ghost@college.edu", "password": "bad"},
    )
    with Session(db_engine) as s:
        events = list(
            s.scalars(select(AuditLog).where(AuditLog.action == "LOGIN_FAILURE"))
        )
    assert len(events) == 1
    assert events[0].status == "FAILURE"


def test_logout_behavior(client, admin_headers):
    resp = client.post("/api/v1/auth/logout", headers=admin_headers)
    assert resp.status_code == 200
    assert "stateless" in resp.json()["message"]
    # Documented behavior: the JWT remains valid (no fake server-side revocation).
    me = client.get("/api/v1/auth/me", headers=admin_headers)
    assert me.status_code == 200