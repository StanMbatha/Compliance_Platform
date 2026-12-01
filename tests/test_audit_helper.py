"""
tests/test_audit_helper.py
"""

from app.models import UserRole
from app.repositories.audit_log_repository import audit_log_repository
from app.services.auth_service import register_user
from app.services.audit_helper import log_creation, log_field_changes, log_status_change


def _make_user(session, username="audituser"):
    user = register_user(session, username, "Safe1234", UserRole.ADMIN)
    session.commit()
    return user.id


def test_log_creation_records_correct_action(session):
    user_id = _make_user(session)
    log_creation(session, entity_type="Employee", entity_id=1, user_id=user_id)
    session.commit()

    history = audit_log_repository.get_by_entity(session, "Employee", 1)
    assert len(history) == 1
    assert history[0].action == "create"
    assert history[0].user_id == user_id


def test_log_field_changes_only_logs_actual_differences(session):
    user_id = _make_user(session)
    before = {"first_name": "Alice", "last_name": "Smith", "occupation": "Operator"}
    after = {"first_name": "Alice", "last_name": "Jones", "occupation": "Operator"}

    log_field_changes(session, "Employee", 1, before, after, user_id=user_id)
    session.commit()

    history = audit_log_repository.get_by_entity(session, "Employee", 1)
    assert len(history) == 1  # only last_name actually changed
    assert history[0].field_changed == "last_name"
    assert history[0].old_value == "Smith"
    assert history[0].new_value == "Jones"


def test_log_field_changes_logs_multiple_changed_fields_separately(session):
    user_id = _make_user(session)
    before = {"first_name": "Bob", "occupation": "Driver"}
    after = {"first_name": "Robert", "occupation": "Operator"}

    log_field_changes(session, "Employee", 2, before, after, user_id=user_id)
    session.commit()

    history = audit_log_repository.get_by_entity(session, "Employee", 2)
    assert len(history) == 2
    changed_fields = {h.field_changed for h in history}
    assert changed_fields == {"first_name", "occupation"}


def test_log_field_changes_handles_none_values(session):
    user_id = _make_user(session)
    before = {"occupation": None}
    after = {"occupation": "Operator"}

    log_field_changes(session, "Employee", 3, before, after, user_id=user_id)
    session.commit()

    history = audit_log_repository.get_by_entity(session, "Employee", 3)
    assert history[0].old_value is None
    assert history[0].new_value == "Operator"


def test_log_status_change_records_correct_action(session):
    user_id = _make_user(session)
    log_status_change(session, "Employee", 4, action="deactivate", user_id=user_id)
    session.commit()

    history = audit_log_repository.get_by_entity(session, "Employee", 4)
    assert len(history) == 1
    assert history[0].action == "deactivate"


def test_log_creation_allows_null_user_for_system_actions(session):
    """
    user_id is nullable by design (Phase 6) -- system-generated events
    like an automated import should be loggable without a human user.
    """
    log_creation(session, entity_type="Employee", entity_id=5, user_id=None)
    session.commit()

    history = audit_log_repository.get_by_entity(session, "Employee", 5)
    assert history[0].user_id is None