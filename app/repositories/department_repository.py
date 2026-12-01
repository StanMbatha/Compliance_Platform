"""
app/repositories/department_repository.py
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Department
from app.repositories.base import BaseRepository


class DepartmentRepository(BaseRepository[Department]):
    def __init__(self) -> None:
        super().__init__(Department)

    def get_by_name(self, session: Session, name: str) -> Department | None:
        stmt = select(Department).where(Department.name == name)
        return session.execute(stmt).scalar_one_or_none()

    def search(self, session: Session, query: str) -> list[Department]:
        """Case-insensitive partial match, for the Phase 17 search bar."""
        stmt = select(Department).where(
            Department.name.ilike(f"%{query}%"),
            Department.is_active == True,  # noqa: E712
        )
        return list(session.execute(stmt).scalars().all())


# One shared instance — repositories hold no per-request state, so
# there's no need to construct a new one every time. This is what
# other layers (services, UI) will actually import.
department_repository = DepartmentRepository()