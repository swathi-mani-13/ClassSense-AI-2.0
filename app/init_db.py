"""Development-only database initialisation.

This module imports all models so that they are registered on
``Base.metadata``, creates every missing table, and applies *idempotent*
development migrations that preserve existing data (Stage 2/3 data is kept).

It is NOT wired into application startup on purpose: production or real
startup should apply schema changes through migrations (e.g. Alembic).
Run it manually for development:

    python -m app.init_db
"""

from sqlalchemy import inspect, text

from app import models  # noqa: F401  (registers all models on Base.metadata)
from app.core.config import settings
from app.database import Base, engine


def _column_names(inspector, table: str) -> set[str]:
    return {c["name"] for c in inspector.get_columns(table)}


def _add_column(conn, table: str, column: str, ddl: str) -> None:
    """Idempotently add a column if it does not exist yet."""
    inspector = inspect(engine)
    if table in set(inspector.get_table_names()):
        if column not in _column_names(inspector, table):
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))


def _run_rebuild(statements: list[str]) -> None:
    """Run DDL/DML statements with FK enforcement disabled (autocommit).

    Required for SQLite table rebuilds where a rebuilt table is a parent of
    another table (e.g. ``academic_years`` is referenced by ``sections``).
    ``PRAGMA foreign_keys`` is a no-op inside a transaction, so these run on an
    autocommit connection.
    """
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
        for statement in statements:
            conn.exec_driver_sql(statement)
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")


