"""Pytest fixtures for the attendance test suite.

All tests run against an isolated in-memory SQLite database so the real
development database file is never touched. A fixed set of departments,
sections and login accounts (ADMIN / HOD / CLASS_ADVISOR) is seeded for
every test, along with an ``auth`` helper that returns Bearer headers.
"""

import os
from datetime import date

# Deterministic JWT settings before the app module is imported.
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-pytest")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (register all models on Base.metadata)
from app.core.security import hash_password
from app.database import Base, get_db
from app.main import app
from app.models import (
    AcademicYear,
    Department,
    Section,
    SectionAdvisorAssignment,
    Staff,
    User,
    UserRole,
)

# --- Development test credentials (hashed once, reused across fixtures) ---
ADMIN_LOGIN = ("admin@college.edu", "adminpass123")
HOD_LOGIN = ("hod.aiml@college.edu", "hodpass123")
CA_LOGIN = ("ca.aiml@college.edu", "capass123")
INACTIVE_LOGIN = ("inactive.aiml@college.edu", "inactivepass123")

ADMIN_HASH = hash_password(ADMIN_LOGIN[1])
HOD_HASH = hash_password(HOD_LOGIN[1])
CA_HASH = hash_password(CA_LOGIN[1])
INACTIVE_HASH = hash_password(INACTIVE_LOGIN[1])


def _seed(db: Session) -> None:
    aiml = Department(name="Artificial Intelligence & ML", code="AI_ML")
    cse = Department(name="Computer Science & Engineering", code="CSE")
    db.add_all([aiml, cse])
    db.commit()
    db.refresh(aiml)
    db.refresh(cse)

    year = AcademicYear(name="2026-2027", start_date=date(2026, 6, 1), end_date=date(2027, 5, 31))
    db.add(year)
    db.commit()
    db.refresh(year)

    sec_aiml_a = Section(name="2nd Year AI & ML A", year_level=2, department_id=aiml.id, academic_year_id=year.id)
    sec_aiml_b = Section(name="2nd Year AI & ML B", year_level=2, department_id=aiml.id, academic_year_id=year.id)
    sec_cse_a = Section(name="1st Year CSE A", year_level=1, department_id=cse.id, academic_year_id=year.id)
    db.add_all([sec_aiml_a, sec_aiml_b, sec_cse_a])
    db.commit()
    db.refresh(sec_aiml_a)
    db.refresh(sec_aiml_b)
    db.refresh(sec_cse_a)

    admin = User(
        employee_id="ADMIN001",
        email=ADMIN_LOGIN[0],
        full_name="College Administrator",
        password_hash=ADMIN_HASH,
        role=UserRole.ADMIN,
        department_id=None,
    )
    hod = User(
        employee_id="HODAIML01",
        email=HOD_LOGIN[0],
        full_name="HOD AI & ML",
        password_hash=HOD_HASH,
        role=UserRole.HOD,
        department_id=aiml.id,
    )
    ca = User(
        employee_id="T23CA01",
        email=CA_LOGIN[0],
        full_name="Class Advisor AI & ML",
        password_hash=CA_HASH,
        role=UserRole.CLASS_ADVISOR,
        department_id=aiml.id,
    )
    inactive = User(
        employee_id="INACTIVE01",
        email=INACTIVE_LOGIN[0],
        full_name="Inactive HOD",
        password_hash=INACTIVE_HASH,
        role=UserRole.HOD,
        department_id=aiml.id,
        is_active=False,
    )
    db.add_all([admin, hod, ca, inactive])
    db.commit()
    db.refresh(admin)
    db.refresh(hod)
    db.refresh(ca)
    db.refresh(inactive)

    db.add_all(
        [
            Staff(user_id=hod.id, staff_id="THODAIML", department_id=aiml.id, designation="Head of Department"),
            Staff(user_id=ca.id, staff_id="T23CA01", department_id=aiml.id),
        ]
    )
    db.add(
        SectionAdvisorAssignment(
            user_id=ca.id,
            section_id=sec_aiml_a.id,
            department_id=aiml.id,
            assignment_label="Class Advisor 2nd Year A",
        )
    )
    db.commit()


@pytest.fixture()
def db_engine():
    """Create and tear down all tables on a fresh in-memory SQLite engine."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        _seed(session)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture()
def client(db_engine):
    """FastAPI TestClient wired to the in-memory testing database."""
    testing_session_local = sessionmaker(
        bind=db_engine, autocommit=False, autoflush=False
    )

    def override_get_db():
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def auth(client):
    """Return a function that logs in and returns Bearer headers."""

    def _auth(identifier: str, password: str) -> dict[str, str]:
        resp = client.post(
            "/api/v1/auth/login",
            json={"identifier": identifier, "password": password},
        )
        assert resp.status_code == 200, resp.text
        token = resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _auth


@pytest.fixture()
def admin_headers(auth):
    return auth(*ADMIN_LOGIN)


@pytest.fixture()
def hod_headers(auth):
    return auth(*HOD_LOGIN)


@pytest.fixture()
def ca_headers(auth):
    return auth(*CA_LOGIN)