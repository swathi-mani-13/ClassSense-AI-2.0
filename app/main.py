from fastapi import FastAPI

from app.api.v1.academic_years import router as academic_years_router
from app.api.v1.advisor_assignments import router as advisor_assignments_router
from app.api.v1.alerts import router as alerts_router
from app.api.v1.attendance import router as attendance_router
from app.api.v1.auth import router as auth_router
from app.api.v1.cameras import router as cameras_router
from app.api.v1.classrooms import router as classrooms_router
from app.api.v1.departments import router as departments_router
from app.api.v1.hod_assignments import router as hod_assignments_router
from app.api.v1.monitoring import router as monitoring_router
from app.api.v1.recognition import router as recognition_router
from app.api.v1.sections import router as sections_router
from app.api.v1.staff import router as staff_router
from app.api.v1.student_imports import router as student_imports_router
from app.api.v1.students import router as students_router
from app.api.v1.subjects import router as subjects_router
from app.api.v1.webcam import router as webcam_router
from app.core.config import settings

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION
)

app.include_router(auth_router)
app.include_router(departments_router)
app.include_router(academic_years_router)
app.include_router(sections_router)
# Stage 5: import/face-profile routes MUST be registered before the CRUD
# students router so that static paths like /students/imports and
# /students/import/preview are never swallowed by /students/{student_id}.
app.include_router(student_imports_router)
app.include_router(students_router)
app.include_router(staff_router)
app.include_router(subjects_router)
app.include_router(classrooms_router)
app.include_router(advisor_assignments_router)
app.include_router(hod_assignments_router)
# Stage 6: recognition integration (evidence ingestion for the attendance
# engine owned by another component).
app.include_router(recognition_router)
# Stage 7, 9, 10, 11: cameras, monitoring, alerts, webcam, and attendance endpoints
app.include_router(cameras_router)
app.include_router(monitoring_router)
app.include_router(alerts_router)
app.include_router(webcam_router)
app.include_router(attendance_router)


@app.get("/")
def root():
    return {
        "message": "Attendance Management Backend is running",
        "status": "OK"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }