"""Stage 5 tests: student bulk import (CSV/XLSX), validation, authorization.

Uses temporary files created under pytest's ``tmp_path`` fixture so nothing
is left behind after the suite finishes.
"""

from __future__ import annotations

import csv
import io

from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, Student, User

TEMPLATE_HEADER = [
    "student_id",
    "name",
    "department_code",
    "academic_year",
    "section_name",
    "email",
    "phone",
]


def _csv_bytes(rows: list[list]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(TEMPLATE_HEADER)
    for row in rows:
        writer.writerow(row)
    return buf.getvalue().encode("utf-8")


def _xlsx_bytes(rows: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(TEMPLATE_HEADER)
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _valid_aiml_a_row(sid: str = "720725115101", name: str = "Alice Aiml") -> list:
    return [sid, name, "AI_ML", "2026-2027", "2nd Year AI & ML A", f"{sid}@x.edu", "999"]


def _valid_aiml_b_row(sid: str = "720725115201") -> list:
    return [sid, "Bob Aiml B", "AI_ML", "2026-2027", "2nd Year AI & ML B", None, None]


def _valid_cse_row(sid: str = "720725104001") -> list:
    return [sid, "Carol Cse", "CSE", "2026-2027", "1st Year CSE A", None, None]


def _preview(client, headers, content: bytes, filename: str):
    return client.post(
        "/api/v1/students/import/preview",
        headers=headers,
        files={"file": (filename, content, "application/octet-stream")},
    )


def _confirm(client, headers, token: str):
    return client.post(
        "/api/v1/students/import/confirm",
        headers=headers,
        json={"import_token": token},
    )


def _audit_actions(db_engine) -> list[str]:
    with Session(db_engine) as db:
        return list(db.scalars(select(AuditLog.action).order_by(AuditLog.id)))


def _student_count(db_engine) -> int:
    with Session(db_engine) as db:
        return len(list(db.scalars(select(Student))))


# --- Valid CSV / XLSX preview ---


def test_valid_csv_preview(client, admin_headers):
    content = _csv_bytes([_valid_aiml_a_row(), _valid_cse_row()])
    resp = _preview(client, admin_headers, content, "students.csv")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total_rows"] == 2
    assert body["valid_rows"] == 2
    assert body["invalid_rows"] == 0
    assert body["duplicate_rows"] == 0
    assert body["existing_students"] == 0
    assert body["ready_to_import"] == 2
    assert body["file_type"] == "csv"
    assert body["import_token"]
    assert body["import_id"] > 0


def test_valid_xlsx_preview(client, admin_headers):
    content = _xlsx_bytes([_valid_aiml_a_row("720725115102")])
    resp = _preview(client, admin_headers, content, "students.xlsx")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["file_type"] == "xlsx"
    assert body["valid_rows"] == 1
    assert body["ready_to_import"] == 1


# --- Validation / duplicate detection ---


def test_missing_required_column(client, admin_headers):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["student_id", "name"])
    writer.writerow(["720725115103", "No Dept"])
    resp = _preview(client, admin_headers, buf.getvalue().encode(), "bad.csv")
    assert resp.status_code == 400
    detail = resp.json()["detail"]
    assert detail["error_code"] == "MISSING_REQUIRED_COLUMN"


def test_invalid_student_id(client, admin_headers):
    content = _csv_bytes(
        [["!!!bad id!!!", "X", "AI_ML", "2026-2027", "2nd Year AI & ML A", None, None]]
    )
    resp = _preview(client, admin_headers, content, "bad_id.csv")
    assert resp.status_code == 200
    body = resp.json()
    assert body["invalid_rows"] == 1
    assert body["ready_to_import"] == 0
    codes = {e["error_code"] for e in body["errors"]}
    assert "INVALID_STUDENT_ID" in codes


def test_unknown_department(client, admin_headers):
    content = _csv_bytes(
        [["720725115104", "X", "NOPE", "2026-2027", "2nd Year AI & ML A", None, None]]
    )
    resp = _preview(client, admin_headers, content, "unk_dept.csv")
    assert resp.status_code == 200
    codes = {e["error_code"] for e in resp.json()["errors"]}
    assert "DEPARTMENT_NOT_FOUND" in codes


def test_unknown_academic_year(client, admin_headers):
    content = _csv_bytes(
        [["720725115105", "X", "AI_ML", "2099-2100", "2nd Year AI & ML A", None, None]]
    )
    resp = _preview(client, admin_headers, content, "unk_year.csv")
    assert resp.status_code == 200
    codes = {e["error_code"] for e in resp.json()["errors"]}
    assert "ACADEMIC_YEAR_NOT_FOUND" in codes


def test_unknown_section(client, admin_headers):
    content = _csv_bytes(
        [["720725115106", "X", "AI_ML", "2026-2027", "Section Z", None, None]]
    )
    resp = _preview(client, admin_headers, content, "unk_sec.csv")
    assert resp.status_code == 200
    body = resp.json()
    assert any(e["error_code"] == "SECTION_NOT_FOUND" for e in body["errors"])
    err = next(e for e in body["errors"] if e["error_code"] == "SECTION_NOT_FOUND")
    assert err["row_number"] == 1
    assert err["field"] == "section_name"


def test_duplicate_student_id_inside_file(client, admin_headers):
    row = _valid_aiml_a_row("720725115107")
    content = _csv_bytes([row, row])
    resp = _preview(client, admin_headers, content, "dup.csv")
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid_rows"] == 1
    assert body["duplicate_rows"] == 1
    assert any(e["error_code"] == "DUPLICATE_IN_FILE" for e in body["errors"])


def test_existing_student_id(client, admin_headers, db_engine):
    create = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "student_id": "720725115108",
            "full_name": "Existing Student",
            "department_id": 1,
        },
    )
    assert create.status_code == 201, create.text

    content = _csv_bytes([_valid_aiml_a_row("720725115108")])
    resp = _preview(client, admin_headers, content, "exists.csv")
    assert resp.status_code == 200
    body = resp.json()
    assert body["existing_students"] == 1
    assert body["ready_to_import"] == 0
    assert any(e["error_code"] == "STUDENT_ALREADY_EXISTS" for e in body["errors"])


