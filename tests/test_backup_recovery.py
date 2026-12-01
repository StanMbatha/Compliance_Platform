"""Verify that a restore can be undone using its safety backup."""

import sqlite3
from contextlib import closing

from sqlalchemy import create_engine

from app.database import Base
from app import models  # noqa: F401
from app.services.backup_service import (
    create_database_backup,
    restore_database_backup,
    validate_backup,
)


def test_safety_backup_recovers_data_after_an_unwanted_restore(tmp_path):
    live = tmp_path / "live.db"
    backups = tmp_path / "backups"

    test_engine = create_engine(f"sqlite:///{live}")
    Base.metadata.create_all(bind=test_engine)
    test_engine.dispose()

    with closing(sqlite3.connect(live)) as conn, conn:
        conn.execute(
            "CREATE TABLE alembic_version "
            "(version_num VARCHAR(32) NOT NULL)"
        )
        conn.execute(
            "INSERT INTO alembic_version VALUES ('test_version')"
        )
        conn.execute(
            "INSERT INTO departments "
            "(name, is_active, created_at, updated_at) "
            "VALUES ('Original Department', 1, '2026-01-01', '2026-01-01')"
        )

    older_backup = create_database_backup(live, backups)

    with closing(sqlite3.connect(live)) as conn, conn:
        conn.execute(
            "INSERT INTO departments "
            "(name, is_active, created_at, updated_at) "
            "VALUES ('New Department', 1, '2026-01-02', '2026-01-02')"
        )

    safety_backup = restore_database_backup(
        older_backup, target_path=live, backups_dir=backups,
    )

    assert safety_backup != older_backup
    assert validate_backup(safety_backup)[0] is True

    with closing(sqlite3.connect(live)) as conn, conn:
        names = {row[0] for row in conn.execute("SELECT name FROM departments")}
    assert names == {"Original Department"}

    second_safety_backup = restore_database_backup(
        safety_backup, target_path=live, backups_dir=backups,
    )

    assert second_safety_backup not in {older_backup, safety_backup}

    with closing(sqlite3.connect(live)) as conn, conn:
        names = {row[0] for row in conn.execute("SELECT name FROM departments")}
    assert names == {"Original Department", "New Department"}

