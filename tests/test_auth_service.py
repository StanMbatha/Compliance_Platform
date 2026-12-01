"""
tests/test_auth_service.py
"""

import pytest

from app.models import UserRole
from app.services.auth_service import (
    AuthenticationError,
    AuthorizationError,
    AuthSession,
    CurrentUser,
    Permission,
    admin_reset_password,
    authenticate,
    change_password,
    has_permission,
    hash_password,
    register_user,
    require_permission,
    validate_password_strength,
    verify_password,
)


# --- Password strength & hashing ---

def test_validate_password_strength_rejects_too_short():
    with pytest.raises(ValueError, match="at least 8 characters"):
        validate_password_strength("abc123")


def test_validate_password_strength_rejects_no_digit():
    with pytest.raises(ValueError, match="at least one number"):
        validate_password_strength("abcdefgh")


def test_validate_password_strength_rejects_no_letter():
    with pytest.raises(ValueError, match="at least one letter"):
        validate_password_strength("12345678")


def test_validate_password_strength_accepts_valid_password():
    validate_password_strength("Safe1234")  # should not raise


def test_hash_password_never_stores_plain_text():
    hashed = hash_password("Safe1234")
    assert hashed != "Safe1234"
    assert hashed.startswith("$2b$")  # bcrypt's standard hash prefix


def test_verify_password_correct_and_incorrect():
    hashed = hash_password("Safe1234")
    assert verify_password("Safe1234", hashed) is True
    assert verify_password("WrongPassword1", hashed) is False


# --- Registration ---

def test_register_user_creates_account_with_hashed_password(session):
    user = register_user(session, "jsmith", "Safe1234", UserRole.EDITOR)
    session.commit()

    assert user.username == "jsmith"
    assert user.password_hash != "Safe1234"
    assert user.role == UserRole.EDITOR


def test_register_user_rejects_duplicate_username(session):
    register_user(session, "duplicate", "Safe1234", UserRole.VIEWER)
    session.commit()

    with pytest.raises(ValueError, match="already taken"):
        register_user(session, "duplicate", "Different1", UserRole.VIEWER)


def test_register_user_rejects_weak_password(session):
    with pytest.raises(ValueError):
        register_user(session, "weakpw", "weak", UserRole.VIEWER)


# --- Login ---

def test_authenticate_success_updates_last_login(session):
    register_user(session, "logintest", "Safe1234", UserRole.EDITOR)
    session.commit()
    assert user_has_no_login_yet(session, "logintest")

    user = authenticate(session, "logintest", "Safe1234")
    session.commit()

    assert user.username == "logintest"
    assert user.last_login_at is not None


def user_has_no_login_yet(session, username) -> bool:
    from app.repositories.user_repository import user_repository
    return user_repository.get_by_username(session, username).last_login_at is None


def test_authenticate_wrong_password_raises(session):
    register_user(session, "wrongpwtest", "Safe1234", UserRole.EDITOR)
    session.commit()

    with pytest.raises(AuthenticationError, match="Invalid username or password"):
        authenticate(session, "wrongpwtest", "IncorrectPass1")


def test_authenticate_nonexistent_user_raises_same_message(session):
    """
    Same error message as a wrong password (checked above) â€” this
    test locks in that the message doesn't leak whether the username
    exists.
    """
    with pytest.raises(AuthenticationError, match="Invalid username or password"):
        authenticate(session, "no_such_user", "Whatever123")


def test_authenticate_deactivated_account_raises_distinct_message(session):
    from app.repositories.user_repository import user_repository

    user = register_user(session, "deactivated", "Safe1234", UserRole.VIEWER)
    session.commit()
    user_repository.soft_delete(session, user.id)
    session.commit()

    with pytest.raises(AuthenticationError, match="deactivated"):
        authenticate(session, "deactivated", "Safe1234")


# --- Password management ---

def test_change_password_success(session):
    user = register_user(session, "changepw", "OldPass123", UserRole.VIEWER)
    session.commit()

    change_password(session, user.id, "OldPass123", "NewPass456")
    session.commit()

    # Old password no longer works, new one does
    with pytest.raises(AuthenticationError):
        authenticate(session, "changepw", "OldPass123")
    authenticate(session, "changepw", "NewPass456")  # should not raise


def test_change_password_rejects_wrong_current_password(session):
    user = register_user(session, "changepwfail", "OldPass123", UserRole.VIEWER)
    session.commit()

    with pytest.raises(AuthenticationError, match="Current password is incorrect"):
        change_password(session, user.id, "WrongOldPass1", "NewPass456")


def test_admin_reset_password_skips_old_password_check(session):
    user = register_user(session, "forgotpw", "OldPass123", UserRole.VIEWER)
    session.commit()

    admin_reset_password(session, user.id, "AdminSet456")
    session.commit()

    authenticate(session, "forgotpw", "AdminSet456")  # should not raise


# --- Permissions ---

def test_admin_has_every_permission():
    for permission in Permission:
        assert has_permission(UserRole.ADMIN, permission) is True


def test_editor_can_create_employees_but_not_manage_users():
    assert has_permission(UserRole.EDITOR, Permission.EMPLOYEE_CREATE) is True
    assert has_permission(UserRole.EDITOR, Permission.USER_MANAGE) is False


def test_viewer_is_read_only():
    assert has_permission(UserRole.VIEWER, Permission.EMPLOYEE_VIEW) is True
    assert has_permission(UserRole.VIEWER, Permission.EMPLOYEE_CREATE) is False
    assert has_permission(UserRole.VIEWER, Permission.COMPLIANCE_RECORD_CREATE) is False


def test_require_permission_raises_for_denied_action(session):
    user = register_user(session, "vieweronly", "Safe1234", UserRole.VIEWER)
    session.commit()

    with pytest.raises(AuthorizationError, match="does not have permission"):
        require_permission(user, Permission.EMPLOYEE_CREATE)


def test_require_permission_raises_for_deactivated_account(session):
    from app.repositories.user_repository import user_repository

    user = register_user(session, "deactivatedperm", "Safe1234", UserRole.ADMIN)
    session.commit()
    user_repository.soft_delete(session, user.id)
    session.commit()

    with pytest.raises(AuthorizationError, match="deactivated"):
        require_permission(user, Permission.EMPLOYEE_VIEW)


def test_require_permission_allows_valid_action(session):
    user = register_user(session, "editorperm", "Safe1234", UserRole.EDITOR)
    session.commit()

    require_permission(user, Permission.EMPLOYEE_CREATE)  # should not raise


def test_auth_session_stores_plain_data_not_a_live_database_object(session):
    """
    Regression test for a real bug: AuthSession used to store the raw
    User object, which becomes unusable once the database session
    that fetched it closes. It must store a plain CurrentUser instead.
    """
    user = register_user(session, "plaintest", "Safe1234", UserRole.VIEWER)
    session.commit()

    AuthSession.login(user)
    current = AuthSession.get_current_user()

    assert isinstance(current, CurrentUser)
    assert not hasattr(current, "_sa_instance_state")  # proves it's NOT an ORM object

    AuthSession.logout()  # avoid leaking state into the next test


# --- AuthSession ---

def test_auth_session_login_logout_flow(session):
    assert AuthSession.is_logged_in() is False
    assert AuthSession.get_current_user() is None

    user = register_user(session, "sessiontest", "Safe1234", UserRole.EDITOR)
    session.commit()

    AuthSession.login(user)
    assert AuthSession.is_logged_in() is True
    assert AuthSession.get_current_user().username == "sessiontest"

    AuthSession.logout()
    assert AuthSession.is_logged_in() is False
    assert AuthSession.get_current_user() is None

