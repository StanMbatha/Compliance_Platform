"""
app/ui/login_view.py

The login screen -- the actual entry point of the running app now,
shown before MainWindow. This is what makes "User responsible" in the
Phase 15 audit trail meaningful: nothing else in the UI knows who's
using the app until this screen sets AuthSession.

Note the AuthSession.login(user) call happens INSIDE the `with
get_session()` block, not after -- see the comment on AuthSession.login
in auth_service.py for why that ordering matters.
"""

import tkinter as tk
from tkinter import ttk

from app.database import get_session
from app.services.auth_service import AuthenticationError, AuthSession, authenticate
from app.ui.theme import apply_theme


class LoginWindow(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Login - Compliance Management Platform")
        self.geometry("380x280")
        self.resizable(False, False)
        apply_theme(self)
        self._build_widgets()

    def _build_widgets(self) -> None:
        frame = ttk.Frame(self, padding=30)
        frame.pack(fill="both", expand=True)

        ttk.Label(
            frame, text="Compliance Management Platform",
            font=("Segoe UI", 12, "bold"), wraplength=300, justify="center",
        ).pack(pady=(0, 20))

        ttk.Label(frame, text="Username:").pack(anchor="w")
        self.username_var = tk.StringVar()
        username_entry = ttk.Entry(frame, textvariable=self.username_var, width=30)
        username_entry.pack(pady=(0, 10))
        username_entry.focus_set()

        ttk.Label(frame, text="Password:").pack(anchor="w")
        self.password_var = tk.StringVar()
        password_entry = ttk.Entry(frame, textvariable=self.password_var, width=30, show="*")
        password_entry.pack(pady=(0, 10))
        password_entry.bind("<Return>", lambda _event: self._attempt_login())

        self.error_var = tk.StringVar()
        ttk.Label(frame, textvariable=self.error_var, foreground="#dc3545", wraplength=300).pack(
            pady=(0, 10)
        )

        ttk.Button(frame, text="Login", command=self._attempt_login).pack()

    def _attempt_login(self) -> None:
        username = self.username_var.get().strip()
        password = self.password_var.get()

        if not username or not password:
            self.error_var.set("Enter both username and password.")
            return

        with get_session() as session:
            try:
                user = authenticate(session, username, password)
            except AuthenticationError as error:
                self.error_var.set(str(error))
                return

            # Must happen HERE, before this `with` block closes the
            # session -- see AuthSession.login's docstring.
            AuthSession.login(user)

        self.destroy()
