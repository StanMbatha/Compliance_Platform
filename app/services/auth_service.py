"""
app/services/auth_service.py

Everything related to WHO is allowed to do WHAT. Per the roadmap:
- Login, password hashing, account activation/deactivation, password
  management -> this file.
- Deciding whether a given role can perform a given action
  ("permission checking" / "protected functionality") -> also this
  file, via has_permission() / require_permission().

Nothing outside this file should ever call bcrypt directly, or check
`user.role == UserRole.ADMIN` by hand -- every permission decision goes
through require_permission(), so the rule lives in exactly one place.
"""

import enum
from datetime import datetime, timezone
from typing import NamedTuple

import bcrypt
from sqlalchemy.orm import Session

from app.models import User, UserRole
from app.repositories.user_repository import user_repository


class AuthenticationError(Exception):
    """Raised when login itself fails (bad credentials, deactivated account)."""


class AuthorizationError(Exception):
    """Raised when a logged-in user tries to do something their role doesn't allow."""


# --------------------------------------------------------------------------
# Password hashing & strength
# --------------------------------------------------------------------------

def validate_password_strength(password: str) -> None:
    """
    Deliberately simple rules suited to a small mining-operation user
    base (a handful of Admin/Editor/Viewer accounts), not a public
    consumer app. Raises ValueError with a message the UI can show
    directly to the user.
    """
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not any(char.isdigit() for char in password):
        raise ValueError("Password must contain at least one number.")
    if not any(char.isalpha() for char in password):
        raise ValueError("Password must contain at least one letter.")


def hash_password(password: str) -> str:
    validate_password_strength(password)
    hashed_bytes = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed_bytes.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


# --------------------------------------------------------------------------
# Accounts
# --------------------------------------------------------------------------

def register_user(session: Session, username: str, password: str, role: UserRole) -> User:
    """
    Creates a new login account. Raises ValueError if the username is
    already taken or the password doesn't meet strength rules -- both
    BEFORE anything touches the database.
    """
    if user_repository.get_by_username(session, username) is not None:
        raise ValueError(f"Username '{username}' is already taken.")

    password_hash = hash_password(password)
    return user_repository.create(
        session, username=username, password_hash=password_hash, role=role,
    )


def change_password(session: Session, user_id: int, old_password: str, new_password: str) -> None:
    """
    Requires the CURRENT password to change it -- this is the
    self-service path. An Admin resetting someone else's forgotten
    password is a different, deliberately separate operation
    (admin_reset_password below), since it skips this check.
    """
    user = user_repository.get_by_id(session, user_id)
    if user is None:
        raise ValueError("User not found.")
    if not verify_password(old_password, user.password_hash):
        raise AuthenticationError("Current password is incorrect.")

    user.password_hash = hash_password(new_password)
    session.flush()


def admin_reset_password(session: Session, user_id: int, new_password: str) -> None:
    """
    An Admin setting someone else's password directly (e.g. after a
    forgotten-password support request), bypassing the old-password
    check. Callers MUST call require_permission(acting_admin,
    "user.manage") before calling this -- this function itself doesn't
    know who's calling it, only what to do once permission is granted.
    """
    user = user_repository.get_by_id(session, user_id)
    if user is None:
        raise ValueError("User not found.")
    user.password_hash = hash_password(new_password)
    session.flush()


def authenticate(session: Session, username: str, password: str) -> User:
    """
    The login flow. Deliberately gives the SAME error message for "no
    such user" and "wrong password", to avoid revealing which
    usernames exist. A deactivated account gets its own distinct
    message, since that's an account-management fact rather than a
    credentials guess.
    """
    user = user_repository.get_by_username(session, username)
    if user is None:
        raise AuthenticationError("Invalid username or password.")

    if not user.is_active:
        raise AuthenticationError("This account has been deactivated.")

    if not verify_password(password, user.password_hash):
        raise AuthenticationError("Invalid username or password.")

    user.last_login_at = datetime.now(timezone.utc)
    session.flush()
    return user


# --------------------------------------------------------------------------
# Permissions
# --------------------------------------------------------------------------

