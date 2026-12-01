"""Restore orchestration tests; no real database files are replaced."""

from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.models import UserRole
from app.services import backup_operations as operations
from app.services.auth_service import AuthorizationError


def _configure(monkeypatch, tmp_path, role=UserRole.ADMIN):
    actor = None if role is None else SimpleNamespace(
        id=42, username="original_admin", role=role, is_active=True,
    )
    monkeypatch.setattr(
        operations.AuthSession, "get_current_user", lambda: actor,
    )

    logout = Mock()
    monkeypatch.setattr(operations.AuthSession, "logout", logout)

    safety_path = tmp_path / "safety.db"
    restore = Mock(return_value=safety_path)
    monkeypatch.setattr(operations, "restore_database_backup", restore)

    audit = Mock()
    monkeypatch.setattr(operations, "log_backup_event", audit)

    @contextmanager
    def fake_session():
        yield object()

    monkeypatch.setattr(operations, "get_session", fake_session)
    return restore, audit, logout, safety_path


def test_successful_restore_logs_actor_and_clears_session(monkeypatch, tmp_path):
    restore, audit, logout, safety_path = _configure(monkeypatch, tmp_path)
    selected = tmp_path / "selected.db"

    result = operations.restore_audited_backup(selected)

    assert result == safety_path
    restore.assert_called_once_with(selected)
    audit.assert_called_once()
    assert audit.call_args.kwargs == {
        "action": "restore",
        "backup_path": selected,
        "actor_id": 42,
        "actor_username": "original_admin",
    }
    logout.assert_called_once_with()


@pytest.mark.parametrize("role", [None, UserRole.EDITOR, UserRole.VIEWER])
def test_unauthorised_restore_does_not_touch_database(monkeypatch, tmp_path, role):
    restore, audit, logout, _safety = _configure(monkeypatch, tmp_path, role)

    with pytest.raises(AuthorizationError):
        operations.restore_audited_backup(tmp_path / "selected.db")

    restore.assert_not_called()
    audit.assert_not_called()
    logout.assert_not_called()


def test_restore_audit_failure_reports_safety_backup(monkeypatch, tmp_path):
    _restore, audit, logout, safety_path = _configure(monkeypatch, tmp_path)
    audit.side_effect = RuntimeError("Simulated audit failure")

    with pytest.raises(operations.RestoreAuditError) as error:
        operations.restore_audited_backup(tmp_path / "selected.db")

    assert error.value.safety_backup_path == safety_path
    assert "Database restored" in str(error.value)
    logout.assert_called_once_with()


def test_restore_failure_is_not_logged_as_success(monkeypatch, tmp_path):
    restore, audit, logout, _safety = _configure(monkeypatch, tmp_path)
    restore.side_effect = OSError("Simulated restore failure")

    with pytest.raises(OSError, match="Simulated restore failure"):
        operations.restore_audited_backup(tmp_path / "selected.db")

    audit.assert_not_called()
    logout.assert_called_once_with()
