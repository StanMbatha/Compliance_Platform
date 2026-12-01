"""
app/repositories/audit_log_repository.py

Deliberately does NOT expose update or soft-delete for AuditLog — the
audit trail is append-only per Phase 15's requirement. Note that
BaseRepository.soft_delete() will already raise NotImplementedError
here automatically, since AuditLog has no is_active column; this file
doesn't need to duplicate that protection.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog
from app.repositories.base import BaseRepository


class AuditLogRepository(BaseRepository[AuditLog]):
    def __init__(self) -> None:
        super().__init__(AuditLog)

    def log(
        self,
        session: Session,
        *,
        entity_type: str,
        entity_id: int,
        action: str,
        user_id: int | None = None,
        field_changed: str | None = None,
        old_value: str | None = None,
        new_value: str | None = None,
    ) -> AuditLog:
        """
        Convenience wrapper so callers elsewhere in the app (Phase 15)
        write readable code like:
            audit_log_repository.log(session, entity_type="Employee",
                entity_id=5, action="update", user_id=current_user.id,
                field_changed="department_id", old_value="1", new_value="3")
        instead of calling the generic .create() with a long kwargs list.
        """
        return self.create(
            session,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            user_id=user_id,
            field_changed=field_changed,
            old_value=old_value,
            new_value=new_value,
        )

    def get_by_entity(
        self, session: Session, entity_type: str, entity_id: int
    ) -> list[AuditLog]:
        """Full change history for one specific record, newest first."""
        stmt = (
            select(AuditLog)
            .where(AuditLog.entity_type == entity_type, AuditLog.entity_id == entity_id)
            .order_by(AuditLog.timestamp.desc())
        )
        return list(session.execute(stmt).scalars().all())

    def get_by_user(self, session: Session, user_id: int) -> list[AuditLog]:
        stmt = (
            select(AuditLog)
            .where(AuditLog.user_id == user_id)
            .order_by(AuditLog.timestamp.desc())
        )
        return list(session.execute(stmt).scalars().all())


audit_log_repository = AuditLogRepository()