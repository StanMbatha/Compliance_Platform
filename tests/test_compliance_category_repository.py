"""
tests/test_compliance_category_repository.py
"""

from app.repositories.compliance_category_repository import compliance_category_repository


def test_create_and_get_by_name(session):
    compliance_category_repository.create(
        session, name="First Aid", warning_period_days=60,
    )
    session.commit()

    found = compliance_category_repository.get_by_name(session, "First Aid")
    assert found is not None
    assert found.warning_period_days == 60


def test_default_warning_period_is_thirty_days(session):
    """
    Confirms the model-level default (from Phase 6) actually applies
    when a category is created without explicitly setting it.
    """
    category = compliance_category_repository.create(session, name="Working at Heights")
    session.commit()

    assert category.warning_period_days == 30


def test_deactivated_category_excluded_from_get_all(session):
    category = compliance_category_repository.create(session, name="Old Category")
    session.commit()

    compliance_category_repository.soft_delete(session, category.id)
    session.commit()

    active = compliance_category_repository.get_all(session)
    assert category.id not in [c.id for c in active]