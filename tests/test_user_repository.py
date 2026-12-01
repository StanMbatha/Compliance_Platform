"""
tests/test_user_repository.py

Note: password_hash is just a placeholder string here — real hashing
with bcrypt happens in Phase 9. This layer only stores/retrieves data.
"""

from app.models import UserRole
from app.repositories.user_repository import user_repository


def test_create_and_get_by_username(session):
    user_repository.create(
        session, username="admin1", password_hash="placeholder-hash",
        role=UserRole.ADMIN\
            
    )
    session.commit()

    found = user_repository.get_by_username(session, "admin1")
    assert found is not None
    assert found.role == UserRole.ADMIN


def test_get_by_username_returns_none_when_missing(session):
    assert user_repository.get_by_username(session, "nobody") is None


def test_get_by_role_filters_correctly(session):
    user_repository.create(
        session, username="admin2", password_hash="x", role=UserRole.ADMIN,
    )
    user_repository.create(
        session, username="viewer1", password_hash="x", role=UserRole.VIEWER,
    )
    session.commit()

    admins = user_repository.get_by_role(session, UserRole.ADMIN)
    viewers = user_repository.get_by_role(session, UserRole.VIEWER)

    assert len(admins) == 1
    assert admins[0].username == "admin2"
    assert len(viewers) == 1
    assert viewers[0].username == "viewer1"


def test_deactivated_user_excluded_from_role_lookup(session):
    user = user_repository.create(
        session, username="editor1", password_hash="x", role=UserRole.EDITOR,
    )
    session.commit()

    user_repository.soft_delete(session, user.id)
    session.commit()

    assert user_repository.get_by_role(session, UserRole.EDITOR) == []