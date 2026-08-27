"""Student bulk-import service (Stage 5).

Pipeline:
    1. PREVIEW: upload CSV/XLSX -> parse -> validate rows -> return preview
       plus a short-lived, server-signed token embedding ONLY the validated
       normalised rows (never raw client data).
    2. CONFIRM: client sends the token back; the backend decodes it,
       REVALIDATES every row against the current database, re-checks the
       caller's authorization scope, then inserts all rows in ONE
       transaction (all-or-nothing).

Security properties:
- The token is signed with the app JWT secret; a client cannot forge or
  modify the validated rows.
- There is no client-controlled "approved" flag.
- Authorization is derived from the authenticated DB user, never from input.
- Uploaded file contents are never persisted; only safe metadata is stored.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from jose import JWTError, jwt
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.academic import AcademicYear, Section
from app.models.department import Department
from app.models.student import Student
from app.models.student_import import StudentImport, StudentImportStatus
from app.models.user import User, UserRole
from app.schemas.student_import import (
    IMPORT_TEMPLATE_COLUMNS,
    REQUIRED_IMPORT_COLUMNS,
    ImportRowError,
)
from app.services.auth_service import record_audit
from app.services.master_data_service import assigned_section_ids

# --- Audit actions ---------------------------------------------------------
IMPORT_PREVIEW = "IMPORT_PREVIEW"
IMPORT_SUCCESS = "IMPORT_SUCCESS"
IMPORT_FAILURE = "IMPORT_FAILURE"

# --- Row-level error codes --------------------------------------------------
E_MISSING_STUDENT_ID = "MISSING_STUDENT_ID"
E_MISSING_NAME = "MISSING_NAME"
E_MISSING_DEPARTMENT = "MISSING_DEPARTMENT_CODE"
E_INVALID_STUDENT_ID = "INVALID_STUDENT_ID"
E_INVALID_EMAIL = "INVALID_EMAIL"
E_INVALID_PHONE = "INVALID_PHONE"
E_DEPARTMENT_NOT_FOUND = "DEPARTMENT_NOT_FOUND"
E_DEPARTMENT_INACTIVE = "DEPARTMENT_INACTIVE"
E_YEAR_NOT_FOUND = "ACADEMIC_YEAR_NOT_FOUND"
E_SECTION_WITHOUT_YEAR = "SECTION_WITHOUT_ACADEMIC_YEAR"
E_SECTION_NOT_FOUND = "SECTION_NOT_FOUND"
E_DUPLICATE_IN_FILE = "DUPLICATE_IN_FILE"
E_DUPLICATE_CONFLICT_IN_FILE = "DUPLICATE_CONFLICT_IN_FILE"
E_ALREADY_EXISTS = "STUDENT_ALREADY_EXISTS"

# File-level error codes
E_UNSUPPORTED_FILE_TYPE = "UNSUPPORTED_FILE_TYPE"
E_FILE_TOO_LARGE = "FILE_TOO_LARGE"
E_UNREADABLE_FILE = "UNREADABLE_FILE"
E_MISSING_REQUIRED_COLUMN = "MISSING_REQUIRED_COLUMN"

# Conservative charset for an official college-issued student ID. The ID is
# stored EXACTLY as provided - no numeric format/structure is assumed.
_STUDENT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
_PHONE_RE = re.compile(r"^[0-9+()\-\s]{1,20}$")

_TOKEN_AUDIENCE = "student-import"


class ValidatedRow:
    """A normalised, validated row ready to become a ``Student``."""

    __slots__ = (
        "row_number",
        "student_id",
        "name",
        "department_code",
        "academic_year",
        "section_name",
        "email",
        "phone",
        "department_id",
        "academic_year_id",
        "section_id",
    )

    def __init__(self) -> None:
        self.row_number: int | None = None
        self.student_id: str = ""
        self.name: str = ""
        self.department_code: str | None = None
        self.academic_year: str | None = None
        self.section_name: str | None = None
        self.email: str | None = None
        self.phone: str | None = None
        self.department_id: int | None = None
        self.academic_year_id: int | None = None
        self.section_id: int | None = None

    def signature(self) -> tuple:
        """Identity of the row's data, used for in-file duplicate checks."""
        return (
            self.student_id,
            self.name,
            self.department_code,
            self.academic_year,
            self.section_name,
            (self.email or "").lower(),
            self.phone,
        )

    def to_token_dict(self) -> dict:
        return {
            "row_number": self.row_number,
            "student_id": self.student_id,
            "name": self.name,
            "department_code": self.department_code,
            "academic_year": self.academic_year,
            "section_name": self.section_name,
            "email": self.email,
            "phone": self.phone,
        }

    @classmethod
    def from_token_dict(cls, data: dict) -> "ValidatedRow":
        row = cls()
        row.row_number = data.get("row_number")
        row.student_id = data.get("student_id", "")
        row.name = data.get("name", "")
        row.department_code = data.get("department_code")
        row.academic_year = data.get("academic_year")
        row.section_name = data.get("section_name")
        row.email = data.get("email")
        row.phone = data.get("phone")
        return row


