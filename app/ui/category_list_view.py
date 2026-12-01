"""
app/ui/category_list_view.py

The Compliance Category management screen. This is the piece that
makes the platform generic, per the roadmap: an Admin creates
categories like "Dozer Licence" or "First Aid" here as DATA -- no
Python code change is ever needed to add a new licence type.
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tksheet import Sheet

from app.database import get_session
from app.repositories.compliance_category_repository import compliance_category_repository
from app.services.excel_import import (
    commit_category_import,
    create_category_import_template,
    parse_category_import,
)
from app.ui.category_form_view import CategoryFormView
from app.ui.import_preview_dialog import ImportPreviewDialog
from app.ui.theme import BORDER_COLOR


class CategoryListView(ttk.Frame):
    HEADERS = ["Name", "Description", "Warning Period (days)", "Requires Expiry", "Status"]

    def __init__(self, parent) -> None:
        super().__init__(parent)
        self._category_ids: list[int] = []
        self._build_widgets()
        self._load_categories()

    def _build_widgets(self) -> None:
        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x", pady=(0, 10))

        ttk.Label(toolbar, text="Search:").pack(side="left")
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=30)
        search_entry.pack(side="left", padx=(5, 5))
        search_entry.bind("<Return>", lambda _event: self._load_categories())

        ttk.Button(toolbar, text="Search", command=self._load_categories).pack(side="left")
        ttk.Button(toolbar, text="Clear", command=self._clear_search).pack(
            side="left", padx=(5, 15)
        )

        self.show_inactive_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            toolbar,
            text="Show inactive categories",
            variable=self.show_inactive_var,
            command=self._load_categories,
        ).pack(side="left")

        ttk.Button(toolbar, text="+ Add Category", command=self._open_add_form).pack(
            side="right"
        )
        ttk.Button(toolbar, text="Edit Selected", command=self._open_edit_form).pack(
            side="right", padx=(0, 10)
        )
        ttk.Button(
            toolbar, text="Deactivate/Reactivate", command=self._toggle_active_status
        ).pack(side="right", padx=(0, 10))

        import_row = ttk.Frame(self)
        import_row.pack(fill="x", pady=(0, 10))
        ttk.Button(
            import_row, text="Download Import Template", command=self._download_template,
        ).pack(side="left")
        ttk.Button(
            import_row, text="Import Categories from Excel", command=self._import_categories,
        ).pack(side="left", padx=(10, 0))

        self.sheet = Sheet(self, headers=self.HEADERS, data=[])
        self.sheet.enable_bindings(
            "single_select", "row_select", "column_width_resize", "arrowkeys", "copy",
        )
        self.sheet.set_options(
            table_grid_fg=BORDER_COLOR,
            header_grid_fg=BORDER_COLOR,
            header_bg="#e6e6e6",
            table_bg="white",
        )
        self.sheet.pack(fill="both", expand=True)

    def _clear_search(self) -> None:
        self.search_var.set("")
        self._load_categories()

    def _download_template(self) -> None:
        filepath = filedialog.asksaveasfilename(
            defaultextension=".xlsx", initialfile="category_import_template.xlsx",
            filetypes=[("Excel Workbook", "*.xlsx")],
        )
        if not filepath:
            return
        create_category_import_template(filepath)
        messagebox.showinfo("Template saved", f"Saved to:\n{filepath}")

    def _import_categories(self) -> None:
        filepath = filedialog.askopenfilename(filetypes=[("Excel Workbook", "*.xlsx")])
        if not filepath:
            return

        with get_session() as session:
            preview = parse_category_import(session, filepath)

        def row_to_display(row: dict) -> list[str]:
            return [
                row["name"], row["description"] or "",
                str(row["warning_period_days"]), "Yes" if row["requires_expiry"] else "No",
            ]

        ImportPreviewDialog(
            self.winfo_toplevel(),
            title="Import Categories",
            preview=preview,
            commit_fn=commit_category_import,
            column_headers=["Name", "Description", "Warning Period (days)", "Requires Expiry"],
            row_to_display=row_to_display,
            on_committed=self._load_categories,
        )

    def _get_selected_category_id(self) -> int | None:
        selected_rows = self.sheet.get_selected_rows()
        if not selected_rows:
            messagebox.showinfo("No selection", "Click on a category row first.")
            return None
        row_index = next(iter(selected_rows))
        if row_index >= len(self._category_ids):
            messagebox.showinfo("No selection", "Click on a category row first.")
            return None
        return self._category_ids[row_index]

    def _open_add_form(self) -> None:
        CategoryFormView(self.winfo_toplevel(), on_saved=self._load_categories)

    def _open_edit_form(self) -> None:
        category_id = self._get_selected_category_id()
        if category_id is None:
            return
        CategoryFormView(
            self.winfo_toplevel(), on_saved=self._load_categories, category_id=category_id
        )

    def _toggle_active_status(self) -> None:
        category_id = self._get_selected_category_id()
        if category_id is None:
            return

        with get_session() as session:
            category = compliance_category_repository.get_by_id(session, category_id)
            if category is None:
                messagebox.showerror("Not found", "This category no longer exists.")
                return

            if category.is_active:
                confirmed = messagebox.askyesno(
                    "Deactivate category",
                    f"Deactivate '{category.name}'? It will be hidden from new-record "
                    "pickers, but existing records referencing it are kept.",
                )
                if not confirmed:
                    return
                compliance_category_repository.soft_delete(session, category_id)
            else:
                compliance_category_repository.reactivate(session, category_id)

        self._load_categories()

    def _load_categories(self) -> None:
        query = self.search_var.get().strip().lower()

        with get_session() as session:
            categories = compliance_category_repository.get_all(
                session, include_inactive=self.show_inactive_var.get()
            )
            if query:
                categories = [c for c in categories if query in c.name.lower()]

            rows = []
            self._category_ids = []
            for cat in categories:
                self._category_ids.append(cat.id)
                rows.append([
                    cat.name,
                    cat.description or "",
                    str(cat.warning_period_days),
                    "Yes" if cat.requires_expiry else "No",
                    "Active" if cat.is_active else "Inactive",
                ])

        self.sheet.set_sheet_data(rows)
