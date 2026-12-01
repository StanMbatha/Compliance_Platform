"""
tests/conftest.py

Shared pytest fixtures. The key one here is `session`, which gives
every test a completely isolated in-memory SQLite database — never
the real data/compliance.db. Each test gets a fresh, empty schema and
nothing a test does can affect another test or your real data.
"""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app import models  # noqa: F401  ensures every model is registered


@pytest.fixture()
def session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    # Same PRAGMA we use in the real app.database — without this,
    # SQLite silently ignores foreign key constraints, and the whole
    # point of these tests is to prove those constraints work.
    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine)
    db = TestSession()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()