@dataclass
class PreviewData:
    """Outcome of validating all parsed rows of an uploaded dataset."""

    valid_rows: list[ValidatedRow] = field(default_factory=list)
    errors: list[ImportRowError] = field(default_factory=list)
    total_rows: int = 0
    invalid_rows: int = 0
    duplicate_rows: int = 0
    existing_students: int = 0

    @property
    def duplicate_count(self) -> int:
        """Alias kept for audit-detail formatting."""
        return self.duplicate_rows


# --------------------------------------------------------------------------
# Normalisation / parsing helpers
# --------------------------------------------------------------------------


def normalize_text(value) -> str | None:
    """Trim and collapse internal whitespace runs; empty becomes ``None``."""
    if value is None:
        return None
    text = " ".join(str(value).split())
    return text or None


def _file_extension(file_name: str | None) -> str:
    if not file_name or "." not in file_name:
        return ""
    return file_name.rsplit(".", 1)[-1].strip().lower()


def parse_uploaded_file(file_name: str | None, content: bytes) -> tuple[list[dict], str]:
    """Parse an uploaded CSV/XLSX dataset into raw row dictionaries.

    Returns ``(rows, file_type)`` where each dict carries an extra
    ``_row_number`` key (1-based data-row number, excluding the header).

    Raises :class:`HTTPException` (400) for unsupported/too-large/unreadable
    files. Parser internals are never exposed.
    """
    ext = _file_extension(file_name)
    if len(content) > settings.MAX_IMPORT_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_code": E_FILE_TOO_LARGE,
                "message": "Uploaded file exceeds the maximum allowed size.",
            },
        )

    if ext == "csv":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error_code": E_UNREADABLE_FILE,
                    "message": "The CSV file could not be decoded as UTF-8.",
                },
            ) from exc
        reader = csv.DictReader(io.StringIO(text))
        rows: list[dict] = []
        number = 0
        for raw in reader:
            number += 1
            row = {
                (k.strip().lower() if isinstance(k, str) else k): v
                for k, v in raw.items()
                if k is not None
            }
            row["_row_number"] = number
            rows.append(row)
        return rows, "csv"

    if ext == "xlsx":
        try:
            workbook = load_workbook(
                io.BytesIO(content), read_only=True, data_only=True
            )
        except Exception as exc:  # noqa: BLE001 - never leak parser internals
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error_code": E_UNREADABLE_FILE,
                    "message": "The XLSX file could not be parsed.",
                },
            ) from exc
        rows = []
        try:
            sheet = workbook.active
            header: list[str] | None = None
            number = 0
            for values in sheet.iter_rows(values_only=True):
                cells = [normalize_text(v) for v in values]
                if header is None:
                    if not any(cells):
                        continue
                    header = [(c.lower() if c else "") for c in cells]
                    continue
                if not any(cells):
                    continue  # skip fully blank spreadsheet rows
                number += 1
                row = {
                    header[i]: cells[i]
                    for i in range(min(len(header), len(cells)))
                    if header[i]
                }
                row["_row_number"] = number
                rows.append(row)
        finally:
            workbook.close()
        return rows, "xlsx"

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={
            "error_code": E_UNSUPPORTED_FILE_TYPE,
            "message": "Only CSV and XLSX files are supported.",
        },
    )


