"""SQLAlchemy 2.0 database foundation.

Provides the shared engine, session factory, declarative base and the
FastAPI dependency used by route handlers to obtain a database session.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# SQLite is single-threaded by default; allow the session to be shared
# across threads (FastAPI) by disabling SQLAlchemy's same-thread check.
_connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=_connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """Declarative base for all ORM models to inherit from."""


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session and guarantee it is closed afterwards.

    Used as a FastAPI dependency::

        def read_item(db: Session = Depends(get_db)) -> ...:
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
