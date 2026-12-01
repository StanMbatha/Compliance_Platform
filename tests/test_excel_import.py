"""
tests/test_excel_import.py
"""

from datetime import date

from openpyxl import Workbook, load_workbook

from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.repositories.compliance_category_repository import compliance_category_repository
from app.services.excel_import import (
    EMPLOYEE_IMPORT_HEADERS,
    CATEGORY_IMPORT_HEADERS,
    commit_category_import,
    commit_employee_import,
    create_category_import_template,
    create_employee_import_template,
    parse_category_import,
    parse_employee_import,
)


def _write_employee_workbook(tmp_path, rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(EMPLOYEE_IMPORT_HEADERS)
    for row in rows:
        sheet.append(row)
    filepath = tmp_path / "employees_in.xlsx"
    workbook.save(filepath)
    return filepath


def _write_category_workbook(tmp_path, rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(CATEGORY_IMPORT_HEADERS)
    for row in rows:
        sheet.append(row)
    filepath = tmp_path / "categories_in.xlsx"
    workbook.save(filepath)
    return filepath


# --- Templates ---

def test_employee_template_has_correct_headers(tmp_path):
    filepath = tmp_path / "template.xlsx"
    create_employee_import_template(filepath)
    workbook = load_workbook(filepath)
    headers = [c.value for c in workbook.active[1]]
    assert headers == EMPLOYEE_IMPORT_HEADERS


def test_category_template_has_correct_headers(tmp_path):
    filepath = tmp_path / "template.xlsx"
    create_category_import_template(filepath)
    workbook = load_workbook(filepath)
    headers = [c.value for c in workbook.active[1]]
    assert headers == CATEGORY_IMPORT_HEADERS


# --- Employee import ---

def test_valid_employee_row_is_accepted(session, tmp_path):
    department_repository.create(session, name="Import Dept")
    session.commit()

    filepath = _write_employee_workbook(tmp_path, [
        ["Alice", "Smith", "1111111111111", "EMP1", "Import Dept", "Operator", "Day", "2024-01-15"],
    ])

    preview = parse_employee_import(session, filepath)
    assert preview["errors"] == []
    assert len(preview["valid_rows"]) == 1
    assert preview["valid_rows"][0]["first_name"] == "Alice"
    assert preview["valid_rows"][0]["hire_date"] == date(2024, 1, 15)


def test_unknown_department_produces_error(session, tmp_path):
    filepath = _write_employee_workbook(tmp_path, [
        ["Bob", "Jones", "2222222222222", "", "Nonexistent Dept", "", "", "2024-01-01"],
    ])

    preview = parse_employee_import(session, filepath)
    assert len(preview["errors"]) == 1
    assert "Unknown department" in preview["errors"][0]["messages"][0]
    assert preview["valid_rows"] == []


def test_duplicate_id_number_within_file_is_caught(session, tmp_path):
    department_repository.create(session, name="Dup Dept")
    session.commit()

    filepath = _write_employee_workbook(tmp_path, [
        ["Carla", "One", "3333333333333", "", "Dup Dept", "", "", "2024-01-01"],
        ["Carla", "Two", "3333333333333", "", "Dup Dept", "", "", "2024-01-01"],
    ])

    preview = parse_employee_import(session, filepath)
    assert len(preview["valid_rows"]) == 1
    assert len(preview["errors"]) == 1
    assert "Duplicate ID Number" in preview["errors"][0]["messages"][0]


def test_id_number_already_in_database_is_caught(session, tmp_path):
    dept = department_repository.create(session, name="Existing Dept")
    session.commit()
    employee_repository.create(
        session, first_name="Existing", last_name="Person", id_number="4444444444444",
        hire_date=date(2020, 1, 1), department_id=dept.id,
    )
    session.commit()

    filepath = _write_employee_workbook(tmp_path, [
        ["New", "Person", "4444444444444", "", "Existing Dept", "", "", "2024-01-01"],
    ])

    preview = parse_employee_import(session, filepath)
    assert preview["valid_rows"] == []
    assert "already exists" in preview["errors"][0]["messages"][0]


def test_missing_required_fields_reported(session, tmp_path):
    filepath = _write_employee_workbook(tmp_path, [
        ["", "", "", "", "", "Some Occupation", "", ""],
    ])

    preview = parse_employee_import(session, filepath)
    assert preview["valid_rows"] == []
    messages = preview["errors"][0]["messages"]
    assert any("First Name" in m for m in messages)
    assert any("Last Name" in m for m in messages)
    assert any("ID Number" in m for m in messages)


def test_blank_rows_are_skipped_entirely(session, tmp_path):
    department_repository.create(session, name="Skip Dept")
    session.commit()

    filepath = _write_employee_workbook(tmp_path, [
        ["", "", "", "", "", "", "", ""],
        ["Dana", "Real", "5555555555555", "", "Skip Dept", "", "", "2024-01-01"],
    ])

    preview = parse_employee_import(session, filepath)
    assert preview["errors"] == []
    assert len(preview["valid_rows"]) == 1


def test_commit_employee_import_actually_creates_records(session, tmp_path):
    dept = department_repository.create(session, name="Commit Dept")
    session.commit()

    valid_rows = [{
        "first_name": "Eve", "last_name": "Commit", "id_number": "6666666666666",
        "employee_number": None, "department_id": dept.id, "occupation": None,
        "shift_allocation": None, "hire_date": date(2024, 1, 1),
    }]

    created_count = commit_employee_import(session, valid_rows)
    session.commit()

    assert created_count == 1
    assert employee_repository.get_by_id_number(session, "6666666666666") is not None


# --- Category import ---

def test_valid_category_row_with_defaults(session, tmp_path):
    filepath = _write_category_workbook(tmp_path, [
        ["New Category", "", "", ""],
    ])

    preview = parse_category_import(session, filepath)
    assert preview["errors"] == []
    row = preview["valid_rows"][0]
    assert row["warning_period_days"] == 30
    assert row["requires_expiry"] is True


def test_category_requires_expiry_no_is_parsed(session, tmp_path):
    filepath = _write_category_workbook(tmp_path, [
        ["Induction", "", "0", "No"],
    ])

    preview = parse_category_import(session, filepath)
    row = preview["valid_rows"][0]
    assert row["requires_expiry"] is False
    assert row["warning_period_days"] == 0


def test_duplicate_category_name_against_database_is_caught(session, tmp_path):
    compliance_category_repository.create(session, name="Existing Category")
    session.commit()

    filepath = _write_category_workbook(tmp_path, [
        ["Existing Category", "", "", ""],
    ])

    preview = parse_category_import(session, filepath)
    assert preview["valid_rows"] == []
    assert "already exists" in preview["errors"][0]["messages"][0]


def test_commit_category_import_actually_creates_records(session, tmp_path):
    valid_rows = [{
        "name": "Committed Category", "description": None,
        "warning_period_days": 45, "requires_expiry": True,
    }]

    created_count = commit_category_import(session, valid_rows)
    session.commit()

    assert created_count == 1
    assert compliance_category_repository.get_by_name(session, "Committed Category") is not None

