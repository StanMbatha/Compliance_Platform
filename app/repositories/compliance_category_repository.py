"""
app/repositories/compliance_category_repository.py
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ComplianceCategory
from app.repositories.base import BaseRepository


class ComplianceCategoryRepository(BaseRepository[ComplianceCategory]):
    def __init__(self) -> None:
        super().__init__(ComplianceCategory)

    def get_by_name(self, session: Session, name: str) -> ComplianceCategory | None:
        stmt = select(ComplianceCategory).where(ComplianceCategory.name == name)
        return session.execute(stmt).scalar_one_or_none()


compliance_category_repository = ComplianceCategoryRepository()