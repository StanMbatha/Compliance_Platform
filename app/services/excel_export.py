
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy.orm import Session

from app.repositories.compliance_category_repository import compliance_category_repository
from app.repositories.compliance_record_repository import compliance_record_repository
from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.services.compliance_engine import calculate_days_remaining, calculate_status

_HEADER_FILL = PatternFill(start_color="1A5276", end_color="1A5276", fill_type="solid")
_HEADER_FONT = Font(color="FFFFFF", bold=True)


def _write_header(sheet: Worksheet, headers: list[str]) -> None:
    for col_index, title in enumerate(headers, start=1):
        cell = sheet.cell(row=1, column=col_index, value=title)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT


def _autosize_columns(sheet: Worksheet, headers: list[str]) -> None:
    """
    openpyxl has no built-in auto-width -- this is a simple heuristic
    based on the longest string actually written per column, capped
    to a sane range so one long note doesn't blow out the whole sheet.
    """
    for col_index, title in enumerate(headers, start=1):
        max_length = len(title)
        column_letter = sheet.cell(row=1, column=col_index).column_letter
        for row in sheet.iter_rows(min_col=col_index, max_col=col_index, min_row=2):
            value = row[0].value
            if value is not None:
                max_length = max(max_length, len(str(value)))
        sheet.column_dimensions[column_letter].width = min(max(max_length + 2, 10), 40)


def export_employee_compliance_matrix(
    session: Session, filepath: str | Path, as_of: date | None = None
) -> None:
    """
    One row per active employee, two columns per active category
    (Status, Days Remaining) -- the direct modern replacement for the
    original spreadsheet's one-column-per-licence layout, except the
    columns here are generated from live category data instead of
    being hardcoded.
    """
    employees = employee_repository.get_all(session)
    categories = compliance_category_repository.get_all(session)

    headers = ["Employee Name", "ID Number", "Department"]
    for category in categories:
        headers.append(f"{category.name} - Status")
        headers.append(f"{category.name} - Days Remaining")

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Compliance Matrix"
    _write_header(sheet, headers)

    for row_index, employee in enumerate(employees, start=2):
        records_by_category = {
            r.category_id: r
            for r in compliance_record_repository.get_by_employee(session, employee.id)
        }

        sheet.cell(row=row_index, column=1, value=employee.full_name)
        sheet.cell(row=row_index, column=2, value=employee.id_number)
        sheet.cell(row=row_index, column=3, value=employee.department.name)

        col = 4
        for category in categories:
            record = records_by_category.get(category.id)
            if record is None:
                sheet.cell(row=row_index, column=col, value="N/A")
                sheet.cell(row=row_index, column=col + 1, value="")
            else:
                status = calculate_status(record, as_of)
                days = calculate_days_remaining(record, as_of)
                sheet.cell(row=row_index, column=col, value=status.value.replace("_", " ").title())
                sheet.cell(row=row_index, column=col + 1, value=days if days is not None else "")
            col += 2

    _autosize_columns(sheet, headers)
    workbook.save(filepath)


def export_expired_items(
    session: Session, filepath: str | Path, as_of: date | None = None
) -> None:
    """Flat list of every currently expired compliance record, across all employees."""
    records = compliance_record_repository.get_expired(session, as_of)

    headers = ["Employee Name", "ID Number", "Department", "Category", "Issue Date", "Expiry Date", "Days Overdue"]
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Expired Items"
    _write_header(sheet, headers)

    for row_index, record in enumerate(records, start=2):
        days = calculate_days_remaining(record, as_of)
        sheet.cell(row=row_index, column=1, value=record.employee.full_name)
        sheet.cell(row=row_index, column=2, value=record.employee.id_number)
        sheet.cell(row=row_index, column=3, value=record.employee.department.name)
        sheet.cell(row=row_index, column=4, value=record.category.name)
        sheet.cell(row=row_index, column=5, value=record.issue_date.isoformat())
        sheet.cell(row=row_index, column=6, value=record.expiry_date.isoformat() if record.expiry_date else "")
        sheet.cell(row=row_index, column=7, value=abs(days) if days is not None else "")

    _autosize_columns(sheet, headers)
    workbook.save(filepath)


def export_expiring_items(
    session: Session, filepath: str | Path, days: int, as_of: date | None = None
) -> None:
    """Flat list of records expiring within the given number of days (not already expired)."""
    records = compliance_record_repository.get_expiring_within(session, days, as_of)

    headers = ["Employee Name", "ID Number", "Department", "Category", "Issue Date", "Expiry Date", "Days Remaining"]
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = f"Expiring Within {days} Days"
    _write_header(sheet, headers)

    for row_index, record in enumerate(records, start=2):
        days_remaining = calculate_days_remaining(record, as_of)
        sheet.cell(row=row_index, column=1, value=record.employee.full_name)
        sheet.cell(row=row_index, column=2, value=record.employee.id_number)
        sheet.cell(row=row_index, column=3, value=record.employee.department.name)
        sheet.cell(row=row_index, column=4, value=record.category.name)
        sheet.cell(row=row_index, column=5, value=record.issue_date.isoformat())
        sheet.cell(row=row_index, column=6, value=record.expiry_date.isoformat() if record.expiry_date else "")
        sheet.cell(row=row_index, column=7, value=days_remaining if days_remaining is not None else "")

    _autosize_columns(sheet, headers)
    workbook.save(filepath)


