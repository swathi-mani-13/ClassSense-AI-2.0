"""Stage 4 master-data CRUD, authorization, isolation and validation tests."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AcademicYear,
    Classroom,
    Department,
    HodAssignment,
    Section,
    SectionAdvisorAssignment,
    Staff,
    Student,
    Subject,
    User,
    UserRole,
)

from tests.conftest import ADMIN_LOGIN, CA_LOGIN, HOD_LOGIN, INACTIVE_LOGIN


def _dept_id(db, code):
    return db.scalar(select(Department.id).where(Department.code == code))


def _section_id(db, name):
    return db.scalar(select(Section.id).where(Section.name == name))


# --- Departments ---


def test_department_admin_create_update(client, admin_headers):
    created = client.post(
        "/api/v1/departments",
        headers=admin_headers,
        json={"name": "Mechanical Engineering", "code": "ME", "description": "Mech dept"},
    )
    assert created.status_code == 201
    dept_id = created.json()["id"]
    updated = client.patch(
        f"/api/v1/departments/{dept_id}",
        headers=admin_headers,
        json={"description": "Updated description"},
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "Updated description"


def test_department_admin_duplicate_code_conflict(client, admin_headers):
    payload = {"name": "Dup Dept", "code": "DUP"}
    assert client.post("/api/v1/departments", headers=admin_headers, json=payload).status_code == 201
    assert client.post("/api/v1/departments", headers=admin_headers, json=payload).status_code == 409


def test_department_hod_cross_department_blocked(client, db_engine, hod_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
        cse_id = _dept_id(s, "CSE")
    assert client.get(f"/api/v1/departments/{aiml_id}", headers=hod_headers).status_code == 200
    assert client.get(f"/api/v1/departments/{cse_id}", headers=hod_headers).status_code == 403


# --- Academic Years ---


def test_academic_year_admin_create(client, admin_headers):
    resp = client.post(
        "/api/v1/academic-years",
        headers=admin_headers,
        json={"name": "2027-2028", "start_date": "2027-06-01", "end_date": "2028-05-31", "is_current": True},
    )
    assert resp.status_code == 201
    assert resp.json()["is_current"] is True


def test_academic_year_duplicate_name_conflict(client, admin_headers):
    payload = {"name": "2026-2027", "start_date": "2026-06-01", "end_date": "2027-05-31"}
    assert client.post("/api/v1/academic-years", headers=admin_headers, json=payload).status_code == 409


def test_academic_year_only_one_current(client, admin_headers):
    client.post(
        "/api/v1/academic-years",
        headers=admin_headers,
        json={"name": "2025-2026", "start_date": "2025-06-01", "end_date": "2026-05-31", "is_current": True},
    )
    client.post(
        "/api/v1/academic-years",
        headers=admin_headers,
        json={"name": "2027-2028", "start_date": "2027-06-01", "end_date": "2028-05-31", "is_current": True},
    )
    items = client.get("/api/v1/academic-years", headers=admin_headers).json()["items"]
    current = [i for i in items if i["is_current"]]
    assert len(current) == 1
    assert current[0]["name"] == "2027-2028"


def test_academic_year_admin_only(client, hod_headers):
    resp = client.post(
        "/api/v1/academic-years",
        headers=hod_headers,
        json={"name": "2028-2029", "start_date": "2028-06-01", "end_date": "2029-05-31"},
    )
    assert resp.status_code == 403
# --- Sections ---


def test_section_admin_create(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
        year_id = s.scalar(select(AcademicYear.id).where(AcademicYear.name == "2026-2027"))
    resp = client.post(
        "/api/v1/sections",
        headers=admin_headers,
        json={"name": "3rd Year AI & ML A", "year_level": 3, "department_id": aiml_id, "academic_year_id": year_id},
    )
    assert resp.status_code == 201
    assert resp.json()["name"] == "3rd Year AI & ML A"


def test_section_duplicate_prevented(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
        year_id = s.scalar(select(AcademicYear.id).where(AcademicYear.name == "2026-2027"))
    payload = {"name": "2nd Year AI & ML A", "year_level": 2, "department_id": aiml_id, "academic_year_id": year_id}
    assert client.post("/api/v1/sections", headers=admin_headers, json=payload).status_code == 409


def test_section_hod_department_isolation(client, db_engine, hod_headers):
    with Session(db_engine) as s:
        aiml_sec = _section_id(s, "2nd Year AI & ML A")
        cse_sec = _section_id(s, "1st Year CSE A")
    assert client.get(f"/api/v1/sections/{aiml_sec}", headers=hod_headers).status_code == 200
    assert client.get(f"/api/v1/sections/{cse_sec}", headers=hod_headers).status_code == 403
    items = client.get("/api/v1/sections", headers=hod_headers).json()["items"]
    names = {i["name"] for i in items}
    assert "1st Year CSE A" not in names


def test_section_ca_only_assigned(client, db_engine, ca_headers):
    with Session(db_engine) as s:
        assigned = _section_id(s, "2nd Year AI & ML A")
        unassigned = _section_id(s, "2nd Year AI & ML B")
    assert client.get(f"/api/v1/sections/{assigned}", headers=ca_headers).status_code == 200
    assert client.get(f"/api/v1/sections/{unassigned}", headers=ca_headers).status_code == 403


# --- Students ---


def test_student_admin_crud(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
    created = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={"student_id": "720725115105", "full_name": "Student One", "department_id": aiml_id},
    )
    assert created.status_code == 201
    student_id = created.json()["id"]
    assert created.json()["student_id"] == "720725115105"

    fetched = client.get(f"/api/v1/students/{student_id}", headers=admin_headers)
    assert fetched.status_code == 200
    assert fetched.json()["full_name"] == "Student One"

    updated = client.patch(
        f"/api/v1/students/{student_id}",
        headers=admin_headers,
        json={"full_name": "Student One Updated"},
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Student One Updated"


def test_student_duplicate_id_conflict(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
    payload = {"student_id": "720725115105", "full_name": "Student X", "department_id": aiml_id}
    assert client.post("/api/v1/students", headers=admin_headers, json=payload).status_code == 201
    assert client.post("/api/v1/students", headers=admin_headers, json=payload).status_code == 409


def test_student_no_login(client, db_engine):
    # Students are records only; no credential/login exists for them.
    with Session(db_engine) as s:
        dept = s.scalar(select(Department).where(Department.code == "AI_ML"))
        s.add(Student(student_id="STU001", full_name="No Login", department_id=dept.id))
        s.commit()
    resp = client.post("/api/v1/auth/login", json={"identifier": "STU001", "password": "whatever"})
    assert resp.status_code == 401


def test_student_hod_isolation(client, db_engine, admin_headers, hod_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
        cse_id = _dept_id(s, "CSE")
    stu = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={"student_id": "AIMLSTU01", "full_name": "AIML Student", "department_id": aiml_id},
    ).json()
    other = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={"student_id": "CSESTU01", "full_name": "CSE Student", "department_id": cse_id},
    ).json()
    assert client.get(f"/api/v1/students/{stu['id']}", headers=hod_headers).status_code == 200
    assert client.get(f"/api/v1/students/{other['id']}", headers=hod_headers).status_code == 403
def test_student_ca_assigned_vs_unassigned(client, db_engine, admin_headers, ca_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
        assigned_sec = _section_id(s, "2nd Year AI & ML A")
        unassigned_sec = _section_id(s, "2nd Year AI & ML B")
    assigned = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={"student_id": "CAASSIGN1", "full_name": "Assigned", "department_id": aiml_id, "section_id": assigned_sec},
    ).json()
    unassigned = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={"student_id": "CAUNASSIGN1", "full_name": "Unassigned", "department_id": aiml_id, "section_id": unassigned_sec},
    ).json()
    assert client.get(f"/api/v1/students/{assigned['id']}", headers=ca_headers).status_code == 200
    assert client.get(f"/api/v1/students/{unassigned['id']}", headers=ca_headers).status_code == 403


def test_student_response_has_no_auth_fields(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
    body = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={"student_id": "SEC001", "full_name": "Secure", "department_id": aiml_id},
    ).json()
    for forbidden in ("password", "password_hash", "role", "last_login_at"):
        assert forbidden not in body, f"student response leaked {forbidden}"


# --- Staff ---


def test_staff_admin_crud(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
    created = client.post(
        "/api/v1/staff",
        headers=admin_headers,
        json={"staff_id": "T23CH101", "name": "Faculty One", "department_id": aiml_id, "designation": "Assistant Professor"},
    )
    assert created.status_code == 201
    assert created.json()["staff_id"] == "T23CH101"
    staff_id = created.json()["id"]
    updated = client.patch(
        f"/api/v1/staff/{staff_id}",
        headers=admin_headers,
        json={"designation": "Associate Professor"},
    )
    assert updated.status_code == 200
    assert updated.json()["designation"] == "Associate Professor"


def test_staff_duplicate_id_conflict(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
    payload = {"staff_id": "T23CH999", "name": "Faculty D", "department_id": aiml_id}
    assert client.post("/api/v1/staff", headers=admin_headers, json=payload).status_code == 201
    assert client.post("/api/v1/staff", headers=admin_headers, json=payload).status_code == 409


def test_staff_hod_isolation(client, db_engine, admin_headers, hod_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
        cse_id = _dept_id(s, "CSE")
    aiml_staff = client.post(
        "/api/v1/staff", headers=admin_headers,
        json={"staff_id": "AIMLS1", "name": "AIML Staff", "department_id": aiml_id},
    ).json()
    cse_staff = client.post(
        "/api/v1/staff", headers=admin_headers,
        json={"staff_id": "CSES1", "name": "CSE Staff", "department_id": cse_id},
    ).json()
    assert client.get(f"/api/v1/staff/{aiml_staff['id']}", headers=hod_headers).status_code == 200
    assert client.get(f"/api/v1/staff/{cse_staff['id']}", headers=hod_headers).status_code == 403


# --- Subjects ---


def test_subject_admin_crud(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
    created = client.post(
        "/api/v1/subjects",
        headers=admin_headers,
        json={"code": "ML301", "name": "Machine Learning", "department_id": aiml_id, "credits": 4},
    )
    assert created.status_code == 201
    assert created.json()["code"] == "ML301"


def test_subject_hod_isolation(client, db_engine, admin_headers, hod_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
        cse_id = _dept_id(s, "CSE")
    ml = client.post(
        "/api/v1/subjects", headers=admin_headers, json={"code": "ML101", "name": "ML Intro", "department_id": aiml_id},
    ).json()
    os = client.post(
        "/api/v1/subjects", headers=admin_headers, json={"code": "OS101", "name": "OS", "department_id": cse_id},
    ).json()
    assert client.get(f"/api/v1/subjects/{ml['id']}", headers=hod_headers).status_code == 200
    assert client.get(f"/api/v1/subjects/{os['id']}", headers=hod_headers).status_code == 403
# --- Classrooms ---


def test_classroom_admin_crud(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
    created = client.post(
        "/api/v1/classrooms",
        headers=admin_headers,
        json={"name": "AI Lab", "room_number": "A-204", "department_id": aiml_id, "capacity": 60},
    )
    assert created.status_code == 201
    assert created.json()["room_number"] == "A-204"


def test_classroom_hod_isolation(client, db_engine, admin_headers, hod_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
        cse_id = _dept_id(s, "CSE")
    own = client.post(
        "/api/v1/classrooms", headers=admin_headers,
        json={"name": "AIML Room", "room_number": "R-A1", "department_id": aiml_id},
    ).json()
    other = client.post(
        "/api/v1/classrooms", headers=admin_headers,
        json={"name": "CSE Room", "room_number": "R-C1", "department_id": cse_id},
    ).json()
    assert client.get(f"/api/v1/classrooms/{own['id']}", headers=hod_headers).status_code == 200
    assert client.get(f"/api/v1/classrooms/{other['id']}", headers=hod_headers).status_code == 403


# --- Advisor Assignments ---


def test_advisor_assignment_admin_create(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        ca_id = s.scalar(select(User.id).where(User.email == CA_LOGIN[0]))
        sec_id = _section_id(s, "2nd Year AI & ML B")
        dept_id = _dept_id(s, "AI_ML")
    resp = client.post(
        "/api/v1/advisor-assignments",
        headers=admin_headers,
        json={"user_id": ca_id, "section_id": sec_id, "department_id": dept_id},
    )
    assert resp.status_code == 201
    assert resp.json()["section_id"] == sec_id


def test_advisor_assignment_duplicate_prevented(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        ca_id = s.scalar(select(User.id).where(User.email == CA_LOGIN[0]))
        sec_id = _section_id(s, "2nd Year AI & ML A")
        aiml_id = _dept_id(s, "AI_ML")
    payload = {"user_id": ca_id, "section_id": sec_id, "department_id": aiml_id}
    assert client.post("/api/v1/advisor-assignments", headers=admin_headers, json=payload).status_code == 409


def test_advisor_assignment_invalid_role_rejected(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        hod_id = s.scalar(select(User.id).where(User.email == HOD_LOGIN[0]))
        sec_id = _section_id(s, "2nd Year AI & ML A")
        aiml_id = _dept_id(s, "AI_ML")
    resp = client.post(
        "/api/v1/advisor-assignments",
        headers=admin_headers,
        json={"user_id": hod_id, "section_id": sec_id, "department_id": aiml_id},
    )
    assert resp.status_code == 400


def test_advisor_assignment_ca_cannot_self_assign(client, db_engine, ca_headers):
    with Session(db_engine) as s:
        ca_id = s.scalar(select(User.id).where(User.email == CA_LOGIN[0]))
        sec_id = _section_id(s, "2nd Year AI & ML B")
        aiml_id = _dept_id(s, "AI_ML")
    resp = client.post(
        "/api/v1/advisor-assignments",
        headers=ca_headers,
        json={"user_id": ca_id, "section_id": sec_id, "department_id": aiml_id},
    )
    assert resp.status_code == 403
# --- HOD Assignments ---


def test_hod_assignment_admin_create(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        hod_id = s.scalar(select(User.id).where(User.email == HOD_LOGIN[0]))
        cse_id = _dept_id(s, "CSE")
    resp = client.post(
        "/api/v1/hod-assignments",
        headers=admin_headers,
        json={"user_id": hod_id, "department_id": cse_id},
    )
    assert resp.status_code == 201
    assert resp.json()["department_id"] == cse_id


def test_hod_assignment_one_active_per_department(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        hod_id = s.scalar(select(User.id).where(User.email == HOD_LOGIN[0]))
        cse_id = _dept_id(s, "CSE")
    assert client.post(
        "/api/v1/hod-assignments", headers=admin_headers, json={"user_id": hod_id, "department_id": cse_id}
    ).status_code == 201
    assert client.post(
        "/api/v1/hod-assignments", headers=admin_headers, json={"user_id": hod_id, "department_id": cse_id}
    ).status_code == 409


def test_hod_assignment_invalid_role_rejected(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        admin_id = s.scalar(select(User.id).where(User.email == ADMIN_LOGIN[0]))
        aiml_id = _dept_id(s, "AI_ML")
    resp = client.post(
        "/api/v1/hod-assignments",
        headers=admin_headers,
        json={"user_id": admin_id, "department_id": aiml_id},
    )
    assert resp.status_code == 400


def test_hod_assignment_admin_only(client, db_engine, hod_headers):
    with Session(db_engine) as s:
        cse_id = _dept_id(s, "CSE")
        hod_id = s.scalar(select(User.id).where(User.email == HOD_LOGIN[0]))
    resp = client.post(
        "/api/v1/hod-assignments",
        headers=hod_headers,
        json={"user_id": hod_id, "department_id": cse_id},
    )
    assert resp.status_code == 403


# --- Pagination ---


def test_pagination_page_size(client, db_engine, admin_headers):
    with Session(db_engine) as s:
        aiml_id = _dept_id(s, "AI_ML")
    for i in range(5):
        client.post(
            "/api/v1/students",
            headers=admin_headers,
            json={"student_id": f"PAGE{i:03d}", "full_name": f"Student {i}", "department_id": aiml_id},
        )
    resp = client.get("/api/v1/students?page=2&page_size=2", headers=admin_headers)
    body = resp.json()
    assert body["page"] == 2
    assert body["page_size"] == 2
    assert len(body["items"]) == 2
    assert body["total"] == 5


# --- Authorization ---


def test_missing_token_unauthorized(client):
    assert client.get("/api/v1/students").status_code == 401


def test_invalid_token_unauthorized(client):
    assert client.get("/api/v1/students", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_inactive_user_forbidden(client, db_engine):
    with Session(db_engine) as s:
        inactive_email = INACTIVE_LOGIN[0]
    token = client.post(
        "/api/v1/auth/login", json={"identifier": inactive_email, "password": INACTIVE_LOGIN[1]}
    ).json().get("access_token")
    assert token is None
    # Inactive users cannot even obtain a token; a valid token for a now-deactivated
    # account is rejected by the active-user dependency.
    from app.core.security import create_access_token
    with Session(db_engine) as s:
        inactive_id = s.scalar(select(User.id).where(User.email == inactive_email))
    forged = create_access_token(inactive_id, "HOD", 1)
    resp = client.get("/api/v1/students", headers={"Authorization": f"Bearer {forged}"})
    assert resp.status_code == 403


def test_wrong_role_forbidden(client, hod_headers):
    # HOD cannot create a department (ADMIN-only).
    assert client.post(
        "/api/v1/departments", headers=hod_headers, json={"name": "X", "code": "X"}
    ).status_code == 403