def test_valid_import_confirm(client, admin_headers, db_engine):
    content = _csv_bytes(
        [
            _valid_aiml_a_row("720725115110", "Alice Import"),
            _valid_cse_row("720725104010"),
        ]
    )
    preview = _preview(client, admin_headers, content, "ok.csv")
    assert preview.status_code == 200
    token = preview.json()["import_token"]
    import_id = preview.json()["import_id"]
    before = _student_count(db_engine)
    confirm = _confirm(client, admin_headers, token)
    assert confirm.status_code == 200, confirm.text
    body = confirm.json()
    assert body["status"] == "COMPLETED"
    assert body["imported_rows"] == 2
    assert body["import_id"] == import_id
    assert len(body["students"]) == 2
    assert _student_count(db_engine) == before + 2
    with Session(db_engine) as db:
        s = db.scalar(select(Student).where(Student.student_id == "720725115110"))
        assert s is not None
        assert s.full_name == "Alice Import"
        assert db.scalar(select(User).where(User.email == "720725115110@x.edu")) is None


def test_confirm_rejects_forged_token(client, admin_headers):
    resp = _confirm(client, admin_headers, "not.a.real.token")
    assert resp.status_code == 400


def test_confirm_rejects_empty_preview(client, admin_headers):
    content = _csv_bytes([["!!!", "X", "NOPE", "x", "y", None, None]])
    preview = _preview(client, admin_headers, content, "empty.csv")
    assert preview.status_code == 200
    assert preview.json()["ready_to_import"] == 0
    confirm = _confirm(client, admin_headers, preview.json()["import_token"])
    assert confirm.status_code == 400


def test_admin_import_any_department(client, admin_headers, db_engine):
    content = _csv_bytes([_valid_cse_row("720725104020")])
    preview = _preview(client, admin_headers, content, "admin_cse.csv")
    assert preview.status_code == 200
    assert preview.json()["ready_to_import"] == 1
    confirm = _confirm(client, admin_headers, preview.json()["import_token"])
    assert confirm.status_code == 200
    assert confirm.json()["imported_rows"] == 1


