"""
tests/test_dashboard_stats.py
"""

from datetime import date, timedelta

from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.repositories.compliance_category_repository import compliance_category_repository
from app.repositories.compliance_record_repository import compliance_record_repository
from app.services.dashboard_stats import (
    get_category_breakdown,
    get_department_breakdown,
    get_overall_stats,
)

TODAY = date.today()


def _make_department(session, name="Dash Dept"):
    dept = department_repository.create(session, name=name)
    session.commit()
    return dept


def _make_category(session, name="Dash Category", warning_period_days=30):
    cat = compliance_category_repository.create(
        session, name=name, warning_period_days=warning_period_days,
    )
    session.commit()
    return cat


def _make_employee(session, dept_id, id_number):
    emp = employee_repository.create(
        session, first_name="Dash", last_name="Employee", id_number=id_number,
        hire_date=date(2022, 1, 1), department_id=dept_id,
    )
    session.commit()
    return emp


def _add_record(session, employee_id, category_id, expiry_date):
    record = compliance_record_repository.create(
        session, employee_id=employee_id, category_id=category_id,
        issue_date=date(2022, 1, 1), expiry_date=expiry_date,
    )
    session.commit()
    return record


# --- get_overall_stats ---

def test_overall_stats_with_no_employees(session):
    stats = get_overall_stats(session)
    assert stats["total_employees"] == 0
    assert stats["fully_compliant_employees"] == 0
    assert stats["expired_records_count"] == 0


def test_overall_stats_counts_expired_and_compliant_correctly(session):
    dept = _make_department(session)
    cat = _make_category(session)

    compliant_emp = _make_employee(session, dept.id, "dash-compliant")
    _add_record(session, compliant_emp.id, cat.id, TODAY + timedelta(days=200))

    expired_emp = _make_employee(session, dept.id, "dash-expired")
    _add_record(session, expired_emp.id, cat.id, TODAY - timedelta(days=1))

    stats = get_overall_stats(session)

    assert stats["total_employees"] == 2
    assert stats["fully_compliant_employees"] == 1
    assert stats["employees_with_expired_items"] == 1
    assert stats["expired_records_count"] == 1


def test_overall_stats_expiring_windows(session):
    dept = _make_department(session)
    cat = _make_category(session)
    emp = _make_employee(session, dept.id, "dash-windows")

    _add_record(session, emp.id, cat.id, TODAY + timedelta(days=15))   # within 30
    _add_record(session, emp.id, cat.id, TODAY + timedelta(days=60))   # within 90, not 30
    _add_record(session, emp.id, cat.id, TODAY + timedelta(days=300))  # neither

    stats = get_overall_stats(session)

    assert stats["expiring_within_30_days_count"] == 1
    assert stats["expiring_within_90_days_count"] == 2


# --- get_department_breakdown ---

def test_department_breakdown_includes_name_and_stats(session):
    dept = _make_department(session, "Breakdown Dept")
    cat = _make_category(session)
    emp = _make_employee(session, dept.id, "dash-breakdown")
    _add_record(session, emp.id, cat.id, TODAY - timedelta(days=1))

    breakdown = get_department_breakdown(session)

    assert len(breakdown) == 1
    assert breakdown[0]["department_name"] == "Breakdown Dept"
    assert breakdown[0]["total_employees"] == 1
    assert breakdown[0]["fully_compliant_employees"] == 0


# --- get_category_breakdown ---

def test_category_breakdown_with_no_records_is_zero_percent_not_an_error(session):
    _make_category(session, "Empty Category")
    breakdown = get_category_breakdown(session)

    assert len(breakdown) == 1
    assert breakdown[0]["total_records"] == 0
    assert breakdown[0]["compliance_percentage"] == 0.0


def test_category_breakdown_percentage_excludes_expired(session):
    dept = _make_department(session)
    cat = _make_category(session, "Percentage Category")
    emp1 = _make_employee(session, dept.id, "cat-breakdown-1")
    emp2 = _make_employee(session, dept.id, "cat-breakdown-2")

    _add_record(session, emp1.id, cat.id, TODAY + timedelta(days=200))  # compliant
    _add_record(session, emp2.id, cat.id, TODAY - timedelta(days=1))    # expired

    breakdown = get_category_breakdown(session)

    assert len(breakdown) == 1
    assert breakdown[0]["total_records"] == 2
    assert breakdown[0]["expired"] == 1
    assert breakdown[0]["compliance_percentage"] == 50.0