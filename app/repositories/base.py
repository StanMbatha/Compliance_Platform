"""
app/repositories/base.py

Generic CRUD operations shared by every repository. A specific
repository (e.g. DepartmentRepository) inherits from this and only
adds methods that are actually specific to that entity (like
"get_by_name" or "search_by_department").

Nothing in this file is mining-platform-specific — it would work
unchanged for any SQLAlchemy model with an `id` and `is_active` column.
"""

from typing import Generic, Type, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    def __init__(self, model: Type[ModelType]) -> None:
        self.model = model

    def get_by_id(self, session: Session, id: int) -> ModelType | None:
        return session.get(self.model, id)

    def get_all(self, session: Session, include_inactive: bool = False) -> list[ModelType]:
        """
        Returns active records by default. Pass include_inactive=True
        to also see soft-deleted / deactivated rows — useful for an
        Admin screen that needs to reactivate something, for example.
        """
        stmt = select(self.model)
        if not include_inactive and hasattr(self.model, "is_active"):
            stmt = stmt.where(self.model.is_active == True)  # noqa: E712
        return list(session.execute(stmt).scalars().all())

    def create(self, session: Session, **fields) -> ModelType:
        """
        Creates and flushes (not commits) a new record, so the caller
        can see the generated id immediately while still controlling
        the transaction boundary (the `with get_session()` block).
        """
        instance = self.model(**fields)
        session.add(instance)
        session.flush()
        return instance

    def update(self, session: Session, id: int, **fields) -> ModelType | None:
        instance = self.get_by_id(session, id)
        if instance is None:
            return None
        for key, value in fields.items():
            setattr(instance, key, value)
        session.flush()
        return instance

    def soft_delete(self, session: Session, id: int) -> bool:
        """
        Deactivates rather than deletes, per the Phase 3 requirement
        that we never lose historical compliance data. Returns False
        if the model has no is_active column at all (e.g. AuditLog,
        which should never be "deleted" through this layer).
        """
        if not hasattr(self.model, "is_active"):
            raise NotImplementedError(
                f"{self.model.__name__} does not support soft delete."
            )
        instance = self.get_by_id(session, id)
        if instance is None:
            return False
        instance.is_active = False
        session.flush()
        return True

    def reactivate(self, session: Session, id: int) -> bool:
        instance = self.get_by_id(session, id)
        if instance is None:
            return False
        instance.is_active = True
        session.flush()
        return True