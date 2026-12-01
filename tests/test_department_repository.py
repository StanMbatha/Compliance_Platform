"""
tests/test_department_repository.py

Proves the repository layer actually works end to end: create, read,
update, soft-delete, reactivate, and search — using the same isolated
in-memory database fixture from Phase 6.
"""

from app.repositories.department_repository import department_repository


def test_create_and_get_by_id(session):
    dept = department_repository.create(session, name="Engineering")
    session.commit()

    fetched = department_repository.get_by_id(session, dept.id)
    assert fetched is not None
    assert fetched.name == "Engineering"


def test_get_by_name(session):
    department_repository.create(session, name="Safety")
    session.commit()

    found = department_repository.get_by_name(session, "Safety")
    assert found is not None

    missing = department_repository.get_by_name(session, "Nonexistent Dept")
    assert missing is None


def test_update(session):
    dept = department_repository.create(session, name="Old Name")
    session.commit()

    updated = department_repository.update(session, dept.id, name="New Name")
    session.commit()

    assert updated.name == "New Name"


def test_soft_delete_hides_from_get_all_by_default(session):
    dept = department_repository.create(session, name="Temporary Dept")
    session.commit()

    department_repository.soft_delete(session, dept.id)
    session.commit()

    active_only = department_repository.get_all(session)
    assert dept.id not in [d.id for d in active_only]

    including_inactive = department_repository.get_all(session, include_inactive=True)
    assert dept.id in [d.id for d in including_inactive]


def test_reactivate(session):
    dept = department_repository.create(session, name="Reactivate Me")
    session.commit()
    department_repository.soft_delete(session, dept.id)
    session.commit()

    department_repository.reactivate(session, dept.id)
    session.commit()

    active_only = department_repository.get_all(session)
    assert dept.id in [d.id for d in active_only]


def test_search_is_case_insensitive_partial_match(session):
    department_repository.create(session, name="Plant Maintenance")
    session.commit()

    results = department_repository.search(session, "plant")
    assert len(results) == 1
    assert results[0].name == "Plant Maintenance"