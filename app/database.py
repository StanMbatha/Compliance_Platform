"""
app/database.py

Owns the SQLAlchemy engine and session lifecycle. This is the ONLY file
that should create an Engine. Models (Phase 6, Step 2) import `Base`
from here; repositories (Phase 7) import `get_session` from here.
"""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import MetaData, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

# SQLite's Alembic "batch mode" (needed because SQLite can't ALTER
# constraints directly — see migrations/env.py) rebuilds the whole
# table under the hood, and that rebuild needs every constraint to
# have an explicit name. Without this convention, SQLAlchemy leaves
# constraints created via unique=True unnamed, which breaks any future
# migration that needs to alter that table in batch mode.
_NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base class every ORM model (Employee, Department, etc.) inherits from."""
    metadata = MetaData(naming_convention=_NAMING_CONVENTION)


engine = create_engine(
    settings.database_url,
    echo=settings.sql_echo,       # prints raw SQL when SQL_ECHO=True, useful while debugging
    connect_args={"check_same_thread": False},  # needed for a desktop UI using SQLite
)


@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """
    SQLite ignores foreign key constraints unless this pragma is set on
    every single connection. Without this, deleting a Department that
    still has Employees pointing at it would silently succeed instead
    of being blocked — a real data-integrity risk for compliance data.
    """
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """
    Standard "unit of work" pattern: commits if the block succeeds,
    rolls back if anything raises, and always closes the session.

    Usage:
        with get_session() as session:
            session.add(some_employee)
            # commit happens automatically on successful exit
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db() -> None:
    """
    Creates all tables that don't exist yet, based on the models
    registered against Base. Once we introduce Alembic later in this
    phase, this becomes a fallback for local dev only — Alembic
    migrations become the real source of truth for schema changes.
    """
    # Models must be imported here (not at module top) so that they've
    # registered themselves with Base.metadata before create_all runs.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)