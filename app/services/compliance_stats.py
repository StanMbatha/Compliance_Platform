"""
app/services/compliance_stats.py

Builds on compliance_engine.py's per-record status calculation to
answer aggregate questions: "is this employee fully compliant?" and
"what percentage of this department is compliant?" — the numbers the
Phase 13 dashboard will display.

This file DOES use the database (via repositories from Phase 7),
unlike compliance_engine.py which is pure. That split matters: the
actual Green/Yellow/Red RULE stays testable without a database, while
the aggregation logic here is naturally database-shaped.
"""

from datetime import date

from sqlalchemy.orm import Session

from app.repositories.employee_repository import employee_repository
from app.repositories.compliance_record_repository import compliance_record_repository
from app.services.compliance_engine import ComplianceStatus, calculate_status


def get_employee_compliance_summary(
    session: Session, employee_id: int, as_of: date | None = None
) -> dict:
    """
    Returns a status breakdown for one employee across all their
    active compliance records.

    "is_fully_compliant" means zero EXPIRED records. An employee can
    have WARNING items and still count as fully compliant — a warning
    means "renew this soon", not "this person is currently
    non-compliant". That distinction matters for the roadmap's
    "Non-compliant employees" KPI: it should count people with expired
    items, not just anyone who has something coming up for renewal.
    """
    records = compliance_record_repository.get_by_employee(session, employee_id)

    counts = {status: 0 for status in ComplianceStatus}
    for record in records:
        counts[calculate_status(record, as_of)] += 1

    return {
        "employee_id": employee_id,
        "total_records": len(records),
        "compliant": counts[ComplianceStatus.COMPLIANT],
        "warning": counts[ComplianceStatus.WARNING],
        "expired": counts[ComplianceStatus.EXPIRED],
        "not_applicable": counts[ComplianceStatus.NOT_APPLICABLE],
        "is_fully_compliant": counts[ComplianceStatus.EXPIRED] == 0,
    }


def get_department_compliance_stats(
    session: Session, department_id: int, as_of: date | None = None
) -> dict:
    """
    Aggregates get_employee_compliance_summary() across every active
    employee in a department. compliance_percentage is 0.0 for an
    empty department rather than raising a divide-by-zero error, since
    a newly created department with no employees yet is a normal,
    valid state, not an error condition.
    """
    employees = employee_repository.get_by_department(session, department_id)

    total_employees = len(employees)
    fully_compliant_employees = 0
    employees_with_expired_items = 0
    employees_with_warnings = 0

    for employee in employees:
        summary = get_employee_compliance_summary(session, employee.id, as_of)
        if summary["is_fully_compliant"]:
            fully_compliant_employees += 1
        else:
            employees_with_expired_items += 1
        if summary["warning"] > 0:
            employees_with_warnings += 1

    compliance_percentage = (
        round((fully_compliant_employees / total_employees) * 100, 1)
        if total_employees > 0
        else 0.0
    )

    return {
        "department_id": department_id,
        "total_employees": total_employees,
        "fully_compliant_employees": fully_compliant_employees,
        "employees_with_expired_items": employees_with_expired_items,
        "employees_with_warnings": employees_with_warnings,
        "compliance_percentage": compliance_percentage,
    }