def _apply_development_migrations() -> None:
    """Idempotent, non-destructive schema migrations for the development DB."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())

    if "departments" in tables and "description" not in _column_names(inspector, "departments"):
        with engine.begin() as conn:
            _add_column(conn, "departments", "description", "VARCHAR(500)")

    # --- academic_years: years -> date columns + is_current + timestamps ---
    if "academic_years" in tables:
        cols = _column_names(inspector, "academic_years")
        with engine.begin() as conn:
            if "start_date" not in cols:
                _add_column(conn, "academic_years", "start_date", "DATE")
                conn.execute(
                    text(
                        "UPDATE academic_years SET start_date = date(start_year || '-01-01')"
                    )
                )
            if "end_date" not in cols:
                _add_column(conn, "academic_years", "end_date", "DATE")
                conn.execute(
                    text("UPDATE academic_years SET end_date = date(end_year || '-12-31')")
                )
            _add_column(conn, "academic_years", "is_current", "BOOLEAN DEFAULT 0")
            _add_column(
                conn,
                "academic_years",
                "created_at",
                "DATETIME",
            )
            _add_column(
                conn,
                "academic_years",
                "updated_at",
                "DATETIME",
            )
            # Backfill date values for rows created before the date columns existed.
            # Only possible while the legacy year columns are still present.
            if "start_year" in cols:
                conn.execute(
                    text(
                        "UPDATE academic_years SET start_date = date(start_year || '-01-01') "
                        "WHERE start_date IS NULL"
                    )
                )
                conn.execute(
                    text(
                        "UPDATE academic_years SET end_date = date(end_year || '-12-31') "
                        "WHERE end_date IS NULL"
                    )
                )
        inspector = inspect(engine)  # refresh

    # --- academic_years rebuild: drop legacy NOT NULL start_year/end_year ---
    acad_cols = {
        c["name"]: c
        for c in inspect(engine).get_columns("academic_years")
    } if "academic_years" in tables else {}
    needs_acad_rebuild = (
        "start_year" in acad_cols
        or (acad_cols.get("created_at", {}).get("default") is None)
    )
    if "academic_years" in tables and needs_acad_rebuild:
        _run_rebuild(
            [
                """
                                CREATE TABLE academic_years_new (
                    id INTEGER NOT NULL PRIMARY KEY,
                    name VARCHAR(50) NOT NULL,
                    start_date DATE NOT NULL,
                    end_date DATE NOT NULL,
                    is_current BOOLEAN DEFAULT 0,
                    is_active BOOLEAN DEFAULT 1,
                    created_at DATETIME DEFAULT (datetime('now')),
                    updated_at DATETIME DEFAULT (datetime('now'))
                )
                """,
                """
                INSERT INTO academic_years_new
                    (id, name, start_date, end_date, is_current, is_active)
                SELECT id, name, start_date, end_date, is_current, is_active
                FROM academic_years
                """,
                "DROP TABLE academic_years",
                "ALTER TABLE academic_years_new RENAME TO academic_years",
                "CREATE UNIQUE INDEX ix_academic_years_name ON academic_years (name)",
            ]
        )

    # --- backfill NULL timestamps left by earlier rebuilds ---
    with engine.begin() as conn:
        for table in (
            "academic_years",
            "staff",
            "sections",
            "subjects",
            "classrooms",
            "section_advisor_assignments",
        ):
            if table in tables and "created_at" in _column_names(inspect(engine), table):
                conn.execute(
                    text(
                        f"UPDATE {table} SET created_at = datetime('now') "
                        "WHERE created_at IS NULL"
                    )
                )
                if "updated_at" in _column_names(inspect(engine), table):
                    conn.execute(
                        text(
                            f"UPDATE {table} SET updated_at = datetime('now') "
                            "WHERE updated_at IS NULL"
                        )
                    )

    # --- staff: rebuild to make user_id nullable and add name/email/timestamps ---
    if "staff" in tables:
        cols = _column_names(inspector, "staff")
        user_id_col = next(
            (c for c in inspector.get_columns("staff") if c["name"] == "user_id"), None
        )
        needs_rebuild = (
            not {"name", "email", "created_at", "updated_at"}.issubset(cols)
            or (user_id_col is not None and not user_id_col.get("nullable", True))
        )
        if needs_rebuild:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        """
                        CREATE TABLE staff_new (
                            id INTEGER NOT NULL PRIMARY KEY,
                            user_id INTEGER,
                            staff_id VARCHAR(50) NOT NULL,
                            name VARCHAR(150),
                            email VARCHAR(255),
                            department_id INTEGER,
                            designation VARCHAR(150),
                            phone VARCHAR(20),
                            is_active BOOLEAN DEFAULT 1,
                            created_at DATETIME DEFAULT (datetime('now')),
                            updated_at DATETIME DEFAULT (datetime('now'))
                        )
                        """
                    )
                )
                conn.execute(
                    text(
                        """
                        INSERT INTO staff_new
                            (id, user_id, staff_id, department_id, designation, phone, is_active)
                        SELECT id, user_id, staff_id, department_id, designation, phone, is_active
                        FROM staff
                        """
                    )
                )
                conn.execute(text("DROP TABLE staff"))
                conn.execute(text("ALTER TABLE staff_new RENAME TO staff"))
                conn.execute(text("CREATE UNIQUE INDEX ix_staff_user_id ON staff (user_id)"))
                conn.execute(text("CREATE UNIQUE INDEX ix_staff_staff_id ON staff (staff_id)"))
                conn.execute(text("CREATE INDEX ix_staff_department_id ON staff (department_id)"))
                conn.execute(text("CREATE INDEX ix_staff_email ON staff (email)"))
            inspector = inspect(engine)  # refresh
# --- sections / subjects / classrooms: timestamps ---
    for table in ("sections", "subjects", "classrooms"):
        if table in tables:
            with engine.begin() as conn:
                _add_column(
                    conn,
                    table,
                    "created_at",
                    "DATETIME",
                )
                _add_column(
                    conn,
                    table,
                    "updated_at",
                    "DATETIME",
                )
            inspector = inspect(engine)

    # --- students: academic_year_id ---
    if "students" in tables:
        with engine.begin() as conn:
            _add_column(conn, "students", "academic_year_id", "INTEGER")
        if "academic_year_id" in _column_names(inspect(engine), "students"):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_students_academic_year_id "
                        "ON students (academic_year_id)"
                    )
                )

    # --- section_advisor_assignments: created_at ---
    if "section_advisor_assignments" in tables:
        with engine.begin() as conn:
            _add_column(conn, "section_advisor_assignments", "created_at", "DATETIME")


def init_db() -> None:
    """Create any missing tables and apply safe development migrations."""
    Base.metadata.create_all(bind=engine)
    _apply_development_migrations()
    _apply_stage5_migrations()
    _apply_stage6_migrations()
    _apply_stage9_migrations()
    _apply_stage11_migrations()
    _apply_stage12_migrations()
    print(f"Database tables ensured on: {settings.DATABASE_URL}")


def _apply_stage6_migrations() -> None:
    """Idempotent Stage 6 migration: recognition_events table."""
    inspector = inspect(engine)
    if "recognition_events" in set(inspector.get_table_names()):
        return
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS recognition_events (
                    id INTEGER NOT NULL PRIMARY KEY,
                    student_fk INTEGER REFERENCES students(id),
                    student_id VARCHAR(50),
                    student_name VARCHAR(150),
                    confidence FLOAT,
                    camera_id VARCHAR(64),
                    section_id INTEGER REFERENCES sections(id),
                    department_id INTEGER REFERENCES departments(id),
                    status VARCHAR(20) NOT NULL DEFAULT 'UNKNOWN',
                    duplicate BOOLEAN NOT NULL DEFAULT 0,
                    submitted_by INTEGER REFERENCES users(id),
                    recognized_at DATETIME,
                    created_at DATETIME DEFAULT (datetime('now'))
                )
                """
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_recognition_events_student_fk "
                "ON recognition_events (student_fk)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_recognition_events_student_id "
                "ON recognition_events (student_id)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_recognition_events_department_id "
                "ON recognition_events (department_id)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_recognition_events_section_id "
                "ON recognition_events (section_id)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_recognition_events_created_at "
                "ON recognition_events (created_at)"
            )
        )


