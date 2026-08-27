"""Student bulk-import Pydantic schemas (Stage 5)."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict


class ImportTemplateColumn(str, Enum):
    """The standard bulk-import template columns."""

    STUDENT_ID = "student_id"
    NAME = "name"
    DEPARTMENT_CODE = "department_code"
    ACADEMIC_YEAR = "academic_year"
    SECTION_NAME = "section_name"
    EMAIL = "email"
    PHONE = "phone"


IMPORT_TEMPLATE_COLUMNS: list[str] = [c.value for c in ImportTemplateColumn]
REQUIRED_IMPORT_COLUMNS: list[str] = ["student_id", "name", "department_code"]


class ImportRowError(BaseModel):
    """A single row-level validation problem from an import preview."""

    row_number: int | None = None
    student_id: str | None = None
    field: str
    error_code: str
    message: str


class ImportPreviewResponse(BaseModel):
    """Response for POST /api/v1/students/import/preview.

    ``import_token`` is a short-lived server-signed token embedding ONLY the
    validated, normalised rows. Confirmation references this token; the
    backend revalidates everything again before inserting.
    """

    import_id: int
    file_name: str | None = None
    file_type: str | None = None
    total_rows: int
    valid_rows: int
    invalid_rows: int
    duplicate_rows: int
    existing_students: int
    ready_to_import: int
    errors: list[ImportRowError]
    import_token: str


class ImportConfirmRequest(BaseModel):
    """Payload for POST /api/v1/students/import/confirm.

    The client never sends student data here - only the opaque token issued
    by the preview endpoint. There is deliberately no client-controlled
    ``approved`` flag that could bypass validation.
    """

    import_token: str


class ImportedStudentSummary(BaseModel):
    """One successfully imported student."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: str
    full_name: str
    department_id: int
    section_id: int | None = None
    academic_year_id: int | None = None


class ImportResultResponse(BaseModel):
    """Response for POST /api/v1/students/import/confirm."""

    import_id: int
    status: str
    total_rows: int
    imported_rows: int
    failed_rows: int
    skipped_rows: int
    students: list[ImportedStudentSummary]
    completed_at: datetime | None = None


class StudentImportRead(BaseModel):
    """Read-only view of one student-import history record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    uploaded_by: int
    department_id: int | None
    file_name: str | None
    file_type: str | None
    total_rows: int
    valid_rows: int
    imported_rows: int
    failed_rows: int
    status: str
    created_at: datetime
    completed_at: datetime | None