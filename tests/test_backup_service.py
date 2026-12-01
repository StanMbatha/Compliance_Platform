"""
tests/test_backup_service.py

Uses real SQLite files in pytest's tmp_path -- never the actual dev
database -- since backup/restore is inherently about file operations,
not something the in-memory `session` fixture can exercise.
"""

import sqlite3
from pathlib import Path

from sqlalchemy import create_engine

from app.database import Base
from app import models  # noqa: F401  registers every model
from app.services.backup_service import (
    create_database_backup,
    list_backups,
    restore_database_backup,
    validate_backup,
)


def _make_real_sqlite_file(path: Path) -> None:
    """
    Creates a real .db file on disk with our actual schema, INCLUDING
    the alembic_version table -- Base.metadata.create_all() doesn't
    know about that table (it only exists via a real `alembic upgrade
    head` run), so without adding it here these test databases would
    not match the real production schema that validate_backup() checks
    against.
    """
    test_engine = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(bind=test_engine)
    test_engine.dispose()

    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
    conn.execute("INSERT INTO alembic_version (version_num) VALUES (?)", ("test_version",))
    conn.commit()
    conn.close()


def test_create_database_backup_copies_file_with_timestamped_name(tmp_path):
    source = tmp_path / "source.db"
    _make_real_sqlite_file(source)
    backups_dir = tmp_path / "backups"

    backup_path = create_database_backup(source_path=source, backups_dir=backups_dir)

    assert backup_path.exists()
    assert backup_path.name.startswith("compliance_backup_")
    assert backup_path.read_bytes() == source.read_bytes()


def test_validate_backup_accepts_a_real_database(tmp_path):
    db_path = tmp_path / "valid.db"
    _make_real_sqlite_file(db_path)

    is_valid, _message = validate_backup(db_path)
    assert is_valid is True


def test_validate_backup_rejects_a_file_missing_our_tables(tmp_path):
    db_path = tmp_path / "wrong_shape.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE some_other_table (id INTEGER)")
    conn.commit()
    conn.close()

    is_valid, message = validate_backup(db_path)
    assert is_valid is False
    assert "Missing expected tables" in message


def test_validate_backup_rejects_a_non_sqlite_file(tmp_path):
    not_a_db = tmp_path / "not_a_db.db"
    not_a_db.write_text("this is just plain text, not a database")

    is_valid, _message = validate_backup(not_a_db)
    assert is_valid is False


def test_restore_refuses_an_invalid_backup_and_touches_nothing(tmp_path):
    target = tmp_path / "live.db"
    _make_real_sqlite_file(target)
    original_bytes = target.read_bytes()

    bad_backup = tmp_path / "bad_backup.db"
    bad_backup.write_text("not a real database")

    raised = False
    try:
        restore_database_backup(
            bad_backup, target_path=target, backups_dir=tmp_path / "backups",
        )
    except ValueError:
        raised = True

    assert raised
    assert target.read_bytes() == original_bytes


def test_restore_replaces_target_and_creates_a_safety_backup_first(tmp_path):
    target = tmp_path / "live.db"
    _make_real_sqlite_file(target)

    backup_to_restore = tmp_path / "good_backup.db"
    _make_real_sqlite_file(backup_to_restore)
    conn = sqlite3.connect(backup_to_restore)
    conn.execute(
        "INSERT INTO departments (name, is_active, created_at, updated_at) "
        "VALUES ('Restored Dept', 1, '2024-01-01', '2024-01-01')"
    )
    conn.commit()
    conn.close()

    backups_dir = tmp_path / "backups"
    safety_path = restore_database_backup(
        backup_to_restore, target_path=target, backups_dir=backups_dir,
    )

    assert safety_path.exists()
    assert safety_path.parent == backups_dir
    conn = sqlite3.connect(target)
    names = [row[0] for row in conn.execute("SELECT name FROM departments")]
    conn.close()
    assert "Restored Dept" in names


def test_list_backups_returns_newest_first(tmp_path):
    backups_dir = tmp_path / "backups"
    backups_dir.mkdir()

    older = backups_dir / "compliance_backup_2024-01-01_000000.db"
    newer = backups_dir / "compliance_backup_2024-06-01_000000.db"
    older.write_text("x")
    newer.write_text("x")

    results = list_backups(backups_dir)
    assert results[0] == newer
    assert results[1] == older


def test_list_backups_empty_directory_returns_empty_list(tmp_path):
    assert list_backups(tmp_path / "does_not_exist") == []


def test_backups_with_same_timestamp_preserve_both_versions(tmp_path, monkeypatch):
    from datetime import datetime
    from app.services import backup_service

    class FrozenDatetime:
        @classmethod
        def now(cls):
            return datetime(2026, 11, 1, 12, 0, 0)

    monkeypatch.setattr(backup_service, "datetime", FrozenDatetime)

    source = tmp_path / "source.db"
    backups_dir = tmp_path / "backups"
    _make_real_sqlite_file(source)

    first = create_database_backup(
        source_path=source, backups_dir=backups_dir,
    )
    original_backup_bytes = first.read_bytes()

    with sqlite3.connect(source) as conn:
        conn.execute(
            "INSERT INTO departments "
            "(name, is_active, created_at, updated_at) "
            "VALUES (?, 1, ?, ?)",
            ("New Department", "2026-01-01", "2026-01-01"),
        )

    second = create_database_backup(
        source_path=source, backups_dir=backups_dir,
    )

    assert first != second, "Two backups must not share the same path."
    assert first.read_bytes() == original_backup_bytes
    assert second.read_bytes() == source.read_bytes()
    assert len(list_backups(backups_dir)) == 2

def test_restore_failure_preserves_live_database(tmp_path, monkeypatch):
    """A failed restore must leave the live database unchanged."""
    import pytest
    from app.services import backup_service

    target = tmp_path / "live.db"
    source = tmp_path / "restore_source.db"

    _make_real_sqlite_file(target)
    _make_real_sqlite_file(source)

    original_bytes = target.read_bytes()
    original_copy2 = backup_service.shutil.copy2

    def simulate_failed_copy(src, dst, *args, **kwargs):
        if Path(dst).name.startswith(".restore_"):
            Path(dst).write_bytes(b"PARTIALLY COPIED BACKUP")
            raise OSError("Simulated restore copy failure")
        return original_copy2(src, dst, *args, **kwargs)

    monkeypatch.setattr(
        backup_service.shutil, "copy2", simulate_failed_copy
    )

    with pytest.raises(OSError, match="Simulated restore copy failure"):
        restore_database_backup(
            source,
            target_path=target,
            backups_dir=tmp_path / "backups",
        )

    assert target.read_bytes() == original_bytes



def test_validate_missing_backup_does_not_create_file(tmp_path):
    missing_backup = tmp_path / "missing_backup.db"

    is_valid, message = validate_backup(missing_backup)

    assert is_valid is False
    assert message
    assert not missing_backup.exists(), "Validation created a missing database file."
