"""Expose all Pydantic schemas from a single package."""

from app.schemas.academic import (
    AcademicYearCreate,
    AcademicYearRead,
    AcademicYearUpdate,
)
from app.schemas.advisor import AdvisorAssignmentCreate, AdvisorAssignmentRead
from app.schemas.alert import AlertActionResponse, AlertCreateInternal, AlertRead
from app.schemas.attendance import (
    AttendanceDecisionResponse,
    AttendanceRecordCreate,
    AttendanceRecordRead,
)
from app.schemas.auth import (
    LoginRequest,
    LogoutResponse,
    MeResponse,
    TokenResponse,
)
from app.schemas.classroom import ClassroomCreate, ClassroomRead, ClassroomUpdate
from app.schemas.common import PaginatedResponse
from app.schemas.department import DepartmentCreate, DepartmentRead, DepartmentUpdate
from app.schemas.hod_assignment import HodAssignmentCreate, HodAssignmentRead
from app.schemas.monitoring import (
    CameraHealthRead,
    CameraHealthUpdate,
    MonitoringEventCreate,
    MonitoringEventRead,
)
from app.schemas.section import SectionCreate, SectionRead, SectionUpdate
from app.schemas.staff import StaffCreate, StaffRead, StaffUpdate
from app.schemas.student import StudentCreate, StudentRead, StudentUpdate
from app.schemas.subject import SubjectCreate, SubjectRead, SubjectUpdate
from app.schemas.user import UserCreate, UserRead

__all__ = [
    "AcademicYearCreate",
    "AcademicYearRead",
    "AcademicYearUpdate",
    "AdvisorAssignmentCreate",
    "AdvisorAssignmentRead",
    "AlertActionResponse",
    "AlertCreateInternal",
    "AlertRead",
    "AttendanceDecisionResponse",
    "AttendanceRecordCreate",
    "AttendanceRecordRead",
    "CameraHealthRead",
    "CameraHealthUpdate",
    "ClassroomCreate",
    "ClassroomRead",
    "ClassroomUpdate",
    "DepartmentCreate",
    "DepartmentRead",
    "DepartmentUpdate",
    "HodAssignmentCreate",
    "HodAssignmentRead",
    "LoginRequest",
    "LogoutResponse",
    "MeResponse",
    "MonitoringEventCreate",
    "MonitoringEventRead",
    "PaginatedResponse",
    "SectionCreate",
    "SectionRead",
    "SectionUpdate",
    "StaffCreate",
    "StaffRead",
    "StaffUpdate",
    "StudentCreate",
    "StudentRead",
    "StudentUpdate",
    "SubjectCreate",
    "SubjectRead",
    "SubjectUpdate",
    "TokenResponse",
    "UserCreate",
    "UserRead",
]