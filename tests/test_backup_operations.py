"""Tests for permission checks and audited backup creation."""

from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.models import AuditLog, User, UserRole
from app.services import backup_operations as operations
from app.services.auth_service import AuthorizationError


def _configure(monkeypatch, session, tmp_path, role):
    user = User(
        username="backup_operator",
        password_hash="test-only-placeholder",
        role=role,
        is_active=True,
    )
    session.add(user)
    session.flush()

    actor = SimpleNamespace(
        id=user.id, username=user.username, role=role, is_active=True,
    )
    monkeypatch.setattr(
        operations.AuthSession, "get_current_user", lambda: actor,
    )

    @contextmanager
    def test_session():
        yield session
        session.flush()

    monkeypatch.setattr(operations, "get_session", test_session)

    backup_path = tmp_path / "test_backup.db"

    def fake_backup():
        backup_path.write_bytes(b"test backup")
        return backup_path

    monkeypatch.setattr(operations, "create_database_backup", fake_backup)
    return actor, backup_path


def test_admin_backup_writes_audit_entry(session, tmp_path, monkeypatch):
    actor, backup_path = _configure(
        monkeypatch, session, tmp_path, UserRole.ADMIN,
    )

    assert operations.create_audited_backup() == backup_path
    entry = session.execute(select(AuditLog)).scalar_one()
    assert entry.action == "backup"
    assert entry.user_id == actor.id
    assert entry.new_value == backup_path.name


@pytest.mark.parametrize("role", [UserRole.EDITOR, UserRole.VIEWER])
def test_non_admin_cannot_create_backup(session, tmp_path, monkeypatch, role):
    _actor, backup_path = _configure(
        monkeypatch, session, tmp_path, role,
    )

    with pytest.raises(AuthorizationError):
        operations.create_audited_backup()

    assert not backup_path.exists()
    assert session.execute(select(AuditLog)).scalars().all() == []


def test_audit_failure_reports_that_backup_exists(session, tmp_path, monkeypatch):
    _actor, backup_path = _configure(
        monkeypatch, session, tmp_path, UserRole.ADMIN,
    )

    def fail_audit(*args, **kwargs):
        raise RuntimeError("Simulated audit failure")

    monkeypatch.setattr(operations, "log_backup_event", fail_audit)

    with pytest.raises(operations.BackupAuditError) as error:
        operations.create_audited_backup()

    assert backup_path.exists()
    assert error.value.backup_path == backup_path
    assert "Backup created" in str(error.value)
