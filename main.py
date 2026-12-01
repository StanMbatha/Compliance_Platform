"""
main.py

Entry point for the Compliance Management Platform desktop
application. This is the file Visual Studio should be set as the
Startup File for -- right-click it in Solution Explorer > "Set as
Startup File" -- so pressing F5 launches this.

As of Phase 15, the app requires login before showing MainWindow --
this is what makes the audit trail's "User responsible" field
meaningful. If login is cancelled (window closed without success),
the app exits without ever opening MainWindow.
"""

from app.database import init_db
from app.services.auth_service import AuthSession
from app.ui.login_view import LoginWindow
from app.ui.main_window import MainWindow


def main() -> None:
    # Safety net for local dev: makes sure tables exist even if
    # someone runs the app before running `alembic upgrade head`.
    # In Phase 24 (packaging), real deployments will rely on Alembic
    # migrations exclusively -- this stays as a convenience, not the
    # source of truth.
    init_db()

    login = LoginWindow()
    login.mainloop()

    if not AuthSession.is_logged_in():
        return  # window was closed without a successful login

    app = MainWindow()
    app.mainloop()


if __name__ == "__main__":
    main()
