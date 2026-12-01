"""Backup audit tests use the isolated in-memory session fixture."""

import json

import pytest

from app.models import User, UserRole
from app.services.backup_audit import log_backup_event


def test_backup_event_links_the_current_user(session):
    user = User(
        username="backup_admin",
        password_hash="test-only-placeholder",
        role=UserRole.ADMIN,
    )
    session.add(user)
    session.flush()

    entry = log_backup_event(
        session,
        action="backup",
        backup_path="compliance_backup_test.db",
        actor_id=user.id,
        actor_username=user.username,
    )
    session.commit()

    assert entry.action == "backup"
    assert entry.user_id == user.id
    assert entry.entity_type == "Database"
    assert entry.entity_id == 0
    assert entry.new_value == "compliance_backup_test.db"
    assert json.loads(entry.old_value)["username"] == "backup_admin"


@pytest.mark.parametrize("actor_id", [1, 999])
def test_restore_preserves_actor_without_linking_old_user_id(session, actor_id):
    # ID 1 now belongs to somebody else; ID 999 does not exist.
    restored_user = User(
        id=1,
        username="different_person",
        password_hash="test-only-placeholder",
        role=UserRole.VIEWER,
    )
    session.add(restored_user)
    session.flush()

    entry = log_backup_event(
        session,
        action="restore",
        backup_path="older_backup.db",
        actor_id=actor_id,
        actor_username="original_admin",
    )
    session.commit()

    assert entry.action == "restore"
    assert entry.user_id is None
    assert json.loads(entry.old_value) == {
        "user_id": actor_id,
        "username": "original_admin",
    }
    assert entry.new_value == "older_backup.db"
