"""
app/repositories/compliance_record_repository.py

Note: this repository deliberately does NOT calculate Green/Yellow/Red
status — it only fetches raw records by date range. The actual status
RULES belong to Phase 8 (the compliance engine), which will use
get_expiring_within() as one of its building blocks. Keeping "fetch
data" and "apply business rule" separate is the same principle from
Phase 6: no compliance rule buried where it's hard to find.
"""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ComplianceRecord
from app.repositories.base import BaseRepository


class ComplianceRecordRepository(BaseRepository[ComplianceRecord]):
    def __init__(self) -> None:
        super().__init__(ComplianceRecord)

    def get_by_employee(
        self, session: Session, employee_id: int, include_inactive: bool = False
    ) -> list[ComplianceRecord]:
        stmt = select(ComplianceRecord).where(ComplianceRecord.employee_id == employee_id)
        if not include_inactive:
            stmt = stmt.where(ComplianceRecord.is_active == True)  # noqa: E712
        return list(session.execute(stmt).scalars().all())

    def get_by_category(
        self, session: Session, category_id: int, include_inactive: bool = False
    ) -> list[ComplianceRecord]:
        stmt = select(ComplianceRecord).where(ComplianceRecord.category_id == category_id)
        if not include_inactive:
            stmt = stmt.where(ComplianceRecord.is_active == True)  # noqa: E712
        return list(session.execute(stmt).scalars().all())

    def get_expired(self, session: Session, as_of: date | None = None) -> list[ComplianceRecord]:
        """Records whose expiry_date has already passed."""
        as_of = as_of or date.today()
        stmt = select(ComplianceRecord).where(
            ComplianceRecord.expiry_date.is_not(None),
            ComplianceRecord.expiry_date < as_of,
            ComplianceRecord.is_active == True,  # noqa: E712
        )
        return list(session.execute(stmt).scalars().all())

    def get_expiring_within(
        self, session: Session, days: int, as_of: date | None = None
    ) -> list[ComplianceRecord]:
        """
        Records expiring between today (or `as_of`) and `days` days
        from now — NOT already-expired ones (see get_expired for
        those). Phase 8 will call this with 30 and 90, per the
        dashboard KPIs in the roadmap.
        """
        as_of = as_of or date.today()
        cutoff = as_of + timedelta(days=days)
        stmt = select(ComplianceRecord).where(
            ComplianceRecord.expiry_date.is_not(None),
            ComplianceRecord.expiry_date >= as_of,
            ComplianceRecord.expiry_date <= cutoff,
            ComplianceRecord.is_active == True,  # noqa: E712
        )
        return list(session.execute(stmt).scalars().all())


compliance_record_repository = ComplianceRecordRepository()