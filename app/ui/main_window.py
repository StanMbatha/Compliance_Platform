import tkinter as tk
from tkinter import ttk

from app.ui.audit_log_view import AuditLogView
from app.ui.backup_restore_view import BackupRestoreView
from app.services.auth_service import AuthSession, Permission, has_permission
from app.ui.category_list_view import CategoryListView
from app.ui.dashboard_view import DashboardView
from app.ui.employee_list_view import EmployeeListView
from app.ui.theme import BORDER_COLOR, apply_theme


class MainWindow(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Compliance Management Platform")
        self.geometry("1000x650")
        self.minsize(800, 500)

        apply_theme(self)
        self._build_layout()

    def _build_layout(self) -> None:
        self.sidebar = ttk.Frame(self, width=180, padding=10)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        ttk.Label(
            self.sidebar, text="Navigation", font=("Segoe UI", 11, "bold")
        ).pack(anchor="w", pady=(0, 10))

        ttk.Button(self.sidebar, text="Employees", command=self._show_employees).pack(
            fill="x", pady=2
        )
        ttk.Button(
            self.sidebar, text="Compliance Categories", command=self._show_categories
        ).pack(fill="x", pady=2)
        ttk.Button(
            self.sidebar, text="Compliance Records", command=self._show_placeholder
        ).pack(fill="x", pady=2)
        ttk.Button(self.sidebar, text="Dashboard", command=self._show_dashboard).pack(
            fill="x", pady=2
        )
        ttk.Button(self.sidebar, text="Audit Log", command=self._show_audit_log).pack(
            fill="x", pady=2
        )

        actor = AuthSession.get_current_user()
        if (
            actor is not None
            and actor.is_active
            and has_permission(actor.role, Permission.BACKUP_RESTORE)
        ):
            ttk.Button(
                self.sidebar, text="Backup & Restore",
                command=self._show_backups,
            ).pack(fill="x", pady=2)

        divider = tk.Frame(self, width=1, background=BORDER_COLOR)
        divider.pack(side="left", fill="y")

        self.content = ttk.Frame(self, padding=20)
        self.content.pack(side="left", fill="both", expand=True)

        self._show_employees()

    def _show_employees(self) -> None:
        for widget in self.content.winfo_children():
            widget.destroy()
        EmployeeListView(self.content).pack(fill="both", expand=True)

    def _show_categories(self) -> None:
        for widget in self.content.winfo_children():
            widget.destroy()
        CategoryListView(self.content).pack(fill="both", expand=True)

    def _show_dashboard(self) -> None:
        for widget in self.content.winfo_children():
            widget.destroy()
        DashboardView(self.content).pack(fill="both", expand=True)

    def _show_audit_log(self) -> None:
        for widget in self.content.winfo_children():
            widget.destroy()
        AuditLogView(self.content).pack(fill="both", expand=True)

    def _show_backups(self) -> None:
        for widget in self.content.winfo_children():
            widget.destroy()
        BackupRestoreView(self.content).pack(fill="both", expand=True)

    def _show_placeholder(self) -> None:
        for widget in self.content.winfo_children():
            widget.destroy()
        ttk.Label(
            self.content,
            text="Compliance Management Platform\n\nEmployee screen coming in the next step.",
            font=("Segoe UI", 12),
            justify="center",
        ).pack(expand=True)

