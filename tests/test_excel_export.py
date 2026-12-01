

from datetime import date, timedelta

from openpyxl import load_workbook

from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.repositories.compliance_category_repository import compliance_category_repository
from app.repositories.compliance_record_repository import compliance_record_repository
from app.services.excel_export import (
    export_department_report,
    export_employee_compliance_matrix,
    export_expired_items,
    export_expiring_items,
    export_full_data_backup,
)

TODAY = date.today()


def _make_department(session, name="Export Dept"):
    dept = department_repository.create(session, name=name)
    session.commit()
    return dept


def _make_category(session, name="Export Category", warning_period_days=30):
    cat = compliance_category_repository.create(
        session, name=name, warning_period_days=warning_period_days,
    )
    session.commit()
    return cat


def _make_employee(session, dept_id, id_number, name="Export Employee"):
    emp = employee_repository.create(
        session, first_name=name, last_name="Test", id_number=id_number,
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


def test_employee_compliance_matrix_has_correct_headers_and_row(session, tmp_path):
    dept = _make_department(session)
    cat = _make_category(session, "Dozer Licence")
    emp = _make_employee(session, dept.id, "matrix-1", "Alice")
    _add_record(session, emp.id, cat.id, TODAY + timedelta(days=200))

    filepath = tmp_path / "matrix.xlsx"
    export_employee_compliance_matrix(session, filepath)

    workbook = load_workbook(filepath)
    sheet = workbook["Compliance Matrix"]

    headers = [cell.value for cell in sheet[1]]
    assert headers == [
        "Employee Name", "ID Number", "Department",
        "Dozer Licence - Status", "Dozer Licence - Days Remaining",
    ]

    row = [cell.value for cell in sheet[2]]
    assert row[0] == "Alice Test"
    assert row[1] == "matrix-1"
    assert row[3] == "Compliant"


def test_employee_compliance_matrix_shows_na_for_missing_record(session, tmp_path):
    dept = _make_department(session)
    _make_category(session, "Unused Category")
    _make_employee(session, dept.id, "matrix-2", "Bob")

    filepath = tmp_path / "matrix2.xlsx"
    export_employee_compliance_matrix(session, filepath)

    workbook = load_workbook(filepath)
    sheet = workbook["Compliance Matrix"]
    row = [cell.value for cell in sheet[2]]
    assert row[3] == "N/A"


def test_export_expired_items_only_includes_expired(session, tmp_path):
    dept = _make_department(session)
    cat = _make_category(session)
    emp = _make_employee(session, dept.id, "expired-1")
    _add_record(session, emp.id, cat.id, TODAY - timedelta(days=5))
    _add_record(session, emp.id, cat.id, TODAY + timedelta(days=200))  # not expired

    filepath = tmp_path / "expired.xlsx"
    export_expired_items(session, filepath)

    workbook = load_workbook(filepath)
    sheet = workbook["Expired Items"]
    assert sheet.max_row == 2  # header + 1 expired record
    row = [cell.value for cell in sheet[2]]
    assert row[6] == 5  # Days Overdue


def test_export_expiring_items_respects_window(session, tmp_path):
    dept = _make_department(session)
    cat = _make_category(session)
    emp = _make_employee(session, dept.id, "expiring-1")
    _add_record(session, emp.id, cat.id, TODAY + timedelta(days=10))
    _add_record(session, emp.id, cat.id, TODAY + timedelta(days=200))  # outside window

    filepath = tmp_path / "expiring.xlsx"
    export_expiring_items(session, filepath, days=30)

    workbook = load_workbook(filepath)
    sheet = workbook["Expiring Within 30 Days"]
    assert sheet.max_row == 2


def test_export_department_report(session, tmp_path):
    dept = _make_department(session, "Report Dept")
    cat = _make_category(session)
    emp = _make_employee(session, dept.id, "report-1", "Carla")
    _add_record(session, emp.id, cat.id, TODAY - timedelta(days=1))

    filepath = tmp_path / "dept_report.xlsx"
    export_department_report(session, filepath, dept.id)

    workbook = load_workbook(filepath)
    sheet = workbook["Report Dept"]
    row = [cell.value for cell in sheet[2]]
    assert row[0] == "Carla Test"
    assert row[6] == "No"  # Fully Compliant -> No, since they have an expired record


def test_export_full_data_backup_has_all_sheets_and_excludes_passwords(session, tmp_path):
    dept = _make_department(session)
    _make_employee(session, dept.id, "backup-1")

    filepath = tmp_path / "backup.xlsx"
    export_full_data_backup(session, filepath)

    workbook = load_workbook(filepath)
    assert set(workbook.sheetnames) == {
        "Departments", "Employees", "Compliance Categories", "Compliance Records",
    }
    # No sheet or header anywhere should mention passwords -- Users
    # table is deliberately excluded from this export entirely.
    for name in workbook.sheetnames:
        sheet = workbook[name]
        header_row = [str(c.value).lower() for c in sheet[1] if c.value]
        assert not any("password" in h for h in header_row)