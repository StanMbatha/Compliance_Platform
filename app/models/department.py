"""
app/models/department.py

The Department entity — the first real table in the compliance
platform. Employees (Phase 6 Step 3) will belong to a Department.
"""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import String, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    # Only imported for the type checker (VS), never at runtime — this
    # avoids a circular import, since employee.py also imports from
    # this file.
    from app.models.employee import Employee


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    # Soft deletion, per the Phase 3 requirement — we never hard-delete
    # a department that might have historical employees attached to it.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Filled in once app/models/employee.py exists (Step 3) — SQLAlchemy
    # resolves the string "Employee" lazily, so this line is safe to add
    # now even though the Employee class doesn't exist yet.
    employees: Mapped[list["Employee"]] = relationship(
        back_populates="department"
    )

    def __repr__(self) -> str:
        return f"<Department id={self.id} name={self.name!r} active={self.is_active}>"