"""
app/repositories/user_repository.py
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserRole
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    def __init__(self) -> None:
        super().__init__(User)

    def get_by_username(self, session: Session, username: str) -> User | None:
        """
        This is the lookup Phase 9's login flow will use — find the
        user by username first, then verify the password hash
        separately (password checking itself belongs in Phase 9, not
        here; this layer only fetches data).
        """
        stmt = select(User).where(User.username == username)
        return session.execute(stmt).scalar_one_or_none()

    def get_by_role(self, session: Session, role: UserRole) -> list[User]:
        stmt = select(User).where(User.role == role, User.is_active == True)  # noqa: E712
        return list(session.execute(stmt).scalars().all())


user_repository = UserRepository()