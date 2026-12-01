"""Permission-checked backup operations for the desktop UI."""

from pathlib import Path

from app.database import get_session
from app.services.auth_service import (
    AuthSession,
    AuthorizationError,
    Permission,
    require_permission,
)
from app.services.backup_audit import log_backup_event
from app.services.backup_service import create_database_backup


class BackupAuditError(RuntimeError):
    """The backup exists, but its audit entry could not be saved."""

    def __init__(self, backup_path: Path):
        self.backup_path = backup_path
        super().__init__(
            f"Backup created at {backup_path}, but the audit entry "
            "could not be saved."
        )


def create_audited_backup() -> Path:
    actor = AuthSession.get_current_user()
    if actor is None:
        raise AuthorizationError("Please log in before creating a backup.")

    require_permission(actor, Permission.BACKUP_RESTORE)

    # Finish copying before opening the audit transaction.
    backup_path = create_database_backup()

    try:
        with get_session() as session:
            log_backup_event(
                session,
                action="backup",
                backup_path=backup_path,
                actor_id=actor.id,
                actor_username=actor.username,
            )
    except Exception as error:
        raise BackupAuditError(backup_path) from error

    return backup_path


from app.services.backup_service import restore_database_backup


class RestoreAuditError(RuntimeError):
    """Restoration completed, but its audit entry could not be saved."""

    def __init__(self, safety_backup_path: Path):
        self.safety_backup_path = safety_backup_path
        super().__init__(
            "Database restored, but the audit entry could not be saved. "
            f"Safety backup: {safety_backup_path}. Restart the application."
        )


def restore_audited_backup(backup_path: Path | str) -> Path:
    actor = AuthSession.get_current_user()
    if actor is None:
        raise AuthorizationError("Please log in before restoring a backup.")

    require_permission(actor, Permission.BACKUP_RESTORE)

    # Capture plain values before replacing the database.
    actor_id = actor.id
    actor_username = actor.username

    try:
        # No audit session is open while the database is replaced.
        safety_path = restore_database_backup(backup_path)

        try:
            with get_session() as session:
                log_backup_event(
                    session,
                    action="restore",
                    backup_path=backup_path,
                    actor_id=actor_id,
                    actor_username=actor_username,
                )
        except Exception as error:
            raise RestoreAuditError(safety_path) from error

        return safety_path
    finally:
        # The previous account/permissions may no longer be valid.
        AuthSession.logout()
