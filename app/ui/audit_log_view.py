"""
app/ui/audit_log_view.py

The Audit Log viewer -- Admin-only, per the roadmap's Phase 15
"Admin-only initially" requirement, enforced via require_permission()
rather than just hiding the sidebar button (so even a determined
Editor/Viewer poking at internals can't open this screen).

Searchable/filterable by entity type and entity id, per the roadmap.
"""

import tkinter as tk
from tkinter import messagebox, ttk

from tksheet import Sheet

from app.database import get_session
from app.repositories.audit_log_repository import audit_log_repository
from app.repositories.user_repository import user_repository
from app.services.auth_service import AuthorizationError, AuthSession, Permission, require_permission
from app.ui.theme import BORDER_COLOR


class AuditLogView(ttk.Frame):
    def __init__(self, parent) -> None:
        super().__init__(parent)
        self._access_denied = False
        self._build_widgets()
        self._load_data()

    def _build_widgets(self) -> None:
        current_user = AuthSession.get_current_user()
        try:
            if current_user is None:
                raise AuthorizationError("You must be logged in.")
            require_permission(current_user, Permission.AUDIT_LOG_VIEW)
        except AuthorizationError as error:
            self._access_denied = True
            ttk.Label(
                self, text=f"Access denied: {error}",
                font=("Segoe UI", 12, "bold"), foreground="#dc3545",
            ).pack(pady=40)
            return

        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x", pady=(0, 10))

        ttk.Label(toolbar, text="Entity Type:").pack(side="left")
        self.entity_type_var = tk.StringVar()
        entity_type_combo = ttk.Combobox(
            toolbar, textvariable=self.entity_type_var, width=20, state="readonly",
            values=["", "Employee", "ComplianceCategory", "ComplianceRecord", "Database"],
        )
        entity_type_combo.pack(side="left", padx=(5, 15))
        entity_type_combo.bind("<<ComboboxSelected>>", lambda _e: self._load_data())

        ttk.Label(toolbar, text="Entity ID:").pack(side="left")
        self.entity_id_var = tk.StringVar()
        entity_id_entry = ttk.Entry(toolbar, textvariable=self.entity_id_var, width=10)
        entity_id_entry.pack(side="left", padx=(5, 15))
        entity_id_entry.bind("<Return>", lambda _e: self._load_data())

        ttk.Button(toolbar, text="Search", command=self._load_data).pack(side="left")
        ttk.Button(toolbar, text="Clear", command=self._clear_filters).pack(
            side="left", padx=(5, 0)
        )

        self.sheet = Sheet(
            self,
            headers=["Timestamp", "User", "Entity", "Action", "Field", "Old Value", "New Value"],
            data=[],
        )
        self.sheet.enable_bindings("single_select", "arrowkeys", "copy")
        self.sheet.set_options(
            table_grid_fg=BORDER_COLOR, header_grid_fg=BORDER_COLOR,
            header_bg="#e6e6e6", table_bg="white",
        )
        self.sheet.pack(fill="both", expand=True)

    def _clear_filters(self) -> None:
        self.entity_type_var.set("")
        self.entity_id_var.set("")
        self._load_data()

    def _load_data(self) -> None:
        if self._access_denied:
            return

        entity_type = self.entity_type_var.get().strip()
        entity_id_text = self.entity_id_var.get().strip()

        with get_session() as session:
            if entity_type and entity_id_text:
                try:
                    entity_id = int(entity_id_text)
                except ValueError:
                    messagebox.showerror("Invalid Entity ID", "Entity ID must be a number.")
                    return
                entries = audit_log_repository.get_by_entity(session, entity_type, entity_id)
            else:
                entries = sorted(
                    audit_log_repository.get_all(session),
                    key=lambda e: e.timestamp, reverse=True,
                )
                if entity_type:
                    entries = [e for e in entries if e.entity_type == entity_type]

            usernames = {u.id: u.username for u in user_repository.get_all(session, include_inactive=True)}

            rows = [
                [
                    entry.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                    usernames.get(entry.user_id, "System") if entry.user_id else "System",
                    f"{entry.entity_type} #{entry.entity_id}",
                    entry.action,
                    entry.field_changed or "",
                    entry.old_value or "",
                    entry.new_value or "",
                ]
                for entry in entries
            ]

        self.sheet.set_sheet_data(rows)

