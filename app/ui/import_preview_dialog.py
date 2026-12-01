"""
app/ui/import_preview_dialog.py

Generic import preview dialog, reused for both Employee and Category
imports (Phase 14). Shows how many rows are ready to import and how
many have errors, lets the user see both in detail, and only commits
to the database when they explicitly click "Commit Import" -- nothing
is saved just from opening a file.
"""

import tkinter as tk
from tkinter import messagebox, ttk

from tksheet import Sheet

from app.database import get_session
from app.ui.theme import BORDER_COLOR


class ImportPreviewDialog(tk.Toplevel):
    def __init__(
        self,
        parent,
        title: str,
        preview: dict,
        commit_fn,
        column_headers: list[str],
        row_to_display,
        on_committed=None,
    ) -> None:
        """
        preview: {"valid_rows": [...], "errors": [{"row": n, "messages": [...]}]}
        commit_fn(session, valid_rows) -> int (number actually created)
        row_to_display(row_dict) -> list of values matching column_headers,
            for showing a valid row in the preview grid.
        """
        super().__init__(parent)
        self.preview = preview
        self.commit_fn = commit_fn
        self.row_to_display = row_to_display
        self.on_committed = on_committed

        self.title(title)
        self.geometry("800x550")
        self.transient(parent)
        self.grab_set()

        self._build_widgets(column_headers)

    def _build_widgets(self, column_headers: list[str]) -> None:
        valid_count = len(self.preview["valid_rows"])
        error_count = len(self.preview["errors"])

        summary = ttk.Frame(self, padding=15)
        summary.pack(fill="x")
        ttk.Label(
            summary,
            text=f"{valid_count} row(s) ready to import, {error_count} row(s) with errors",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w")

        ttk.Label(self, text="Ready to Import", font=("Segoe UI", 10, "bold")).pack(
            anchor="w", padx=15, pady=(10, 5)
        )
        valid_rows_display = [self.row_to_display(row) for row in self.preview["valid_rows"]]
        self.valid_sheet = Sheet(self, headers=column_headers, data=valid_rows_display, height=180)
        self.valid_sheet.enable_bindings("single_select", "arrowkeys", "copy")
        self.valid_sheet.set_options(
            table_grid_fg=BORDER_COLOR, header_grid_fg=BORDER_COLOR,
            header_bg="#e6e6e6", table_bg="white",
        )
        self.valid_sheet.pack(fill="both", expand=True, padx=15)

        if self.preview["errors"]:
            ttk.Label(
                self, text="Rows With Errors (not imported)", font=("Segoe UI", 10, "bold")
            ).pack(anchor="w", padx=15, pady=(10, 5))

            error_rows = [
                [str(e["row"]), "; ".join(e["messages"])] for e in self.preview["errors"]
            ]
            self.error_sheet = Sheet(
                self, headers=["Row", "Problem"], data=error_rows, height=120,
            )
            self.error_sheet.enable_bindings("single_select", "arrowkeys", "copy")
            self.error_sheet.set_options(
                table_grid_fg=BORDER_COLOR, header_grid_fg=BORDER_COLOR,
                header_bg="#f8d7da", table_bg="white",
            )
            self.error_sheet.pack(fill="both", expand=True, padx=15, pady=(0, 10))

        button_row = ttk.Frame(self, padding=15)
        button_row.pack(fill="x")
        commit_button = ttk.Button(
            button_row, text=f"Commit Import ({valid_count} rows)", command=self._commit,
        )
        commit_button.pack(side="left")
        if valid_count == 0:
            commit_button.state(["disabled"])
        ttk.Button(button_row, text="Cancel", command=self.destroy).pack(side="left", padx=10)

    def _commit(self) -> None:
        with get_session() as session:
            created_count = self.commit_fn(session, self.preview["valid_rows"])

        messagebox.showinfo("Import complete", f"{created_count} row(s) imported successfully.")
        if self.on_committed:
            self.on_committed()
        self.destroy()
