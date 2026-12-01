"""
app/models/compliance_record.py

ComplianceRecord connects one Employee to one ComplianceCategory, with
the issue/expiry dates that make this the direct replacement for a row
in the old Excel sheet. The actual Green/Yellow/Red status CALCULATION
lives in Phase 8 (the compliance engine) — this model only stores the
raw dates, it never computes status itself. Keeping calculation out of
the model is deliberate: it means the rule can change in one place
(Phase 8) without touching the database layer.
"""

from datetime import datetime, date, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.employee import Employee
    from app.models.compliance_category import ComplianceCategory


class ComplianceRecord(Base):
    __tablename__ = "compliance_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id"), nullable=False
    )
    employee: Mapped["Employee"] = relationship(back_populates="compliance_records")

    category_id: Mapped[int] = mapped_column(
        ForeignKey("compliance_categories.id"), nullable=False
    )
    category: Mapped["ComplianceCategory"] = relationship(
        back_populates="compliance_records"
    )

    issue_date: Mapped[date] = mapped_column(Date, nullable=False)

    # Nullable because a category can have requires_expiry=False
    # (e.g. a one-time induction that never expires).
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # A record can be manually deactivated (e.g. superseded by a
    # renewed licence, or entered in error) without deleting it —
    # deletion would break the audit trail from Phase 15.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    notes: Mapped[str | None] = mapped_column(nullable=True)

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
        return (
            f"<ComplianceRecord id={self.id} employee_id={self.employee_id} "
            f"category_id={self.category_id} expiry={self.expiry_date}>"
        )