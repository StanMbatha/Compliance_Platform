"""
app/repositories/employee_repository.py
"""

from sqlalchemy import select, or_
from sqlalchemy.orm import Session

from app.models import Employee
from app.repositories.base import BaseRepository


class EmployeeRepository(BaseRepository[Employee]):
    def __init__(self) -> None:
        super().__init__(Employee)

    def get_by_id_number(self, session: Session, id_number: str) -> Employee | None:
        stmt = select(Employee).where(Employee.id_number == id_number)
        return session.execute(stmt).scalar_one_or_none()

    def get_by_department(
        self, session: Session, department_id: int, include_inactive: bool = False
    ) -> list[Employee]:
        stmt = select(Employee).where(Employee.department_id == department_id)
        if not include_inactive:
            stmt = stmt.where(Employee.is_active == True)  # noqa: E712
        return list(session.execute(stmt).scalars().all())

    def search(
        self, session: Session, query: str, include_inactive: bool = False,
        department_id: int | None = None,
    ) -> list[Employee]:
        """Search by first name, last name, or ID number."""
        pattern = f"%{query}%"
        stmt = select(Employee).where(
            or_(
                Employee.first_name.ilike(pattern),
                Employee.last_name.ilike(pattern),
                Employee.id_number.ilike(pattern),
            )
        )

        if not include_inactive:
            stmt = stmt.where(Employee.is_active == True)  # noqa: E712

        if department_id is not None:
            stmt = stmt.where(Employee.department_id == department_id)

        return list(session.execute(stmt).scalars().all())

employee_repository = EmployeeRepository()

