"""
app/models/user.py

The User entity — people who log INTO the application (Admin, Editor,
Viewer). This is distinct from Employee, which represents a person
being tracked FOR compliance. A site manager might be a User; a dozer
operator is an Employee; some people could eventually be both, but
that link isn't built here — this step only defines the User shape.

Password hashing and login logic itself belongs to Phase 9
(Authentication & Authorization). This step only stores the hash.
"""

import enum
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import String, Boolean, DateTime, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    # Type-checker-only import, filled in properly at Phase 15
    # (Audit Trail) — every audit entry records which User made the
    # change.
    from app.models.audit_log import AuditLog


class UserRole(str, enum.Enum):
    """
    The three roles from Phase 9's design. Stored as text in the
    database (not a raw integer) so the schema stays human-readable
    if anyone opens the .db file directly.
    """
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    username: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)

    # Populated by Phase 9 using a real hashing library (bcrypt).
    # Never store a plain-text password here — this column always
    # holds a hash, never the password itself.
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, length=20), nullable=False
    )

    # Account activation/deactivation, per Phase 9 — a disabled user
    # can't log in, but their audit history and past actions stay intact.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r} role={self.role.value}>"