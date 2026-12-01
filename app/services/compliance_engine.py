"""
app/services/compliance_engine.py

The single source of truth for compliance business rules. Per the
roadmap's explicit warning: "No compliance rule should be buried
inside the UI" — every Green/Yellow/Red decision and every date
validation rule lives here, and ONLY here. The UI (later phases) will
call these functions; it will never re-implement this logic itself.

This module is intentionally pure: no database session, no
SQLAlchemy imports for the core calculations. It takes plain values
(or a ComplianceRecord already loaded with its category) and returns
plain values. That makes it trivially testable and reusable later —
e.g. an Excel import (Phase 14) can validate dates using the exact
same function the UI form uses, with zero duplication.
"""

import enum
from datetime import date

from app.models import ComplianceRecord


class ComplianceStatus(str, enum.Enum):
    """
    The three statuses from the roadmap's dashboard visuals, plus one
    for categories that don't expire at all (e.g. a one-time
    induction) — those are neither "compliant" nor "expiring", they're
    simply not on the expiry clock.
    """
    COMPLIANT = "compliant"        # 🟢 Green
    WARNING = "warning"            # 🟡 Yellow
    EXPIRED = "expired"            # 🔴 Red
    NOT_APPLICABLE = "not_applicable"  # category.requires_expiry is False


def calculate_days_remaining(record: ComplianceRecord, as_of: date | None = None) -> int | None:
    """
    Returns None for a non-expiring category (nothing to count down),
    a negative number if already expired (e.g. -5 means 5 days overdue),
    otherwise the number of days remaining.
    """
    if not record.category.requires_expiry or record.expiry_date is None:
        return None
    as_of = as_of or date.today()
    return (record.expiry_date - as_of).days


def calculate_status(record: ComplianceRecord, as_of: date | None = None) -> ComplianceStatus:
    """
    The single Green/Yellow/Red decision point for the whole platform.

    Rules (per the roadmap's Phase 8 checklist):
    - A category that doesn't require expiry is always NOT_APPLICABLE.
    - Negative days remaining (expiry date has passed) -> EXPIRED.
    - Days remaining at or below the category's own warning_period_days
      -> WARNING. This is deliberately per-category (Phase 3/11 design),
      not a single hardcoded "30 days for everything" rule.
    - Otherwise -> COMPLIANT.
    """
    days_remaining = calculate_days_remaining(record, as_of)

    if days_remaining is None:
        return ComplianceStatus.NOT_APPLICABLE
    if days_remaining < 0:
        return ComplianceStatus.EXPIRED
    if days_remaining <= record.category.warning_period_days:
        return ComplianceStatus.WARNING
    return ComplianceStatus.COMPLIANT


def validate_record_dates(
    issue_date: date,
    expiry_date: date | None,
    requires_expiry: bool,
    as_of: date | None = None,
) -> None:
    """
    Raises ValueError with a human-readable message if the dates don't
    make sense. Called from the repository/service layer BEFORE a
    ComplianceRecord is created or updated (Phase 12), and reused as-is
    by the Excel import validation in Phase 14 — one rule, two callers.

    Rules, per the roadmap's "Issue-date validation" / "Expiry-date
    validation" checklist items:
    - A licence can't be issued in the future.
    - A category that requires expiry must have an expiry date.
    - If an expiry date is given, it must be strictly after the issue date.
    """
    as_of = as_of or date.today()

    if issue_date > as_of:
        raise ValueError("Issue date cannot be in the future.")

    if requires_expiry and expiry_date is None:
        raise ValueError("This compliance category requires an expiry date.")

    if expiry_date is not None and expiry_date <= issue_date:
        raise ValueError("Expiry date must be after the issue date.")