class Permission(str, enum.Enum):
    """
    Every protectable action in the system, as an enum rather than
    free strings -- a typo in a permission name now fails at import
    time (or with an IDE warning) instead of silently granting/denying
    the wrong thing at runtime.
    """
    EMPLOYEE_VIEW = "employee.view"
    EMPLOYEE_CREATE = "employee.create"
    EMPLOYEE_EDIT = "employee.edit"
    EMPLOYEE_DEACTIVATE = "employee.deactivate"

    COMPLIANCE_RECORD_VIEW = "compliance_record.view"
    COMPLIANCE_RECORD_CREATE = "compliance_record.create"
    COMPLIANCE_RECORD_EDIT = "compliance_record.edit"

    CATEGORY_VIEW = "category.view"
    CATEGORY_MANAGE = "category.manage"        # create/edit/deactivate categories

    DEPARTMENT_VIEW = "department.view"
    DEPARTMENT_MANAGE = "department.manage"

    REPORTS_VIEW = "reports.view"
    AUDIT_LOG_VIEW = "audit_log.view"

    USER_MANAGE = "user.manage"                # create accounts, reset passwords, change roles
    BACKUP_RESTORE = "backup.restore"


# Editors do day-to-day data entry: employees and compliance records,
# plus everything Viewers can do. They cannot manage users, categories,
# departments, or restore backups -- those are Admin-only per the
# roadmap's Phase 9 design.
_EDITOR_PERMISSIONS = {
    Permission.EMPLOYEE_VIEW,
    Permission.EMPLOYEE_CREATE,
    Permission.EMPLOYEE_EDIT,
    Permission.COMPLIANCE_RECORD_VIEW,
    Permission.COMPLIANCE_RECORD_CREATE,
    Permission.COMPLIANCE_RECORD_EDIT,
    Permission.CATEGORY_VIEW,
    Permission.DEPARTMENT_VIEW,
    Permission.REPORTS_VIEW,
}

# Viewers are read-only, full stop.
_VIEWER_PERMISSIONS = {
    Permission.EMPLOYEE_VIEW,
    Permission.COMPLIANCE_RECORD_VIEW,
    Permission.CATEGORY_VIEW,
    Permission.DEPARTMENT_VIEW,
    Permission.REPORTS_VIEW,
}

# None here means "every permission" for Admin, rather than listing
# all of them out and risking the list drifting out of sync as new
# Permission values get added later.
_ROLE_PERMISSIONS: dict[UserRole, set[Permission] | None] = {
    UserRole.ADMIN: None,
    UserRole.EDITOR: _EDITOR_PERMISSIONS,
    UserRole.VIEWER: _VIEWER_PERMISSIONS,
}


def has_permission(role: UserRole, permission: Permission) -> bool:
    allowed = _ROLE_PERMISSIONS[role]
    return allowed is None or permission in allowed


def require_permission(user, permission: Permission) -> None:
    """
    The guard every protected action calls FIRST, before doing
    anything else. Accepts either a live User (as used inside a
    `with get_session()` block) or a CurrentUser (as returned by
    AuthSession.get_current_user()) -- both expose .is_active and
    .role. Raises AuthorizationError with a message the UI can show
    directly, rather than returning a bool the caller might forget to
    check.
    """
    if not user.is_active:
        raise AuthorizationError("This account has been deactivated.")
    if not has_permission(user.role, permission):
        raise AuthorizationError(
            f"Your role ({user.role.value}) does not have permission to: {permission.value}"
        )


# --------------------------------------------------------------------------
# Current session (desktop app: one user logged in per running instance)
# --------------------------------------------------------------------------

class CurrentUser(NamedTuple):
    """
    A plain snapshot of the fields the rest of the app actually needs
    about the logged-in user -- id, username, role, is_active. NOT a
    live database object: a User fetched inside `with get_session()`
    becomes unusable the moment that block closes (its attributes
    expire and touching them raises DetachedInstanceError), but this
    plain tuple has no such lifetime -- it's safe to hold for as long
    as the app is running.
    """
    id: int
    username: str
    role: UserRole
    is_active: bool


class AuthSession:
    """
    Tracks who's currently logged in, for the lifetime of the running
    desktop application. This is NOT a web session with tokens or
    expiry -- for a single-user desktop app, "who is logged in" is
    simply "whoever last called login() in this process."
    """
    _current_user: CurrentUser | None = None

    @classmethod
    def login(cls, user: User) -> None:
        """
        Accepts the User object authenticate() just returned, but
        immediately extracts it into a plain CurrentUser -- this must
        be called BEFORE the `with get_session()` block that fetched
        `user` closes, since that's the last moment its attributes
        are guaranteed readable.
        """
        cls._current_user = CurrentUser(
            id=user.id, username=user.username, role=user.role, is_active=user.is_active,
        )

    @classmethod
    def logout(cls) -> None:
        cls._current_user = None

    @classmethod
    def get_current_user(cls) -> CurrentUser | None:
        return cls._current_user

    @classmethod
    def is_logged_in(cls) -> bool:
        return cls._current_user is not None
