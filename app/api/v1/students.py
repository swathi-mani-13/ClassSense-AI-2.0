"""Student master-data endpoints.

Authorization:
  - ADMIN: full management of any student.
  - HOD: students in their own department only.
  - CLASS_ADVISOR: only students in their assigned sections.

Students are records only - there is no student login, JWT or portal. The
student response never exposes authentication data.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.auth import require_active_user, require_roles
from app.database import get_db
from app.models.academic import Section
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.student import StudentCreate, StudentRead, StudentUpdate
from app.services.crud_service import (
    get_academic_year_or_404,
    get_department_or_404,
    paginate,
    pagination_params,
)
from app.services.master_data_service import (
    assert_student_access,
    scope_section_statement,
)

router = APIRouter(prefix="/api/v1/students", tags=["students"])


def _validate_student_links(db: Session, payload, current_student: Student | None = None) -> None:
    """Validate department/section/year references and cross-integrity.

    The section (if provided) must belong to the same department as the
    student; a client-supplied mismatch is rejected.
    """
    dept_id = (
        payload.department_id
        if payload.department_id is not None
        else (current_student.department_id if current_student else None)
    )
    section_id = (
        payload.section_id
        if payload.section_id is not None
        else (current_student.section_id if current_student else None)
    )
    year_id = (
        payload.academic_year_id
        if payload.academic_year_id is not None
        else (current_student.academic_year_id if current_student else None)
    )

    if dept_id is not None:
        get_department_or_404(db, dept_id)
    if section_id is not None:
        section = db.get(Section, section_id)
        if section is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Section not found",
            )
        if dept_id is not None and section.department_id != dept_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Section does not belong to the student's department",
            )
    if year_id is not None:
        get_academic_year_or_404(db, year_id)


@router.post(
    "",
    response_model=StudentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_student(
    payload: StudentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Student:
    """Create a student (ADMIN only). student_id must be unique."""
    if db.scalar(select(Student).where(Student.student_id == payload.student_id)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this ID already exists",
        )
    _validate_student_links(db, payload)
    student = Student(**payload.model_dump())
    db.add(student)
    db.commit()
    db.refresh(student)
    return student
@router.get("", response_model=PaginatedResponse[StudentRead])
def list_students(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
    page: int = 1,
    page_size: int = 20,
    department_id: int | None = None,
    section_id: int | None = None,
    academic_year_id: int | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> dict:
    """List students with role-based scoping, pagination, filters and search."""
    page, page_size = pagination_params(page=page, page_size=page_size)
    statement = select(Student).order_by(Student.id)

    if current_user.role is UserRole.ADMIN:
        if department_id is not None:
            statement = statement.where(Student.department_id == department_id)
    elif current_user.role is UserRole.HOD:
        statement = statement.where(Student.department_id == current_user.department_id)
        if department_id is not None and department_id != current_user.department_id:
            statement = statement.where(Student.id == -1)
    else:
        statement = scope_section_statement(statement, current_user, db, Student.section_id)

    if section_id is not None:
        statement = statement.where(Student.section_id == section_id)
    if academic_year_id is not None:
        statement = statement.where(Student.academic_year_id == academic_year_id)
    if is_active is not None:
        statement = statement.where(Student.is_active.is_(is_active))
    if search:
        like = f"%{search}%"
        statement = statement.where(
            or_(Student.student_id.ilike(like), Student.full_name.ilike(like))
        )

    rows, total, current_page, total_pages = paginate(db, statement, page, page_size)
    return {
        "items": rows,
        "total": total,
        "page": current_page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.get("/{student_id}", response_model=StudentRead)
def get_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_active_user),
) -> Student:
    """Get one student by numeric ID with backend access enforcement."""
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found",
        )
    assert_student_access(current_user, student, db)
    return student
@router.patch("/{student_id}", response_model=StudentRead)
def update_student(
    student_id: int,
    payload: StudentUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Student:
    """Update a student (ADMIN only). Student ID uniqueness is enforced."""
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found",
        )
    if payload.student_id is not None and payload.student_id != student.student_id:
        if db.scalar(select(Student).where(Student.student_id == payload.student_id)):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A student with this ID already exists",
            )
        student.student_id = payload.student_id
    _validate_student_links(db, payload, current_student=student)
    for field in (
        "roll_number",
        "full_name",
        "email",
        "phone",
        "admission_year",
        "photo_path",
        "is_active",
    ):
        value = getattr(payload, field, None)
        if value is not None:
            setattr(student, field, value)
    for field in ("department_id", "section_id", "academic_year_id"):
        if getattr(payload, field, None) is not None:
            setattr(student, field, getattr(payload, field))
    db.commit()
    db.refresh(student)
    return student