def test_hod_own_department_import(client, hod_headers, db_engine):
    content = _csv_bytes(
        [_valid_aiml_a_row("720725115120"), _valid_aiml_b_row("720725115220")]
    )
    preview = _preview(client, hod_headers, content, "hod_aiml.csv")
    assert preview.status_code == 200, preview.text
    assert preview.json()["ready_to_import"] == 2
    confirm = _confirm(client, hod_headers, preview.json()["import_token"])
    assert confirm.status_code == 200
    assert confirm.json()["imported_rows"] == 2


def test_hod_cross_department_import_rejected(client, hod_headers):
    content = _csv_bytes([_valid_cse_row("720725104030")])
    resp = _preview(client, hod_headers, content, "hod_cse.csv")
    assert resp.status_code == 403


def test_class_advisor_assigned_section_import(client, ca_headers, db_engine):
    content = _csv_bytes([_valid_aiml_a_row("720725115130")])
    preview = _preview(client, ca_headers, content, "ca_a.csv")
    assert preview.status_code == 200, preview.text
    assert preview.json()["ready_to_import"] == 1
    confirm = _confirm(client, ca_headers, preview.json()["import_token"])
    assert confirm.status_code == 200
    assert confirm.json()["imported_rows"] == 1


def test_class_advisor_unassigned_section_rejected(client, ca_headers):
    content = _csv_bytes([_valid_aiml_b_row("720725115230")])
    resp = _preview(client, ca_headers, content, "ca_b.csv")
    assert resp.status_code == 403


def test_class_advisor_cross_department_rejected(client, ca_headers):
    content = _csv_bytes([_valid_cse_row("720725104040")])
    resp = _preview(client, ca_headers, content, "ca_cse.csv")
    assert resp.status_code == 403


def test_import_audit_success(client, admin_headers, db_engine):
    content = _csv_bytes([_valid_aiml_a_row("720725115140")])
    preview = _preview(client, admin_headers, content, "aud_ok.csv")
    assert preview.status_code == 200
    confirm = _confirm(client, admin_headers, preview.json()["import_token"])
    assert confirm.status_code == 200
    actions = _audit_actions(db_engine)
    assert "IMPORT_PREVIEW" in actions
    assert "IMPORT_SUCCESS" in actions


def test_import_audit_failure_empty_confirm(client, admin_headers, db_engine):
    content = _csv_bytes([["", "", "AI_ML", "", "", None, None]])
    preview = _preview(client, admin_headers, content, "aud_fail.csv")
    assert preview.status_code == 200
    confirm = _confirm(client, admin_headers, preview.json()["import_token"])
    assert confirm.status_code == 400
    actions = _audit_actions(db_engine)
    assert "IMPORT_PREVIEW" in actions
    assert "IMPORT_FAILURE" in actions


def test_import_history_listed(client, admin_headers):
    content = _csv_bytes([_valid_aiml_a_row("720725115150")])
    preview = _preview(client, admin_headers, content, "hist.csv")
    assert preview.status_code == 200
    listed = client.get("/api/v1/students/imports", headers=admin_headers)
    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] >= 1
    assert any(item["id"] == preview.json()["import_id"] for item in body["items"])


def test_student_has_no_login(client, admin_headers, db_engine):
    content = _csv_bytes([_valid_aiml_a_row("720725115160", "No Login Student")])
    preview = _preview(client, admin_headers, content, "nologin.csv")
    confirm = _confirm(client, admin_headers, preview.json()["import_token"])
    assert confirm.status_code == 200

    login = client.post(
        "/api/v1/auth/login",
        json={"identifier": "720725115160", "password": "anything"},
    )
    assert login.status_code == 401

    with Session(db_engine) as db:
        student = db.scalar(select(Student).where(Student.student_id == "720725115160"))
        assert student is not None
        assert not hasattr(Student, "password_hash")
        assert not hasattr(Student, "role")


def test_unsupported_file_type_rejected(client, admin_headers):
    resp = _preview(client, admin_headers, b"%PDF-1.4 fake", "students.pdf")
    assert resp.status_code == 400
    assert resp.json()["detail"]["error_code"] == "UNSUPPORTED_FILE_TYPE"


def test_unauthenticated_preview_rejected(client):
    content = _csv_bytes([_valid_aiml_a_row()])
    resp = _preview(client, {}, content, "noauth.csv")
    assert resp.status_code in (401, 403)