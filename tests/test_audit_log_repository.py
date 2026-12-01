"""
tests/test_audit_log_repository.py
"""

import pytest

from app.repositories.audit_log_repository import audit_log_repository


def test_log_creates_an_entry(session):
    entry = audit_log_repository.log(
        session, entity_type="Employee", entity_id=1, action="create", user_id=None,
    )
    session.commit()

    assert entry.id is not None
    assert entry.action == "create"


def test_get_by_entity_returns_history_newest_first(session):
    audit_log_repository.log(session, entity_type="Employee", entity_id=7, action="create")
    session.commit()
    audit_log_repository.log(
        session, entity_type="Employee", entity_id=7, action="update",
        field_changed="department_id", old_value="1", new_value="2",
    )
    session.commit()
    # A different entity — should NOT show up in employee 7's history
    audit_log_repository.log(session, entity_type="Employee", entity_id=8, action="create")
    session.commit()

    history = audit_log_repository.get_by_entity(session, "Employee", 7)
    assert len(history) == 2
    assert history[0].action == "update"  # newest first
    assert history[1].action == "create"


def test_soft_delete_is_blocked_for_audit_log(session):
    """
    AuditLog must be append-only — proves the BaseRepository's
    automatic protection actually kicks in for a model with no
    is_active column, without us writing extra code for it.
    """
    entry = audit_log_repository.log(session, entity_type="Employee", entity_id=1, action="create")
    session.commit()

    with pytest.raises(NotImplementedError):
        audit_log_repository.soft_delete(session, entry.id)