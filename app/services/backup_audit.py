"""Audit entries for completed backup and restore operations."""

import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.repositories.audit_log_repository import audit_log_repository


def log_backup_event(
    session: Session,
    *,
    action: str,
    backup_path: Path | str,
    actor_id: int,
    actor_username: str,
):
    """Caller commits the transaction after recording a completed operation."""
    if action not in {"backup", "restore"}:
        raise ValueError("Action must be backup or restore.")

    actor_snapshot = json.dumps(
        {"user_id": actor_id, "username": actor_username},
        ensure_ascii=False,
    )
    filename = Path(backup_path).name

    if len(actor_snapshot) > 500 or len(filename) > 500:
        raise ValueError("Backup audit details exceed the supported length.")

    # A restored database may have no matching user, or may reuse the ID.
    linked_user_id = actor_id if action == "backup" else None

    return audit_log_repository.log(
        session,
        entity_type="Database",
        entity_id=0,
        action=action,
        user_id=linked_user_id,
        field_changed="backup_file",
        old_value=actor_snapshot,
        new_value=filename,
    )