def export_department_report(
    session: Session, filepath: str | Path, department_id: int, as_of: date | None = None
) -> None:
    """Per-employee compliance summary for one department."""
    from app.services.compliance_stats import get_employee_compliance_summary

    department = department_repository.get_by_id(session, department_id)
    employees = employee_repository.get_by_department(session, department_id)

    headers = ["Employee Name", "ID Number", "Total Records", "Compliant", "Warning", "Expired", "Fully Compliant"]
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = (department.name if department else "Department")[:31]
    _write_header(sheet, headers)

    for row_index, employee in enumerate(employees, start=2):
        summary = get_employee_compliance_summary(session, employee.id, as_of)
        sheet.cell(row=row_index, column=1, value=employee.full_name)
        sheet.cell(row=row_index, column=2, value=employee.id_number)
        sheet.cell(row=row_index, column=3, value=summary["total_records"])
        sheet.cell(row=row_index, column=4, value=summary["compliant"])
        sheet.cell(row=row_index, column=5, value=summary["warning"])
        sheet.cell(row=row_index, column=6, value=summary["expired"])
        sheet.cell(row=row_index, column=7, value="Yes" if summary["is_fully_compliant"] else "No")

    _autosize_columns(sheet, headers)
    workbook.save(filepath)


def export_full_data_backup(session: Session, filepath: str | Path) -> None:
    """
    A human-readable Excel copy of every table -- distinct from the
    raw SQLite file backup that Phase 16 builds. This is for someone
    who wants to open the data in Excel, not restore it programmatically.
    Passwords are deliberately never included, even hashed.
    """
    workbook = Workbook()
    workbook.remove(workbook.active)  # replaced by real sheets below

    # Departments
    sheet = workbook.create_sheet("Departments")
    headers = ["ID", "Name", "Active"]
    _write_header(sheet, headers)
    for i, d in enumerate(department_repository.get_all(session, include_inactive=True), start=2):
        sheet.cell(row=i, column=1, value=d.id)
        sheet.cell(row=i, column=2, value=d.name)
        sheet.cell(row=i, column=3, value="Yes" if d.is_active else "No")
    _autosize_columns(sheet, headers)

    # Employees
    sheet = workbook.create_sheet("Employees")
    headers = ["ID", "Name", "ID Number", "Employee No.", "Department", "Occupation", "Shift", "Hire Date", "Active"]
    _write_header(sheet, headers)
    for i, e in enumerate(employee_repository.get_all(session, include_inactive=True), start=2):
        sheet.cell(row=i, column=1, value=e.id)
        sheet.cell(row=i, column=2, value=e.full_name)
        sheet.cell(row=i, column=3, value=e.id_number)
        sheet.cell(row=i, column=4, value=e.employee_number or "")
        sheet.cell(row=i, column=5, value=e.department.name)
        sheet.cell(row=i, column=6, value=e.occupation or "")
        sheet.cell(row=i, column=7, value=e.shift_allocation or "")
        sheet.cell(row=i, column=8, value=e.hire_date.isoformat())
        sheet.cell(row=i, column=9, value="Yes" if e.is_active else "No")
    _autosize_columns(sheet, headers)

    # Compliance Categories
    sheet = workbook.create_sheet("Compliance Categories")
    headers = ["ID", "Name", "Warning Period (days)", "Requires Expiry", "Active"]
    _write_header(sheet, headers)
    for i, c in enumerate(compliance_category_repository.get_all(session, include_inactive=True), start=2):
        sheet.cell(row=i, column=1, value=c.id)
        sheet.cell(row=i, column=2, value=c.name)
        sheet.cell(row=i, column=3, value=c.warning_period_days)
        sheet.cell(row=i, column=4, value="Yes" if c.requires_expiry else "No")
        sheet.cell(row=i, column=5, value="Yes" if c.is_active else "No")
    _autosize_columns(sheet, headers)

    # Compliance Records
    sheet = workbook.create_sheet("Compliance Records")
    headers = ["ID", "Employee", "Category", "Issue Date", "Expiry Date", "Notes", "Active"]
    _write_header(sheet, headers)
    all_categories = compliance_category_repository.get_all(session, include_inactive=True)
    row_i = 2
    for category in all_categories:
        for record in compliance_record_repository.get_by_category(session, category.id, include_inactive=True):
            sheet.cell(row=row_i, column=1, value=record.id)
            sheet.cell(row=row_i, column=2, value=record.employee.full_name)
            sheet.cell(row=row_i, column=3, value=record.category.name)
            sheet.cell(row=row_i, column=4, value=record.issue_date.isoformat())
            sheet.cell(row=row_i, column=5, value=record.expiry_date.isoformat() if record.expiry_date else "")
            sheet.cell(row=row_i, column=6, value=record.notes or "")
            sheet.cell(row=row_i, column=7, value="Yes" if record.is_active else "No")
            row_i += 1
    _autosize_columns(sheet, headers)

    workbook.save(filepath)