"""
tests/test_employee_repository.py
"""

from datetime import date

from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository


def _make_department(session, name="Test Department"):
    dept = department_repository.create(session, name=name)
    session.commit()
    return dept


def test_create_and_get_by_id_number(session):
    dept = _make_department(session)
    employee_repository.create(
        session,
        first_name="Lindiwe", last_name="Zulu", id_number="9203125800083",
        hire_date=date(2023, 1, 1), department_id=dept.id,
    )
    session.commit()

    found = employee_repository.get_by_id_number(session, "9203125800083")
    assert found is not None
    assert found.full_name == "Lindiwe Zulu"


def test_get_by_department_excludes_other_departments(session):
    dept_a = _make_department(session, "Department A")
    dept_b = _make_department(session, "Department B")

    employee_repository.create(
        session, first_name="A1", last_name="Person", id_number="1111111111111",
        hire_date=date(2023, 1, 1), department_id=dept_a.id,
    )
    employee_repository.create(
        session, first_name="B1", last_name="Person", id_number="2222222222222",
        hire_date=date(2023, 1, 1), department_id=dept_b.id,
    )
    session.commit()

    dept_a_employees = employee_repository.get_by_department(session, dept_a.id)
    assert len(dept_a_employees) == 1
    assert dept_a_employees[0].first_name == "A1"


def test_search_matches_name_or_id_number(session):
    dept = _make_department(session)
    employee_repository.create(
        session, first_name="Mandla", last_name="Khumalo", id_number="8712125800081",
        hire_date=date(2022, 5, 1), department_id=dept.id,
    )
    session.commit()

    by_first_name = employee_repository.search(session, "Mandla")
    by_last_name = employee_repository.search(session, "Khumalo")
    by_partial_id = employee_repository.search(session, "8712125")
    by_nothing = employee_repository.search(session, "NoSuchPerson")

    assert len(by_first_name) == 1
    assert len(by_last_name) == 1
    assert len(by_partial_id) == 1
    assert len(by_nothing) == 0


def test_soft_deleted_employee_excluded_from_search_and_department_list(session):
    dept = _make_department(session)
    emp = employee_repository.create(
        session, first_name="Leaving", last_name="Employee", id_number="3333333333333",
        hire_date=date(2020, 1, 1), department_id=dept.id,
    )
    session.commit()

    employee_repository.soft_delete(session, emp.id)
    session.commit()

    assert employee_repository.search(session, "Leaving") == []
    assert employee_repository.get_by_department(session, dept.id) == []
def test_search_can_include_inactive_employees(session):
    dept = _make_department(session)

    active = employee_repository.create(
        session,
        first_name="Searchable",
        last_name="Active",
        id_number="4444444444444",
        hire_date=date(2023, 1, 1),
        department_id=dept.id,
    )
    inactive = employee_repository.create(
        session,
        first_name="Searchable",
        last_name="Inactive",
        id_number="5555555555555",
        hire_date=date(2023, 1, 1),
        department_id=dept.id,
    )
    session.commit()

    employee_repository.soft_delete(session, inactive.id)
    session.commit()

    active_only = employee_repository.search(session, "Searchable")
    including_inactive = employee_repository.search(
        session, "Searchable", include_inactive=True
    )

    assert {emp.id for emp in active_only} == {active.id}
    assert {emp.id for emp in including_inactive} == {
        active.id, inactive.id
    }

def test_search_filters_by_department(session):
    dept_a = _make_department(session, "Engineering")
    dept_b = _make_department(session, "Mining")

    engineer = employee_repository.create(
        session,
        first_name="DepartmentSearch",
        last_name="Engineer",
        id_number="6666666666666",
        hire_date=date(2023, 1, 1),
        department_id=dept_a.id,
    )
    miner = employee_repository.create(
        session,
        first_name="DepartmentSearch",
        last_name="Miner",
        id_number="7777777777777",
        hire_date=date(2023, 1, 1),
        department_id=dept_b.id,
    )
    session.commit()

    engineering_results = employee_repository.search(
        session, "DepartmentSearch", department_id=dept_a.id
    )
    mining_results = employee_repository.search(
        session, "DepartmentSearch", department_id=dept_b.id
    )
    all_results = employee_repository.search(session, "DepartmentSearch")

    assert {emp.id for emp in engineering_results} == {engineer.id}
    assert {emp.id for emp in mining_results} == {miner.id}
    assert {emp.id for emp in all_results} == {engineer.id, miner.id}
