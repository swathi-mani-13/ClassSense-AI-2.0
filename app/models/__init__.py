"""Expose all ORM models from a single package.

Importing this package registers every model on ``Base.metadata`` so that
``Base.metadata.create_all()`` can create all tables at once.
"""

from app.models.academic import AcademicYear, Section
from app.models.advisor import SectionAdvisorAssignment
from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertType
from app.models.attendance import (
    AttendanceRecord,
    AttendanceSource,
    AttendanceStatus,
)
from app.models.audit import AuditLog
from app.models.camera import Camera, CameraStatus
from app.models.classroom import Classroom
from app.models.department import Department
from app.models.face_profile import FaceEnrollmentStatus, StudentFaceProfile
from app.models.hod_assignment import HodAssignment
from app.models.monitoring import (
    MonitoringEvent,
    MonitoringEventStatus,
    MonitoringEventType,
)
from app.models.recognition import RecognitionEvent, RecognitionStatus
from app.models.staff import Staff
from app.models.student import Student
from app.models.student_import import StudentImport, StudentImportStatus
from app.models.subject import Subject
from app.models.user import User, UserRole

__all__ = [
    "AcademicYear",
    "Section",
    "SectionAdvisorAssignment",
    "Alert",
    "AlertSeverity",
    "AlertStatus",
    "AlertType",
    "AttendanceRecord",
    "AttendanceSource",
    "AttendanceStatus",
    "AuditLog",
    "Camera",
    "CameraStatus",
    "Classroom",
    "Department",
    "FaceEnrollmentStatus",
    "HodAssignment",
    "MonitoringEvent",
    "MonitoringEventStatus",
    "MonitoringEventType",
    "RecognitionEvent",
    "RecognitionStatus",
    "Staff",
    "Student",
    "StudentFaceProfile",
    "StudentImport",
    "StudentImportStatus",
    "Subject",
    "User",
    "UserRole",
]