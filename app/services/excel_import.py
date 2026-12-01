"""
app/services/excel_import.py

Generic Excel import for Employees and Compliance Categories -- the
roadmap's Phase 14 "Import" checklist: validation, duplicate
detection, a preview before anything touches the database, and
per-row error reporting.

The pattern for both entity types is the same, deliberately:
    parse_*_import(session, filepath) -> preview dict with
        "valid_rows" (ready to commit) and "errors" (row number + message)
    commit_*_import(session, valid_rows) -> actually saves them

Nothing is written to the database during parsing -- only during the
explicit commit step, after a human has seen the preview. This is
also where the real 191-employee/33-category migration (Phase 20)
will eventually plug in, once the real spreadsheet's column layout is
mapped onto these same templates.
"""

from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.repositories.compliance_category_repository import compliance_category_repository
from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.services.excel_export import _autosize_columns, _write_header
from openpyxl import Workbook

EMPLOYEE_IMPORT_HEADERS = [
    "First Name", "Last Name", "ID Number", "Employee Number",
    "Department", "Occupation", "Shift Allocation", "Hire Date",
]

CATEGORY_IMPORT_HEADERS = [
    "Name", "Description", "Warning Period (days)", "Requires Expiry",
]


def create_employee_import_template(filepath: str | Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Employees"
    _write_header(sheet, EMPLOYEE_IMPORT_HEADERS)
    _autosize_columns(sheet, EMPLOYEE_IMPORT_HEADERS)
    workbook.save(filepath)


def create_category_import_template(filepath: str | Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Categories"
    _write_header(sheet, CATEGORY_IMPORT_HEADERS)
    _autosize_columns(sheet, CATEGORY_IMPORT_HEADERS)
    workbook.save(filepath)


def _cell_text(value) -> str:
    return str(value).strip() if value is not None else ""


def _parse_date_cell(value) -> date | None:
    """Handles both a real Excel date (openpyxl gives a datetime) and plain text YYYY-MM-DD."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_employee_import(session: Session, filepath: str | Path) -> dict:
    workbook = load_workbook(filepath, data_only=True)
    sheet = workbook.active

    header_row = [_cell_text(c.value).lower() for c in sheet[1]]
    expected = [h.lower() for h in EMPLOYEE_IMPORT_HEADERS]
    column_index = {name: header_row.index(name) for name in expected if name in header_row}

    departments_by_name = {
        d.name.lower(): d.id for d in department_repository.get_all(session)
    }

    valid_rows = []
    errors = []
    seen_id_numbers: set[str] = set()
    seen_employee_numbers: set[str] = set()

    for row_number, row in enumerate(sheet.iter_rows(min_row=2), start=2):
        values = [cell.value for cell in row]
        if all(v is None or str(v).strip() == "" for v in values):
            continue  # skip fully blank rows

        def get(col_name: str):
            idx = column_index.get(col_name.lower())
            return values[idx] if idx is not None and idx < len(values) else None

        first_name = _cell_text(get("First Name"))
        last_name = _cell_text(get("Last Name"))
        id_number = _cell_text(get("ID Number"))
        employee_number = _cell_text(get("Employee Number")) or None
        department_name = _cell_text(get("Department"))
        occupation = _cell_text(get("Occupation")) or None
        shift = _cell_text(get("Shift Allocation")) or None
        hire_date = _parse_date_cell(get("Hire Date"))

        row_errors = []
        if not first_name:
            row_errors.append("First Name is required.")
        if not last_name:
            row_errors.append("Last Name is required.")
        if not id_number:
            row_errors.append("ID Number is required.")
        if not department_name:
            row_errors.append("Department is required.")
        elif department_name.lower() not in departments_by_name:
            row_errors.append(f"Unknown department: '{department_name}'.")
        if get("Hire Date") and hire_date is None:
            row_errors.append("Hire Date could not be read (use YYYY-MM-DD).")
        elif hire_date is None:
            row_errors.append("Hire Date is required.")

        if id_number:
            if id_number in seen_id_numbers:
                row_errors.append(f"Duplicate ID Number within file: '{id_number}'.")
            elif employee_repository.get_by_id_number(session, id_number) is not None:
                row_errors.append(f"ID Number already exists in the system: '{id_number}'.")

        if employee_number:
            if employee_number in seen_employee_numbers:
                row_errors.append(f"Duplicate Employee Number within file: '{employee_number}'.")

        if row_errors:
            errors.append({"row": row_number, "messages": row_errors})
            continue

        seen_id_numbers.add(id_number)
        if employee_number:
            seen_employee_numbers.add(employee_number)

        valid_rows.append({
            "first_name": first_name,
            "last_name": last_name,
            "id_number": id_number,
            "employee_number": employee_number,
            "department_id": departments_by_name[department_name.lower()],
            "occupation": occupation,
            "shift_allocation": shift,
            "hire_date": hire_date,
        })

    return {"valid_rows": valid_rows, "errors": errors}


def commit_employee_import(session: Session, valid_rows: list[dict]) -> int:
    for row in valid_rows:
        employee_repository.create(session, **row)
    return len(valid_rows)


def parse_category_import(session: Session, filepath: str | Path) -> dict:
    workbook = load_workbook(filepath, data_only=True)
    sheet = workbook.active

    header_row = [_cell_text(c.value).lower() for c in sheet[1]]
    expected = [h.lower() for h in CATEGORY_IMPORT_HEADERS]
    column_index = {name: header_row.index(name) for name in expected if name in header_row}

    existing_names = {
        c.name.lower() for c in compliance_category_repository.get_all(session, include_inactive=True)
    }

    valid_rows = []
    errors = []
    seen_names: set[str] = set()

    for row_number, row in enumerate(sheet.iter_rows(min_row=2), start=2):
        values = [cell.value for cell in row]
        if all(v is None or str(v).strip() == "" for v in values):
            continue

        def get(col_name: str):
            idx = column_index.get(col_name.lower())
            return values[idx] if idx is not None and idx < len(values) else None

        name = _cell_text(get("Name"))
        description = _cell_text(get("Description")) or None
        warning_text = _cell_text(get("Warning Period (days)"))
        requires_text = _cell_text(get("Requires Expiry")).lower()

        row_errors = []
        if not name:
            row_errors.append("Name is required.")
        elif name.lower() in seen_names:
            row_errors.append(f"Duplicate category name within file: '{name}'.")
        elif name.lower() in existing_names:
            row_errors.append(f"Category already exists: '{name}'.")

        warning_period_days = 30
        if warning_text:
            try:
                warning_period_days = int(warning_text)
                if warning_period_days < 0:
                    raise ValueError
            except ValueError:
                row_errors.append("Warning Period (days) must be a whole number of 0 or more.")

        requires_expiry = True
        if requires_text in ("no", "false", "0"):
            requires_expiry = False
        elif requires_text in ("", "yes", "true", "1"):
            requires_expiry = True
        else:
            row_errors.append("Requires Expiry must be Yes or No.")

        if row_errors:
            errors.append({"row": row_number, "messages": row_errors})
            continue

        seen_names.add(name.lower())
        valid_rows.append({
            "name": name,
            "description": description,
            "warning_period_days": warning_period_days,
            "requires_expiry": requires_expiry,
        })

    return {"valid_rows": valid_rows, "errors": errors}


def commit_category_import(session: Session, valid_rows: list[dict]) -> int:
    for row in valid_rows:
        compliance_category_repository.create(session, **row)
    return len(valid_rows)
