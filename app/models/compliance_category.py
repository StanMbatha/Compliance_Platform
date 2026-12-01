"""
app/models/compliance_category.py

ComplianceCategory is what makes this platform generic rather than
hardcoded to your dad's specific 33 licence types. An Admin creates
categories like "Dozer Licence" or "First Aid" through the UI (Phase
11) — none of these names ever appear in Python code. Employees then
get ComplianceRecords (next step) that point at a category.
"""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import String, Boolean, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.compliance_record import ComplianceRecord


class ComplianceCategory(Base):
    __tablename__ = "compliance_categories"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)

    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # How many days before expiry this category should count as
    # "Yellow / Warning" in the Phase 8 compliance engine. Different
    # licence types can have different lead times (e.g. First Aid
    # might warn at 60 days, a permit at 14 days) — this is exactly
    # the kind of rule the roadmap says shouldn't be buried in the UI,
    # so we store it as data on the category itself.
    warning_period_days: Mapped[int] = mapped_column(
        Integer, default=30, nullable=False
    )

    # Whether a record in this category actually expires at all.
    # Some compliance items (e.g. a one-time induction) never expire;
    # this flag lets the Phase 8 engine skip expiry math for those.
    requires_expiry: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    # Deactivating a category (Phase 11) hides it from "add new
    # record" pickers without deleting historical records that
    # already reference it.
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

    compliance_records: Mapped[list["ComplianceRecord"]] = relationship(
        back_populates="category"
    )

    def __repr__(self) -> str:
        return f"<ComplianceCategory id={self.id} name={self.name!r} active={self.is_active}>"