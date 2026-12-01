"""
app/services/audit_helper.py

Thin convenience layer over AuditLogRepository (Phase 7), used by the
UI forms to record who changed what. This is where "Field changed,
Old value, New value" from the roadmap's Phase 15 checklist actually
gets computed -- callers pass a plain "before" and "after" dict of the
fields they're saving, and this diffs them, logging one row per
changed field rather than one vague "something changed" row.
"""

from sqlalchemy.orm import Session

from app.repositories.audit_log_repository import audit_log_repository


def log_creation(session: Session, entity_type: str, entity_id: int, user_id: int | None) -> None:
    audit_log_repository.log(
        session, entity_type=entity_type, entity_id=entity_id, action="create", user_id=user_id,
    )


def log_field_changes(
    session: Session,
    entity_type: str,
    entity_id: int,
    before: dict,
    after: dict,
    user_id: int | None,
) -> None:
    """
    Logs one audit row PER CHANGED FIELD -- comparing only the keys
    present in `before` (the caller decides which fields are worth
    tracking; e.g. timestamps like updated_at are deliberately left
    out by not including them in the dicts passed in).
    """
    for field, old_value in before.items():
        new_value = after.get(field)
        if old_value == new_value:
            continue
        audit_log_repository.log(
            session,
            entity_type=entity_type,
            entity_id=entity_id,
            action="update",
            user_id=user_id,
            field_changed=field,
            old_value=None if old_value is None else str(old_value),
            new_value=None if new_value is None else str(new_value),
        )


def log_status_change(
    session: Session, entity_type: str, entity_id: int, action: str, user_id: int | None,
) -> None:
    """For deactivate/reactivate actions, where there's no field diff to show."""
    audit_log_repository.log(
        session, entity_type=entity_type, entity_id=entity_id, action=action, user_id=user_id,
    )
