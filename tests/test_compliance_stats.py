"""
tests/test_compliance_stats.py
"""

from datetime import date, timedelta

from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.repositories.compliance_category_repository import compliance_category_repository
from app.repositories.compliance_record_repository import compliance_record_repository
from app.services.compliance_stats import (
    get_employee_compliance_summary,
    get_department_compliance_stats,
)

TODAY = date.today()


def _make_department(session, name="Stats Dept"):
    dept = department_repository.create(session, name=name)
    session.commit()
    return dept


def _make_category(session, name="Stats Category", warning_period_days=30):
    cat = compliance_category_repository.create(
        session, name=name, warning_period_days=warning_period_days,
    )
    session.commit()
    return cat


def _make_employee(session, dept_id, id_number):
    emp = employee_repository.create(
        session, first_name="Stats", last_name="Employee", id_number=id_number,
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


# --- get_employee_compliance_summary ---

def test_employee_with_no_records_is_fully_compliant_by_default(session):
    dept = _make_department(session)
    emp = _make_employee(session, dept.id, "emp-no-records")

    summary = get_employee_compliance_summary(session, emp.id)
    assert summary["total_records"] == 0
    assert summary["is_fully_compliant"] is True


def test_employee_with_expired_record_is_not_fully_compliant(session):
    dept = _make_department(session)
    cat = _make_category(session)
    emp = _make_employee(session, dept.id, "emp-expired")
    _add_record(session, emp.id, cat.id, TODAY - timedelta(days=5))

    summary = get_employee_compliance_summary(session, emp.id)
    assert summary["expired"] == 1
    assert summary["is_fully_compliant"] is False


def test_employee_with_only_warning_is_still_fully_compliant(session):
    """A warning means 'renew soon', not 'currently non-compliant'."""
    dept = _make_department(session)
    cat = _make_category(session, warning_period_days=30)
    emp = _make_employee(session, dept.id, "emp-warning")
    _add_record(session, emp.id, cat.id, TODAY + timedelta(days=10))

    summary = get_employee_compliance_summary(session, emp.id)
    assert summary["warning"] == 1
    assert summary["expired"] == 0
    assert summary["is_fully_compliant"] is True


# --- get_department_compliance_stats ---

def test_department_with_no_employees_has_zero_percent_not_an_error(session):
    dept = _make_department(session)
    stats = get_department_compliance_stats(session, dept.id)

    assert stats["total_employees"] == 0
    assert stats["compliance_percentage"] == 0.0


def test_department_percentage_calculated_correctly(session):
    dept = _make_department(session)
    cat = _make_category(session)

    compliant_emp = _make_employee(session, dept.id, "dept-compliant")
    _add_record(session, compliant_emp.id, cat.id, TODAY + timedelta(days=200))

    expired_emp = _make_employee(session, dept.id, "dept-expired")
    _add_record(session, expired_emp.id, cat.id, TODAY - timedelta(days=1))

    stats = get_department_compliance_stats(session, dept.id)

    assert stats["total_employees"] == 2
    assert stats["fully_compliant_employees"] == 1
    assert stats["employees_with_expired_items"] == 1
    assert stats["compliance_percentage"] == 50.0


def test_department_stats_only_count_employees_in_that_department(session):
    dept_a = _make_department(session, "Dept A")
    dept_b = _make_department(session, "Dept B")
    cat = _make_category(session)

    _make_employee(session, dept_a.id, "only-in-a")
    emp_b = _make_employee(session, dept_b.id, "only-in-b")
    _add_record(session, emp_b.id, cat.id, TODAY - timedelta(days=1))

    stats_a = get_department_compliance_stats(session, dept_a.id)
    stats_b = get_department_compliance_stats(session, dept_b.id)

    assert stats_a["total_employees"] == 1
    assert stats_a["compliance_percentage"] == 100.0  # no records at all -> fully compliant
    assert stats_b["total_employees"] == 1
    assert stats_b["compliance_percentage"] == 0.0