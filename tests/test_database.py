"""Tests for database initialisation and schema constraints."""

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.department import Department

ALL_TABLES = {
    "departments",
    "academic_years",
    "sections",
    "users",
    "staff",
    "students",
    "subjects",
    "classrooms",
    "audit_logs",
    "section_advisor_assignments",
    "hod_assignments",
}


def test_all_expected_tables_created(db_engine):
    tables = set(inspect(db_engine).get_table_names())
    assert ALL_TABLES.issubset(tables), (
        f"Missing tables: {ALL_TABLES - tables}"
    )


def test_department_code_unique_constraint_enforced(db_engine):
    session = Session(db_engine)
    try:
        session.add(Department(name="Unique Engineering", code="UNQ"))
        session.commit()

        session.add(Department(name="Duplicate", code="UNQ"))
        with pytest.raises(IntegrityError):
            session.commit()
    finally:
        session.rollback()
        session.close()