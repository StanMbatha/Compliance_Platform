

from datetime import date

from sqlalchemy.orm import Session

from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.repositories.compliance_category_repository import compliance_category_repository
from app.repositories.compliance_record_repository import compliance_record_repository
from app.services.compliance_engine import ComplianceStatus, calculate_status
from app.services.compliance_stats import get_department_compliance_stats


def get_overall_stats(session: Session, as_of: date | None = None) -> dict:
    """
    The top-line KPIs from the roadmap's Phase 13 checklist: total
    employees, how many are fully compliant vs not, and how many
    compliance records are expired or expiring soon.
    """
    employees = employee_repository.get_all(session)

    fully_compliant_employees = 0
    for employee in employees:
        records = compliance_record_repository.get_by_employee(session, employee.id)
        has_expired = any(
            calculate_status(r, as_of) == ComplianceStatus.EXPIRED for r in records
        )
        if not has_expired:
            fully_compliant_employees += 1

    total_employees = len(employees)
    employees_with_expired_items = total_employees - fully_compliant_employees

    expired_records = compliance_record_repository.get_expired(session, as_of)
    expiring_30 = compliance_record_repository.get_expiring_within(session, 30, as_of)
    expiring_90 = compliance_record_repository.get_expiring_within(session, 90, as_of)

    return {
        "total_employees": total_employees,
        "fully_compliant_employees": fully_compliant_employees,
        "employees_with_expired_items": employees_with_expired_items,
        "expired_records_count": len(expired_records),
        "expiring_within_30_days_count": len(expiring_30),
        "expiring_within_90_days_count": len(expiring_90),
    }


def get_department_breakdown(session: Session, as_of: date | None = None) -> list[dict]:
    """
    One row per active department, reusing Phase 8's
    get_department_compliance_stats -- this function only adds the
    department's name so the dashboard screen doesn't need a second
    lookup per row.
    """
    departments = department_repository.get_all(session)
    breakdown = []
    for dept in departments:
        stats = get_department_compliance_stats(session, dept.id, as_of)
        stats["department_name"] = dept.name
        breakdown.append(stats)
    return breakdown


def get_category_breakdown(session: Session, as_of: date | None = None) -> list[dict]:
    """
    One row per active category: how many of ITS records (across all
    employees) are compliant, in warning, or expired.
    compliance_percentage here means "records not currently expired",
    since a category doesn't have the employee-level "fully compliant"
    concept from Phase 8 -- it's about the records themselves.
    """
    categories = compliance_category_repository.get_all(session)
    breakdown = []

    for category in categories:
        records = compliance_record_repository.get_by_category(session, category.id)
        counts = {status: 0 for status in ComplianceStatus}
        for record in records:
            counts[calculate_status(record, as_of)] += 1

        total = len(records)
        expired = counts[ComplianceStatus.EXPIRED]
        compliance_percentage = (
            round(((total - expired) / total) * 100, 1) if total > 0 else 0.0
        )

        breakdown.append({
            "category_id": category.id,
            "category_name": category.name,
            "total_records": total,
            "compliant": counts[ComplianceStatus.COMPLIANT],
            "warning": counts[ComplianceStatus.WARNING],
            "expired": expired,
            "not_applicable": counts[ComplianceStatus.NOT_APPLICABLE],
            "compliance_percentage": compliance_percentage,
        })

    return breakdown