def _apply_stage5_migrations() -> None:
    """Idempotent Stage 5 migrations: student_imports + student_face_profiles."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())

    # Both tables are created by create_all() via the new models; the
    # migration here only handles the case where they existed in a partial
    # state before the models were fully registered (shouldn't happen in
    # practice, but keeps things safe for re-runs).
    if "student_face_profiles" not in tables:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS student_face_profiles (
                        id INTEGER NOT NULL PRIMARY KEY,
                        student_id INTEGER NOT NULL REFERENCES students(id),
                        image_path VARCHAR(500) NOT NULL,
                        status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
                        original_file_name VARCHAR(255),
                        created_at DATETIME DEFAULT (datetime('now')),
                        updated_at DATETIME DEFAULT (datetime('now')),
                        UNIQUE (student_id)
                    )
                    """
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_student_face_profiles_student_id "
                    "ON student_face_profiles (student_id)"
                )
            )

    if "student_imports" not in tables:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS student_imports (
                        id INTEGER NOT NULL PRIMARY KEY,
                        uploaded_by INTEGER NOT NULL REFERENCES users(id),
                        department_id INTEGER REFERENCES departments(id),
                        file_name VARCHAR(255),
                        file_type VARCHAR(10),
                        total_rows INTEGER NOT NULL DEFAULT 0,
                        valid_rows INTEGER NOT NULL DEFAULT 0,
                        imported_rows INTEGER NOT NULL DEFAULT 0,
                        failed_rows INTEGER NOT NULL DEFAULT 0,
                        status VARCHAR(20) NOT NULL DEFAULT 'PREVIEWED',
                        created_at DATETIME DEFAULT (datetime('now')),
                        completed_at DATETIME
                    )
                    """
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_student_imports_uploaded_by "
                    "ON student_imports (uploaded_by)"
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_student_imports_department_id "
                    "ON student_imports (department_id)"
                )
            )


def _apply_stage9_migrations() -> None:
    """Idempotent Stage 9 migration: monitoring_events and alerts tables."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "monitoring_events" not in tables:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS monitoring_events (
                        id INTEGER NOT NULL PRIMARY KEY,
                        camera_id VARCHAR(100),
                        camera_fk INTEGER REFERENCES cameras(id),
                        student_id INTEGER REFERENCES students(id),
                        student_code VARCHAR(50),
                        section_id INTEGER REFERENCES sections(id),
                        department_id INTEGER REFERENCES departments(id),
                        event_type VARCHAR(50) NOT NULL,
                        event_time DATETIME NOT NULL DEFAULT (datetime('now')),
                        confidence FLOAT,
                        status VARCHAR(20) NOT NULL DEFAULT 'NORMAL',
                        details VARCHAR(500),
                        metadata_json VARCHAR(1000),
                        created_at DATETIME DEFAULT (datetime('now'))
                    )
                    """
                )
            )
    if "alerts" not in tables:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS alerts (
                        id INTEGER NOT NULL PRIMARY KEY,
                        alert_type VARCHAR(50) NOT NULL,
                        severity VARCHAR(20) NOT NULL DEFAULT 'WARNING',
                        status VARCHAR(20) NOT NULL DEFAULT 'OPEN',
                        camera_id VARCHAR(100),
                        camera_fk INTEGER REFERENCES cameras(id),
                        student_id INTEGER REFERENCES students(id),
                        section_id INTEGER REFERENCES sections(id),
                        department_id INTEGER REFERENCES departments(id),
                        message VARCHAR(500) NOT NULL,
                        created_at DATETIME DEFAULT (datetime('now')),
                        acknowledged_at DATETIME,
                        resolved_at DATETIME,
                        acknowledged_by INTEGER REFERENCES users(id),
                        resolved_by INTEGER REFERENCES users(id)
                    )
                    """
                )
            )


def _apply_stage11_migrations() -> None:
    """Idempotent Stage 11 migration: attendance_records table."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "attendance_records" not in tables:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS attendance_records (
                        id INTEGER NOT NULL PRIMARY KEY,
                        student_id INTEGER NOT NULL REFERENCES students(id),
                        student_code VARCHAR(50) NOT NULL,
                        attendance_date DATE NOT NULL,
                        marked_at DATETIME NOT NULL DEFAULT (datetime('now')),
                        status VARCHAR(20) NOT NULL DEFAULT 'PRESENT',
                        source VARCHAR(30) NOT NULL DEFAULT 'FACE_RECOGNITION',
                        camera_id VARCHAR(100),
                        monitoring_event_id INTEGER REFERENCES monitoring_events(id),
                        section_id INTEGER REFERENCES sections(id),
                        department_id INTEGER REFERENCES departments(id),
                        remarks VARCHAR(255),
                        created_at DATETIME DEFAULT (datetime('now')),
                        updated_at DATETIME DEFAULT (datetime('now')),
                        CONSTRAINT uq_student_daily_attendance UNIQUE (student_id, attendance_date)
                    )
                    """
                )
            )


def _apply_stage12_migrations() -> None:
    """Idempotent Stage 12 migration: camera_context columns on cameras and attendance_records."""
    with engine.begin() as conn:
        _add_column(conn, "cameras", "camera_context", "VARCHAR(50) DEFAULT 'ENTRANCE'")
        _add_column(conn, "attendance_records", "camera_context", "VARCHAR(50)")


if __name__ == "__main__":
    init_db()