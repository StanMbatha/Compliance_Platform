"""
tests/test_compliance_record_repository.py
"""

from datetime import date, timedelta

from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.repositories.compliance_category_repository import compliance_category_repository
from app.repositories.compliance_record_repository import compliance_record_repository


def _make_employee(session, id_number="1234567890123"):
    dept = department_repository.create(session, name=f"Dept-{id_number}")
    emp = employee_repository.create(
        session, first_name="Test", last_name="Employee", id_number=id_number,
        hire_date=date(2022, 1, 1), department_id=dept.id,
    )
    session.commit()
    return emp


def _make_category(session, name="Test Category"):
    cat = compliance_category_repository.create(session, name=name)
    session.commit()
    return cat


def test_get_by_employee(session):
    emp = _make_employee(session)
    cat = _make_category(session)

    compliance_record_repository.create(
        session, employee_id=emp.id, category_id=cat.id,
        issue_date=date(2024, 1, 1), expiry_date=date(2026, 1, 1),
    )
    session.commit()

    records = compliance_record_repository.get_by_employee(session, emp.id)
    assert len(records) == 1


def test_get_expired_only_returns_past_dates(session):
    emp = _make_employee(session)
    cat = _make_category(session)
    today = date.today()

    compliance_record_repository.create(
        session, employee_id=emp.id, category_id=cat.id,
        issue_date=today - timedelta(days=400), expiry_date=today - timedelta(days=10),
    )
    compliance_record_repository.create(
        session, employee_id=emp.id, category_id=cat.id,
        issue_date=today, expiry_date=today + timedelta(days=100),
    )
    session.commit()

    expired = compliance_record_repository.get_expired(session)
    assert len(expired) == 1
    assert expired[0].expiry_date < today


def test_get_expiring_within_excludes_already_expired_and_far_future(session):
    emp = _make_employee(session)
    cat = _make_category(session)
    today = date.today()

    # Already expired -> should NOT show up in "expiring within 30 days"
    compliance_record_repository.create(
        session, employee_id=emp.id, category_id=cat.id,
        issue_date=today - timedelta(days=400), expiry_date=today - timedelta(days=5),
    )
    # Expiring in 15 days -> SHOULD show up
    compliance_record_repository.create(
        session, employee_id=emp.id, category_id=cat.id,
        issue_date=today, expiry_date=today + timedelta(days=15),
    )
    # Expiring in 200 days -> should NOT show up in a 30-day window
    compliance_record_repository.create(
        session, employee_id=emp.id, category_id=cat.id,
        issue_date=today, expiry_date=today + timedelta(days=200),
    )
    session.commit()

    expiring_soon = compliance_record_repository.get_expiring_within(session, 30)
    assert len(expiring_soon) == 1
    assert expiring_soon[0].expiry_date == today + timedelta(days=15)


def test_get_by_category(session):
    emp = _make_employee(session)
    cat_a = _make_category(session, "Category A")
    cat_b = _make_category(session, "Category B")

    compliance_record_repository.create(
        session, employee_id=emp.id, category_id=cat_a.id,
        issue_date=date(2024, 1, 1), expiry_date=date(2026, 1, 1),
    )
    session.commit()

    assert len(compliance_record_repository.get_by_category(session, cat_a.id)) == 1
    assert len(compliance_record_repository.get_by_category(session, cat_b.id)) == 0