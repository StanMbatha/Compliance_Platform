"""
app/services/backup_service.py

Raw SQLite file backup/restore -- the roadmap's Phase 16 checklist.
Distinct from Phase 14's Excel export: that produces a human-readable
copy of the data; this produces an actual restorable database file.

Every function takes explicit paths (source_path, backups_dir,
target_path) rather than reaching for app.config.settings directly,
defaulting to the real database only when the caller doesn't override
it. That's what makes this safely testable against a throwaway
temp-directory database instead of risking the real dev database on
every test run.
"""

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from app.config import settings
from app.database import engine

_EXPECTED_TABLES = {
    "departments", "employees", "users", "compliance_categories",
    "compliance_records", "audit_logs", "alembic_version",
}


def _default_backups_dir() -> Path:
    return settings.database_path.parent / "backups"


def create_database_backup(
    source_path: Path | None = None, backups_dir: Path | None = None,
) -> Path:
    """
    Copies the live database file to a timestamped backup -- the
    timestamp in the filename IS the "backup naming/versioning" the
    roadmap calls for, so backups sort chronologically and never
    collide.
    """
    source_path = Path(source_path) if source_path else settings.database_path
    backups_dir = Path(backups_dir) if backups_dir else _default_backups_dir()
    backups_dir.mkdir(parents=True, exist_ok=True)

    engine.dispose()

    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    counter = 0
    while True:
        suffix = "" if counter == 0 else f"_{counter:06d}"
        backup_path = backups_dir / f"compliance_backup_{timestamp}{suffix}.db"
        try:
            destination = backup_path.open("xb")
        except FileExistsError:
            counter += 1
            continue

        try:
            with destination:
                with source_path.open("rb") as source:
                    shutil.copyfileobj(source, destination)
        except Exception:
            backup_path.unlink(missing_ok=True)
            raise

        return backup_path


def validate_backup(filepath: Path | str) -> tuple[bool, str]:
    """
    Two checks, per the roadmap's "backup validation": SQLite's own
    integrity_check (catches file corruption), and confirming every
    table our app expects is actually present.
    """
    conn = None
    try:
        conn = sqlite3.connect(str(filepath))
        cursor = conn.cursor()

        cursor.execute("PRAGMA integrity_check")
        result = cursor.fetchone()[0]
        if result != "ok":
            return False, f"Integrity check failed: {result}"

        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        actual_tables = {row[0] for row in cursor.fetchall()}
        missing = _EXPECTED_TABLES - actual_tables
        if missing:
            return False, f"Missing expected tables: {', '.join(sorted(missing))}"

        return True, "Backup is valid."
    except sqlite3.DatabaseError as error:
        return False, f"Not a valid SQLite database: {error}"
    finally:
        if conn is not None:
            conn.close()


def restore_database_backup(
    backup_filepath: Path | str, target_path: Path | None = None,
    backups_dir: Path | None = None,
) -> Path:
    """
    Restores a validated backup over the live database. ALWAYS backs
    up the current database first (the returned path), specifically
    so a restore chosen by mistake can itself be undone by restoring
    that safety backup.

    backups_dir lets a caller (chiefly tests) control where that
    safety backup lands.

    Raises ValueError, without touching anything, if the backup fails
    validate_backup().
    """
    target_path = Path(target_path) if target_path else settings.database_path

    is_valid, message = validate_backup(backup_filepath)
    if not is_valid:
        raise ValueError(f"Cannot restore: {message}")

    safety_backup_path = create_database_backup(source_path=target_path, backups_dir=backups_dir)

    import os
    import tempfile

    target_path.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary_name = tempfile.mkstemp(
        prefix=".restore_",
        suffix=".db",
        dir=target_path.parent,
    )
    os.close(fd)
    temporary_path = Path(temporary_name)

    try:
        shutil.copy2(backup_filepath, temporary_path)

        valid, message = validate_backup(temporary_path)
        if not valid:
            raise ValueError(f"Staged restore invalid: {message}")

        engine.dispose()
        os.replace(temporary_path, target_path)
        engine.dispose()
    finally:
        temporary_path.unlink(missing_ok=True)

    return safety_backup_path


def list_backups(backups_dir: Path | None = None) -> list[Path]:
    """Newest first -- what a Restore screen would show to pick from."""
    backups_dir = Path(backups_dir) if backups_dir else _default_backups_dir()
    if not backups_dir.exists():
        return []
    return sorted(backups_dir.glob("compliance_backup_*.db"), reverse=True)


