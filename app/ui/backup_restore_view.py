"""Admin-only backup screen."""

from datetime import datetime
from tkinter import messagebox, ttk

from tksheet import Sheet

from app.services.auth_service import (
    AuthSession, AuthorizationError, Permission, require_permission,
)
from app.services.backup_operations import (
    BackupAuditError, RestoreAuditError,
    create_audited_backup, restore_audited_backup,
)
from app.services.backup_service import list_backups, validate_backup
from app.ui.theme import BORDER_COLOR


class BackupRestoreView(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self._backup_paths = []

        if not self._allowed():
            ttk.Label(
                self, text="Access denied: administrator access required.",
                foreground="#dc3545", font=("Segoe UI", 12, "bold"),
            ).pack(pady=40)
            return

        ttk.Label(
            self, text="Backup & Restore",
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        ttk.Label(
            self,
            text="Database backups include employee records, users and audit history.",
            wraplength=650,
        ).pack(anchor="w", pady=(0, 12))

        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x", pady=(0, 10))

        ttk.Button(
            toolbar, text="Create Backup", command=self._create_backup,
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar, text="Validate Selected", command=self._validate_selected,
        ).pack(side="left", padx=(0, 8))
        self.restore_button = ttk.Button(
            toolbar,
            text="Restore Selected",
            command=self._restore_selected,
        )
        self.restore_button.pack(side="left", padx=(0, 8))

        ttk.Button(
            toolbar, text="Refresh", command=self._load_backups,
        ).pack(side="left")

        self.sheet = Sheet(
            self,
            headers=["Backup File", "Modified (local time)", "Size (KB)"],
            data=[],
        )
        self.sheet.enable_bindings(
            "single_select", "row_select", "arrowkeys", "copy",
            "column_width_resize",
        )
        self.sheet.set_options(
            table_grid_fg=BORDER_COLOR,
            header_grid_fg=BORDER_COLOR,
            header_bg="#e6e6e6",
            table_bg="white",
        )
        self.sheet.pack(fill="both", expand=True)

        self.status_label = ttk.Label(
            self, text="Click the row number on the left to select a backup.",
        )
        self.status_label.pack(anchor="w", pady=(10, 0))
        self._load_backups()

    def _allowed(self):
        actor = AuthSession.get_current_user()
        if actor is None:
            return False
        try:
            require_permission(actor, Permission.BACKUP_RESTORE)
        except AuthorizationError:
            return False
        return True

    def _load_backups(self):
        if not self._allowed():
            return
        try:
            paths = list_backups()
            rows = []
            for path in paths:
                details = path.stat()
                rows.append([
                    path.name,
                    datetime.fromtimestamp(details.st_mtime).strftime(
                        "%Y-%m-%d %H:%M:%S"
                    ),
                    f"{details.st_size / 1024:.1f}",
                ])
            self.sheet.set_sheet_data(rows)
            self._backup_paths = paths
            self.status_label.config(
                text=f"{len(paths)} backup(s). Select using the row number.",
            )
        except Exception as error:
            self._backup_paths = []
            self.sheet.set_sheet_data([])
            self.status_label.config(text="Could not load backups.")
            messagebox.showerror("Backup list error", str(error), parent=self)

    def _selected_path(self):
        rows = self.sheet.get_selected_rows()
        if len(rows) != 1:
            messagebox.showinfo(
                "Select a backup",
                "Click one row number on the left of the grid.",
                parent=self,
            )
            return None
        index = next(iter(rows))
        if not 0 <= index < len(self._backup_paths):
            return None
        return self._backup_paths[index]

    def _create_backup(self):
        if not self._allowed():
            return
        try:
            path = create_audited_backup()
        except BackupAuditError as error:
            messagebox.showwarning("Backup audit warning", str(error), parent=self)
            self._load_backups()
        except Exception as error:
            messagebox.showerror("Backup failed", str(error), parent=self)
        else:
            self._load_backups()
            messagebox.showinfo("Backup created", f"Saved to:\n{path}", parent=self)

    def _validate_selected(self):
        if not self._allowed():
            return
        path = self._selected_path()
        if path is None:
            return
        try:
            if not path.is_file():
                raise FileNotFoundError("This backup no longer exists. Click Refresh.")
            valid, message = validate_backup(path)
        except Exception as error:
            messagebox.showerror("Validation failed", str(error), parent=self)
            return
        if valid:
            messagebox.showinfo("Backup validation", message, parent=self)
        else:
            messagebox.showerror("Backup validation", message, parent=self)


    def _restore_selected(self):
        if not self._allowed():
            return

        path = self._selected_path()
        if path is None:
            return

        if not path.is_file():
            messagebox.showerror(
                "Restore failed",
                "This backup no longer exists. Click Refresh.",
                parent=self,
            )
            return

        confirmed = messagebox.askyesno(
            "Confirm database restoration",
            "WARNING: This will replace the current database "
            "with the selected backup.\n\n"
            f"Selected backup:\n{path.name}\n\n"
            "A safety backup will be created automatically.\n"
            "The application will close after restoration.\n\n"
            "Do you want to continue?",
            icon="warning",
            parent=self,
        )
        if not confirmed:
            return

        try:
            safety_path = restore_audited_backup(path)
        except RestoreAuditError as error:
            messagebox.showwarning(
                "Restored with audit warning",
                str(error),
                parent=self,
            )
            self.winfo_toplevel().destroy()
            return
        except Exception as error:
            session_ended = AuthSession.get_current_user() is None
            message = str(error)
            if session_ended:
                message += (
                    "\n\nYour session has ended. The application will close. "
                    "Please restart it and log in again."
                )
            messagebox.showerror(
                "Restore failed",
                message,
                parent=self,
            )
            if session_ended:
                self.winfo_toplevel().destroy()
            return

        messagebox.showinfo(
            "Restore completed",
            "The database was restored successfully.\n\n"
            f"Safety backup:\n{safety_path}\n\n"
            "The application will now close. "
            "Please restart it and log in again.",
            parent=self,
        )
        self.winfo_toplevel().destroy()

