"""
tests/test_compliance_engine.py

These tests use real, saved records (via the repositories, same
pattern as Phase 7) rather than constructing bare model instances,
because calculate_status() reads record.category — a relationship
that only resolves correctly once both sides are actually persisted
in the session.
"""

from datetime import date, timedelta

import pytest

from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.repositories.compliance_category_repository import compliance_category_repository
from app.repositories.compliance_record_repository import compliance_record_repository
from app.services.compliance_engine import (
    ComplianceStatus,
    calculate_days_remaining,
    calculate_status,
    validate_record_dates,
)

TODAY = date.today()


def _make_record(session, warning_period_days=30, requires_expiry=True, expiry_date=None):
    dept = department_repository.create(session, name=f"Dept-{warning_period_days}-{expiry_date}")
    cat = compliance_category_repository.create(
        session, name=f"Category-{warning_period_days}-{expiry_date}",
        warning_period_days=warning_period_days, requires_expiry=requires_expiry,
    )
    emp = employee_repository.create(
        session, first_name="Test", last_name="Person",
        id_number=f"id-{warning_period_days}-{expiry_date}",
        hire_date=date(2022, 1, 1), department_id=dept.id,
    )
    session.commit()

    record = compliance_record_repository.create(
        session, employee_id=emp.id, category_id=cat.id,
        issue_date=date(2022, 1, 1), expiry_date=expiry_date,
    )
    session.commit()
    return record


# --- calculate_status ---

def test_status_is_expired_when_past_expiry(session):
    record = _make_record(session, expiry_date=TODAY - timedelta(days=1))
    assert calculate_status(record) == ComplianceStatus.EXPIRED


def test_status_is_warning_within_warning_period(session):
    record = _make_record(session, warning_period_days=30, expiry_date=TODAY + timedelta(days=10))
    assert calculate_status(record) == ComplianceStatus.WARNING


def test_status_is_compliant_outside_warning_period(session):
    record = _make_record(session, warning_period_days=30, expiry_date=TODAY + timedelta(days=100))
    assert calculate_status(record) == ComplianceStatus.COMPLIANT


def test_status_boundary_exactly_on_warning_period_edge_is_warning(session):
    """The roadmap's rule is inclusive: exactly on the warning boundary counts as WARNING, not COMPLIANT."""
    record = _make_record(session, warning_period_days=30, expiry_date=TODAY + timedelta(days=30))
    assert calculate_status(record) == ComplianceStatus.WARNING


def test_status_is_not_applicable_when_category_does_not_require_expiry(session):
    record = _make_record(session, requires_expiry=False, expiry_date=None)
    assert calculate_status(record) == ComplianceStatus.NOT_APPLICABLE


def test_different_categories_can_have_different_warning_periods(session):
    """Proves the rule is per-category, not a single hardcoded number."""
    short_warning = _make_record(session, warning_period_days=7, expiry_date=TODAY + timedelta(days=10))
    long_warning = _make_record(session, warning_period_days=60, expiry_date=TODAY + timedelta(days=10))

    assert calculate_status(short_warning) == ComplianceStatus.COMPLIANT  # 10 days out, warns at 7
    assert calculate_status(long_warning) == ComplianceStatus.WARNING    # 10 days out, warns at 60


# --- calculate_days_remaining ---

def test_days_remaining_is_negative_when_expired(session):
    record = _make_record(session, expiry_date=TODAY - timedelta(days=5))
    assert calculate_days_remaining(record) == -5


def test_days_remaining_is_none_for_non_expiring_category(session):
    record = _make_record(session, requires_expiry=False, expiry_date=None)
    assert calculate_days_remaining(record) is None


# --- validate_record_dates ---

def test_validate_rejects_future_issue_date():
    with pytest.raises(ValueError, match="future"):
        validate_record_dates(
            issue_date=TODAY + timedelta(days=1), expiry_date=None, requires_expiry=False,
        )


def test_validate_rejects_missing_expiry_when_required():
    with pytest.raises(ValueError, match="requires an expiry date"):
        validate_record_dates(issue_date=TODAY, expiry_date=None, requires_expiry=True)


def test_validate_rejects_expiry_before_or_equal_to_issue():
    with pytest.raises(ValueError, match="after the issue date"):
        validate_record_dates(issue_date=TODAY, expiry_date=TODAY, requires_expiry=True)


def test_validate_accepts_correct_dates():
    # Should not raise
    validate_record_dates(
        issue_date=TODAY, expiry_date=TODAY + timedelta(days=365), requires_expiry=True,
    )


def test_validate_allows_no_expiry_when_not_required():
    # Should not raise
    validate_record_dates(issue_date=TODAY, expiry_date=None, requires_expiry=False)