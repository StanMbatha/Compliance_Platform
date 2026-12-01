"""
tests/test_database_integrity.py

Phase 6 deliverable: prove the schema actually enforces the rules it's
supposed to, rather than just assuming SQLAlchemy models + comments
are enough. Each test tries to do something that SHOULD fail, and
checks that it actually does.
"""

from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Department, Employee, ComplianceCategory, ComplianceRecord


def test_department_name_must_be_unique(session):
    session.add(Department(name="Mining Operations"))
    session.commit()

    session.add(Department(name="Mining Operations"))
    with pytest.raises(IntegrityError):
        session.commit()


def test_employee_requires_a_real_department(session):
    """
    An employee pointing at a department_id that doesn't exist must be
    rejected — this is the exact scenario the foreign_keys PRAGMA
    protects against.
    """
    employee = Employee(
        first_name="John",
        last_name="Smith",
        id_number="8001015800089",
        hire_date=date(2024, 1, 15),
        department_id=9999,  # does not exist
    )
    session.add(employee)
    with pytest.raises(IntegrityError):
        session.commit()


def test_employee_id_number_must_be_unique(session):
    dept = Department(name="Plant Operations")
    session.add(dept)
    session.commit()

    session.add(Employee(
        first_name="Jane", last_name="Doe", id_number="9001015800089",
        hire_date=date(2024, 1, 1), department_id=dept.id,
    ))
    session.commit()

    session.add(Employee(
        first_name="Different", last_name="Person", id_number="9001015800089",
        hire_date=date(2024, 2, 1), department_id=dept.id,
    ))
    with pytest.raises(IntegrityError):
        session.commit()


def test_cannot_delete_department_with_employees(session):
    """
    Protects against accidentally wiping out a department and silently
    orphaning its employees. Without ON DELETE CASCADE explicitly
    configured (which we deliberately have NOT done), SQLite should
    block this delete outright.
    """
    dept = Department(name="Logistics")
    session.add(dept)
    session.commit()

    session.add(Employee(
        first_name="Sipho", last_name="Ndlovu", id_number="8505055800088",
        hire_date=date(2023, 6, 1), department_id=dept.id,
    ))
    session.commit()

    session.delete(dept)
    with pytest.raises(IntegrityError):
        session.commit()


def test_compliance_record_links_employee_and_category_correctly(session):
    """
    A positive test (not just failure cases) — proves a fully valid
    compliance record round-trips correctly through the relationships
    we defined, matching the roadmap's core use case: an employee
    holding a licence in a given category.
    """
    dept = Department(name="Heavy Equipment")
    category = ComplianceCategory(name="Dozer Licence", warning_period_days=30)
    session.add_all([dept, category])
    session.commit()

    employee = Employee(
        first_name="Thabo", last_name="Mokoena", id_number="8809095800087",
        hire_date=date(2022, 3, 10), department_id=dept.id,
    )
    session.add(employee)
    session.commit()

    record = ComplianceRecord(
        employee_id=employee.id,
        category_id=category.id,
        issue_date=date(2024, 1, 1),
        expiry_date=date(2026, 1, 1),
    )
    session.add(record)
    session.commit()

    # Round-trip through the relationships, not just raw IDs.
    assert record.employee.full_name == "Thabo Mokoena"
    assert record.category.name == "Dozer Licence"
    assert record in employee.compliance_records