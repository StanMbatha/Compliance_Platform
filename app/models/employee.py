"""
app/models/employee.py

The Employee entity. Every compliance record (Phase 6, later step)
belongs to exactly one Employee, and every Employee belongs to exactly
one Department.
"""

from datetime import datetime, date, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import String, Boolean, DateTime, Date, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    # Type-checker-only imports, never run at import time — prevents a
    # circular import loop between employee.py and department.py.
    from app.models.department import Department
    from app.models.compliance_record import ComplianceRecord


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)

    # Sensitive — per Phase 3's "sensitive-data handling" requirement.
    # Kept as a plain string for now (SQLite has no native encryption);
    # access to this field gets restricted properly in Phase 9
    # (Authentication & Authorization) once roles exist.
    id_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)

    # Added after reviewing the real source spreadsheet (Takalani),
    # which tracks these alongside the ID number for every employee.
    # All nullable: existing employees (and existing tests) don't have
    # these yet, and the real Phase 14 Excel import is what will
    # actually populate them for the full 191-employee dataset.
    sap_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    employee_number: Mapped[str | None] = mapped_column(
        String(50), nullable=True, unique=True
    )
    occupation: Mapped[str | None] = mapped_column(String(150), nullable=True)
    shift_allocation: Mapped[str | None] = mapped_column(String(100), nullable=True)

    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    hire_date: Mapped[date] = mapped_column(Date, nullable=False)

    # Soft deletion — an employee who leaves is deactivated, never
    # deleted, so their compliance history stays intact for audits.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id"), nullable=False
    )
    department: Mapped["Department"] = relationship(back_populates="employees")

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Filled in once app/models/compliance_record.py exists (a later
    # Phase 6 step) — same lazy-string-reference pattern as before.
    compliance_records: Mapped[list["ComplianceRecord"]] = relationship(
        back_populates="employee"
    )

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def __repr__(self) -> str:
        return f"<Employee id={self.id} name={self.full_name!r} active={self.is_active}>"