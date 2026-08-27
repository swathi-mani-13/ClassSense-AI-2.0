"""Development-only seed data for testing the three login roles.

.. warning::
    This is NOT production seed data. Passwords here are dummy development
    credentials documented only for local verification. Production user
    provisioning must go through a proper, reviewed admin workflow.

Run manually (dev only)::

    python -m app.seed_dev
"""

from datetime import date

from sqlalchemy import select

from app.core.security import hash_password
from app.database import SessionLocal
from app.models import (
    AcademicYear,
    Department,
    Section,
    SectionAdvisorAssignment,
    Staff,
    User,
    UserRole,
)


def seed_dev() -> None:
    """Create the three development login accounts if they do not exist."""
    db = SessionLocal()
    try:
        aiml = db.scalar(select(Department).where(Department.code == "AI_ML"))
        if aiml is None:
            aiml = Department(name="Artificial Intelligence & ML", code="AI_ML")
            db.add(aiml)
            db.commit()
            db.refresh(aiml)

        cse = db.scalar(select(Department).where(Department.code == "CSE"))
        if cse is None:
            cse = Department(name="Computer Science & Engineering", code="CSE")
            db.add(cse)
            db.commit()
            db.refresh(cse)

        # --- ADMIN (college-wide, no department) ---
        if db.scalar(select(User).where(User.email == "admin@college.edu")) is None:
            db.add(
                User(
                    employee_id="ADMIN001",
                    email="admin@college.edu",
                    full_name="College Administrator",
                    password_hash=hash_password("Admin@123"),
                    role=UserRole.ADMIN,
                    department_id=None,
                )
            )

        # --- HOD for AI & ML ---
        hod = db.scalar(select(User).where(User.email == "hod.aiml@college.edu"))
        if hod is None:
            hod = User(
                employee_id="HODAIML01",
                email="hod.aiml@college.edu",
                full_name="HOD AI & ML",
                password_hash=hash_password("Hod@123"),
                role=UserRole.HOD,
                department_id=aiml.id,
            )
            db.add(hod)
            db.commit()
            db.refresh(hod)
            db.add(
                Staff(
                    user_id=hod.id,
                    staff_id="THODAIML",
                    department_id=aiml.id,
                    designation="Head of Department",
                )
            )

        # --- CLASS_ADVISOR for AI & ML ---
        ca = db.scalar(select(User).where(User.email == "ca.aiml@college.edu"))
        if ca is None:
            ca = User(
                employee_id="T23CA01",
                email="ca.aiml@college.edu",
                full_name="Class Advisor AI & ML",
                password_hash=hash_password("Ca@123"),
                role=UserRole.CLASS_ADVISOR,
                department_id=aiml.id,
            )
            db.add(ca)
            db.commit()
            db.refresh(ca)
            db.add(Staff(user_id=ca.id, staff_id="T23CA01", department_id=aiml.id))

            # Provide one assigned section so Class Advisor isolation can be
            # verified against a real assignment.
            year = db.scalar(select(AcademicYear).where(AcademicYear.name == "2026-2027"))
            if year is None:
                year = AcademicYear(name="2026-2027", start_date=date(2026, 6, 1), end_date=date(2027, 5, 31))
                db.add(year)
                db.commit()
                db.refresh(year)

            section = db.scalar(select(Section).where(Section.name == "2nd Year AI & ML A"))
            if section is None:
                section = Section(
                    name="2nd Year AI & ML A",
                    year_level=2,
                    department_id=aiml.id,
                    academic_year_id=year.id,
                )
                db.add(section)
                db.commit()
                db.refresh(section)

            db.add(
                SectionAdvisorAssignment(
                    user_id=ca.id,
                    section_id=section.id,
                    department_id=aiml.id,
                    assignment_label="Class Advisor 2nd Year A",
                )
            )

        db.commit()
        print("Development seed accounts ensured:")
        print("  ADMIN         : admin@college.edu / Admin@123")
        print("  HOD           : hod.aiml@college.edu / Hod@123")
        print("  CLASS_ADVISOR : ca.aiml@college.edu / Ca@123")
    finally:
        db.close()


if __name__ == "__main__":
    seed_dev()