def ensure_required_columns(rows: list[dict]) -> None:
    """Raise a structured 400 when required template columns are absent."""
    headers: set[str] = set()
    for row in rows[:1]:
        headers |= {k for k in row.keys() if not k.startswith("_")}
    missing = [c for c in REQUIRED_IMPORT_COLUMNS if c not in headers]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_code": E_MISSING_REQUIRED_COLUMN,
                "message": (
                    f"Missing required column(s): {', '.join(missing)}. "
                    f"Template columns: {', '.join(IMPORT_TEMPLATE_COLUMNS)}."
                ),
                "missing_columns": missing,
            },
        )


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------


def validate_rows(db: Session, current_user: User, rows: list[dict]) -> PreviewData:
    """Validate every parsed row against master data + authorization scope.

    Structural problems are reported per row. If ANY row targets a
    department/section outside the caller's authorized scope, the whole
    request is rejected with 403 (Stage 5 isolation rules).
    """
    result = PreviewData(total_rows=len(rows))

    departments = {
        d.code.strip().lower(): d for d in db.scalars(select(Department)).all()
    }
    years = {y.name.strip().lower(): y for y in db.scalars(select(AcademicYear)).all()}
    sections = {
        (s.department_id, s.academic_year_id, s.name.strip().lower()): s
        for s in db.scalars(select(Section)).all()
    }
    assigned_sections = (
        assigned_section_ids(db, current_user)
        if current_user.role is UserRole.CLASS_ADVISOR
        else []
    )

    seen: dict[str, tuple] = {}

    for row in rows:
        v = ValidatedRow()
        v.row_number = row.get("_row_number")
        v.student_id = normalize_text(row.get("student_id")) or ""
        v.name = normalize_text(row.get("name")) or ""
        v.department_code = normalize_text(row.get("department_code"))
        v.academic_year = normalize_text(row.get("academic_year"))
        v.section_name = normalize_text(row.get("section_name"))
        v.email = normalize_text(row.get("email"))
        v.phone = normalize_text(row.get("phone"))

        row_errors: list[ImportRowError] = []

        def err(field_name: str, code: str, message: str) -> None:
            row_errors.append(
                ImportRowError(
                    row_number=v.row_number,
                    student_id=v.student_id or None,
                    field=field_name,
                    error_code=code,
                    message=message,
                )
            )

        # --- required fields ---
        id_missing_or_bad = False
        if not v.student_id:
            err("student_id", E_MISSING_STUDENT_ID, "Student ID is required.")
            id_missing_or_bad = True
        elif len(v.student_id) > 50 or not _STUDENT_ID_RE.match(v.student_id):
            err(
                "student_id",
                E_INVALID_STUDENT_ID,
                "Student ID contains characters that are not allowed.",
            )
            id_missing_or_bad = True
        if not v.name:
            err("name", E_MISSING_NAME, "Student name is required.")
        elif len(v.name) > 150:
            err("name", "NAME_TOO_LONG", "Name must be at most 150 characters.")
        if not v.department_code:
            err(
                "department_code",
                E_MISSING_DEPARTMENT,
                "Department code is required.",
            )

        # --- optional field formats ---
        if v.email and ("@" not in v.email or len(v.email) > 255):
            err("email", E_INVALID_EMAIL, "Email address is not valid.")
        if v.phone and not _PHONE_RE.match(v.phone):
            err("phone", E_INVALID_PHONE, "Phone number is not valid.")

        # --- reference resolution (unknown references are errors; the
        #     import NEVER auto-creates departments/years/sections) ---
        department = None
        if v.department_code:
            department = departments.get(v.department_code.strip().lower())
            if department is None:
                err(
                    "department_code",
                    E_DEPARTMENT_NOT_FOUND,
                    f"Department '{v.department_code}' does not exist.",
                )
            elif not department.is_active:
                err(
                    "department_code",
                    E_DEPARTMENT_INACTIVE,
                    f"Department '{v.department_code}' is not active.",
                )

        year = None
        if v.academic_year:
            year = years.get(v.academic_year.strip().lower())
            if year is None:
                err(
                    "academic_year",
                    E_YEAR_NOT_FOUND,
                    f"Academic year '{v.academic_year}' does not exist.",
                )

        if v.section_name:
            if department is None or year is None:
                err(
                    "section_name",
                    E_SECTION_WITHOUT_YEAR,
                    "Section requires both a valid department and academic year.",
                )
            else:
                section = sections.get(
                    (department.id, year.id, v.section_name.strip().lower())
                )
                if section is None:
                    err(
                        "section_name",
                        E_SECTION_NOT_FOUND,
                        f"Section '{v.section_name}' does not exist for the "
                        "selected department and academic year.",
                    )
                else:
                    # Resolve FK early so authorization can check section scope.
                    v.section_id = section.id
                    v.department_id = department.id
                    v.academic_year_id = year.id

        if department is not None and v.department_id is None:
            v.department_id = department.id
        if year is not None and v.academic_year_id is None:
            v.academic_year_id = year.id

        structural_error_count = len(row_errors)

        # --- duplicates inside the uploaded file ---
        duplicate_only_row = False
        if v.student_id and not id_missing_or_bad:
            previous = seen.get(v.student_id)
            if previous is None:
                seen[v.student_id] = v.signature()
            else:
                code = (
                    E_DUPLICATE_IN_FILE
                    if previous == v.signature()
                    else E_DUPLICATE_CONFLICT_IN_FILE
                )
                message = (
                    f"Duplicate row for student ID '{v.student_id}' inside the file."
                    if code == E_DUPLICATE_IN_FILE
                    else f"Conflicting duplicate rows for student ID "
                    f"'{v.student_id}' inside the file."
                )
                err("student_id", code, message)
                duplicate_only_row = structural_error_count == 0

        # --- already exists in database (never silently overwritten) ---
        exists_in_db = False
        if v.student_id and not id_missing_or_bad:
            if (
                db.scalar(select(Student).where(Student.student_id == v.student_id))
                is not None
            ):
                exists_in_db = True
                result.existing_students += 1
                err(
                    "student_id",
                    E_ALREADY_EXISTS,
                    f"A student with ID '{v.student_id}' already exists.",
                )

        # --- authorization scope (derived from the DB user only) ---
        _assert_row_scope(current_user, v, department, assigned_sections)

        if row_errors:
            if duplicate_only_row and not exists_in_db:
                result.duplicate_rows += 1
            else:
                result.invalid_rows += 1
            result.errors.extend(row_errors)
            continue

        result.valid_rows.append(v)

    return result


def _assert_row_scope(
    current_user: User,
    row: ValidatedRow,
    department: Department | None,
    assigned_sections: list[int],
) -> None:
    """Reject the WHOLE upload when any row falls outside the caller's scope.

    - ADMIN: any department.
    - HOD: own department only (sections optional but must be in-department).
    - CLASS_ADVISOR: only actively assigned sections; section is mandatory.
    """
    if current_user.role is UserRole.ADMIN:
        return

    if current_user.role is UserRole.HOD:
        if department is None or department.id != current_user.department_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You may only import students into your own department.",
            )
        return

    # CLASS_ADVISOR
    if row.section_id is None or row.section_id not in assigned_sections:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only import students into your assigned sections.",
        )


# --------------------------------------------------------------------------
# Preview / confirmation tokens
# --------------------------------------------------------------------------


def create_preview_token(import_id: int, user_id: int, rows: list[ValidatedRow]) -> str:
    """Sign the validated rows into a short-lived confirmation token."""
    payload = {
        "sub": "student-import",
        "aud": _TOKEN_AUDIENCE,
        "import_id": import_id,
        "user_id": user_id,
        "rows": [r.to_token_dict() for r in rows],
        "exp": datetime.now(timezone.utc)
        + timedelta(minutes=settings.STUDENT_IMPORT_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_preview_token(token: str) -> dict:
    """Decode and verify a confirmation token; 400 on any failure."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            audience=_TOKEN_AUDIENCE,
        )
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired import token. Please preview again.",
        ) from exc
    if payload.get("sub") != "student-import":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid import token.",
        )
    return payload


# --------------------------------------------------------------------------
# Preview / confirm operations
# --------------------------------------------------------------------------


def build_preview(db: Session, current_user: User, content: bytes, file_name: str) -> dict:
    """Run the full PREVIEW pipeline and persist a history record."""
    rows, file_type = parse_uploaded_file(file_name, content)
    ensure_required_columns(rows)
    data = validate_rows(db, current_user, rows)

    safe_file_name = (file_name or "")[-255:]  # metadata only, never a path
    record = StudentImport(
        uploaded_by=current_user.id,
        department_id=current_user.department_id,
        file_name=safe_file_name,
        file_type=file_type,
        total_rows=data.total_rows,
        valid_rows=len(data.valid_rows),
        imported_rows=0,
        failed_rows=data.invalid_rows,
        status=StudentImportStatus.PREVIEWED,
    )
    db.add(record)
    db.flush()

    record_audit(
        db,
        action=IMPORT_PREVIEW,
        status_value="SUCCESS",
        user=current_user,
        department_id=current_user.department_id,
        detail=(
            f"import_id={record.id}; file={safe_file_name}; type={file_type}; "
            f"rows={data.total_rows}; valid={len(data.valid_rows)}; "
            f"invalid={data.invalid_rows}; duplicates={data.duplicate_rows}; "
            f"existing={data.existing_students}"
        )[:500],
    )
    db.commit()

    token = create_preview_token(record.id, current_user.id, data.valid_rows)
    return {
        "import_id": record.id,
        "file_name": safe_file_name,
        "file_type": file_type,
        "total_rows": data.total_rows,
        "valid_rows": len(data.valid_rows),
        "invalid_rows": data.invalid_rows,
        "duplicate_rows": data.duplicate_rows,
        "existing_students": data.existing_students,
        "ready_to_import": len(data.valid_rows),
        "errors": [e.model_dump() for e in data.errors],
        "import_token": token,
    }


def resolve_validated_row(db: Session, row: ValidatedRow) -> None:
    """Re-resolve department/year/section references against CURRENT data.

    Called again during CONFIRM so master-data changes between preview and
    confirm can never insert dangling references.
    """
    department = (
        db.scalar(select(Department).where(Department.code == row.department_code))
        if row.department_code
        else None
    )
    if department is None or not department.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Department '{row.department_code}' is no longer available.",
        )
    row.department_id = department.id

    row.academic_year_id = None
    row.section_id = None
    if row.academic_year:
        year = db.scalar(
            select(AcademicYear).where(AcademicYear.name == row.academic_year)
        )
        if year is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Academic year '{row.academic_year}' is no longer available.",
            )
        row.academic_year_id = year.id
    if row.section_name:
        if row.academic_year_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Section '{row.section_name}' cannot be resolved without an "
                    "academic year."
                ),
            )
        section = db.scalar(
            select(Section).where(
                Section.department_id == department.id,
                Section.academic_year_id == row.academic_year_id,
                Section.name == row.section_name,
            )
        )
        if section is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Section '{row.section_name}' no longer exists for the selected "
                    "department and academic year."
                ),
            )
        row.section_id = section.id


def _persist_students(db: Session, resolved: list[ValidatedRow]) -> list[Student]:
    """Create Student ORM objects for all confirmed rows."""
    students = [
        Student(
            student_id=row.student_id,
            full_name=row.name,
            email=row.email,
            phone=row.phone,
            department_id=row.department_id,
            academic_year_id=row.academic_year_id,
            section_id=row.section_id,
        )
        for row in resolved
    ]
    db.add_all(students)
    return students


def confirm_import(
    db: Session, current_user: User, token: str, ip_address: str | None
) -> dict:
    """Run the full CONFIRM pipeline: decode, revalidate, insert atomically."""
    payload = decode_preview_token(token)
    if payload.get("user_id") != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This import token belongs to another user.",
        )

    record = db.get(StudentImport, payload.get("import_id"))
    if record is None or record.uploaded_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Import record not found.",
        )
    if record.status is StudentImportStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This import has already been completed.",
        )
    if record.status is StudentImportStatus.FAILED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This import previously failed and cannot be re-confirmed.",
        )

    rows = [ValidatedRow.from_token_dict(d) for d in payload.get("rows", [])]
    if not rows:
        _mark_failed(db, record, current_user, ip_address, "No valid rows to import.")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="There are no valid rows to import.",
        )

    # Re-check scope and duplicates against the live database. The caller's
    # role/department could have changed since the preview.
    departments = {
        d.code.strip().lower(): d for d in db.scalars(select(Department)).all()
    }
    assigned_sections = (
        assigned_section_ids(db, current_user)
        if current_user.role is UserRole.CLASS_ADVISOR
        else []
    )
    resolved: list[ValidatedRow] = []
    skipped_existing = 0
    try:
        for row in rows:
            department = departments.get((row.department_code or "").strip().lower())
            # Resolve FKs first so authorization (especially CLASS_ADVISOR
            # section scope) can evaluate against fully-realized values.
            resolve_validated_row(db, row)
            _assert_row_scope(current_user, row, department, assigned_sections)
            if (
                db.scalar(select(Student).where(Student.student_id == row.student_id))
                is not None
            ):
                skipped_existing += 1  # appeared between preview and confirm
                continue
            resolved.append(row)

        students = _persist_students(db, resolved)
        db.flush()
        record.imported_rows = len(students)
        record.valid_rows = len(resolved)
        record.failed_rows = max(record.total_rows - len(resolved), 0)
        record.status = StudentImportStatus.COMPLETED
        record.completed_at = datetime.now(timezone.utc)
        record_audit(
            db,
            action=IMPORT_SUCCESS,
            status_value="SUCCESS",
            user=current_user,
            department_id=current_user.department_id,
            ip_address=ip_address,
            detail=(
                f"import_id={record.id}; file={record.file_name}; "
                f"imported={len(students)}; skipped_existing={skipped_existing}"
            )[:500],
        )
        db.commit()
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 - all-or-nothing rollback on ANY failure
        db.rollback()
        db.expire_all()
        fresh = db.get(StudentImport, record.id)
        if fresh is not None:
            _mark_failed(
                db,
                fresh,
                current_user,
                ip_address,
                f"Database error; rolled back; rows={fresh.total_rows}",
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "The import failed and was fully rolled back. No students were created."
            ),
        )

    return {
        "import_id": record.id,
        "status": record.status.value,
        "total_rows": record.total_rows,
        "imported_rows": record.imported_rows,
        "failed_rows": record.failed_rows,
        "skipped_rows": skipped_existing,
        "students": students,
        "completed_at": record.completed_at,
    }


def _mark_failed(
    db: Session,
    record: StudentImport,
    user: User,
    ip_address: str | None,
    reason: str,
) -> None:
    """Mark an import FAILED and write a failure audit entry."""
    record.status = StudentImportStatus.FAILED
    record.failed_rows = record.total_rows
    record.completed_at = datetime.now(timezone.utc)
    record_audit(
        db,
        action=IMPORT_FAILURE,
        status_value="FAILURE",
        user=user,
        department_id=user.department_id,
        ip_address=ip_address,
        detail=f"import_id={record.id}; {reason}"[:500],
    )
    db.commit()