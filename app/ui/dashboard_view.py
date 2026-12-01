"""
app/ui/dashboard_view.py

The operational homepage: top-line KPIs plus department and category
breakdowns, built entirely on top of app/services/dashboard_stats.py.
This screen contains NO business logic of its own -- it only displays
numbers that module already calculated and tested.
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tksheet import Sheet

from app.database import get_session
from app.services.dashboard_stats import (
    get_category_breakdown,
    get_department_breakdown,
    get_overall_stats,
)
from app.services.excel_export import (
    export_department_report,
    export_employee_compliance_matrix,
    export_expired_items,
    export_expiring_items,
    export_full_data_backup,
)
from app.ui.theme import BORDER_COLOR

_KPI_DEFS = [
    ("total_employees", "Total Employees", "#1a5276"),
    ("fully_compliant_employees", "Compliant Employees", "#28a745"),
    ("employees_with_expired_items", "Non-Compliant Employees", "#dc3545"),
    ("expired_records_count", "Expired Items", "#dc3545"),
    ("expiring_within_30_days_count", "Expiring in 30 Days", "#ffc107"),
    ("expiring_within_90_days_count", "Expiring in 90 Days", "#fd7e14"),
]


class DashboardView(ttk.Frame):
    def __init__(self, parent) -> None:
        super().__init__(parent)
        self._kpi_labels: dict[str, tk.StringVar] = {}
        self._department_ids: list[int] = []
        self._build_widgets()
        self._load_data()

    def _build_widgets(self) -> None:
        # --- KPI cards row ---
        kpi_row = ttk.Frame(self)
        kpi_row.pack(fill="x", pady=(0, 15))

        for key, title, color in _KPI_DEFS:
            card = tk.Frame(
                kpi_row, background=color, highlightthickness=1,
                highlightbackground=BORDER_COLOR,
            )
            card.pack(side="left", fill="both", expand=True, padx=5)

            value_var = tk.StringVar(value="0")
            self._kpi_labels[key] = value_var

            tk.Label(
                card, textvariable=value_var, font=("Segoe UI", 20, "bold"),
                background=color, foreground="white",
            ).pack(pady=(12, 0))
            tk.Label(
                card, text=title, font=("Segoe UI", 9), background=color,
                foreground="white", wraplength=120, justify="center",
            ).pack(pady=(0, 12))

        # --- Export toolbar ---
        export_row = ttk.Frame(self)
        export_row.pack(fill="x", pady=(0, 15))

        ttk.Label(export_row, text="Reports:", font=("Segoe UI", 10, "bold")).pack(
            side="left", padx=(0, 10)
        )
        ttk.Button(
            export_row, text="Compliance Matrix",
            command=lambda: self._export_simple(export_employee_compliance_matrix, "compliance_matrix.xlsx"),
        ).pack(side="left", padx=3)
        ttk.Button(
            export_row, text="Expired Items",
            command=lambda: self._export_simple(export_expired_items, "expired_items.xlsx"),
        ).pack(side="left", padx=3)
        ttk.Button(
            export_row, text="Expiring in 30 Days",
            command=lambda: self._export_with_days(export_expiring_items, "expiring_30_days.xlsx", 30),
        ).pack(side="left", padx=3)
        ttk.Button(
            export_row, text="Expiring in 90 Days",
            command=lambda: self._export_with_days(export_expiring_items, "expiring_90_days.xlsx", 90),
        ).pack(side="left", padx=3)
        ttk.Button(
            export_row, text="Full Data Backup",
            command=lambda: self._export_simple(export_full_data_backup, "full_data_backup.xlsx"),
        ).pack(side="left", padx=3)

        # --- Department breakdown ---
        dept_header_row = ttk.Frame(self)
        dept_header_row.pack(fill="x", pady=(5, 5))
        ttk.Label(
            dept_header_row, text="Department Compliance", font=("Segoe UI", 12, "bold")
        ).pack(side="left")
        ttk.Button(
            dept_header_row, text="Export Selected Department",
            command=self._export_selected_department,
        ).pack(side="right")

        self.department_sheet = Sheet(
            self,
            headers=[
                "Department", "Total Employees", "Fully Compliant",
                "With Expired Items", "Compliance %",
            ],
            data=[],
            height=160,
        )
        self.department_sheet.enable_bindings("single_select", "arrowkeys", "copy")
        self.department_sheet.set_options(
            table_grid_fg=BORDER_COLOR, header_grid_fg=BORDER_COLOR,
            header_bg="#e6e6e6", table_bg="white",
        )
        self.department_sheet.pack(fill="x", pady=(0, 15))

        # --- Category breakdown ---
        ttk.Label(
            self, text="Category Compliance", font=("Segoe UI", 12, "bold")
        ).pack(anchor="w", pady=(5, 5))

        self.category_sheet = Sheet(
            self,
            headers=[
                "Category", "Total Records", "Compliant", "Warning",
                "Expired", "Compliance %",
            ],
            data=[],
            height=160,
        )
        self.category_sheet.enable_bindings("single_select", "arrowkeys", "copy")
        self.category_sheet.set_options(
            table_grid_fg=BORDER_COLOR, header_grid_fg=BORDER_COLOR,
            header_bg="#e6e6e6", table_bg="white",
        )
        self.category_sheet.pack(fill="x")

        ttk.Button(self, text="Refresh", command=self._load_data).pack(
            anchor="e", pady=(10, 0)
        )

    def _load_data(self) -> None:
        with get_session() as session:
            overall = get_overall_stats(session)
            departments = get_department_breakdown(session)
            categories = get_category_breakdown(session)

        for key, _title, _color in _KPI_DEFS:
            self._kpi_labels[key].set(str(overall[key]))

        department_rows = []
        self._department_ids = []
        for d in departments:
            self._department_ids.append(d["department_id"])
            department_rows.append([
                d["department_name"],
                str(d["total_employees"]),
                str(d["fully_compliant_employees"]),
                str(d["employees_with_expired_items"]),
                f'{d["compliance_percentage"]}%',
            ])
        self.department_sheet.set_sheet_data(department_rows)

        category_rows = [
            [
                c["category_name"],
                str(c["total_records"]),
                str(c["compliant"]),
                str(c["warning"]),
                str(c["expired"]),
                f'{c["compliance_percentage"]}%',
            ]
            for c in categories
        ]
        self.category_sheet.set_sheet_data(category_rows)

    def _choose_save_path(self, default_name: str) -> str | None:
        return filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            initialfile=default_name,
            filetypes=[("Excel Workbook", "*.xlsx")],
        )

    def _export_simple(self, export_fn, default_name: str) -> None:
        filepath = self._choose_save_path(default_name)
        if not filepath:
            return
        with get_session() as session:
            export_fn(session, filepath)
        messagebox.showinfo("Export complete", f"Saved to:\n{filepath}")

    def _export_with_days(self, export_fn, default_name: str, days: int) -> None:
        filepath = self._choose_save_path(default_name)
        if not filepath:
            return
        with get_session() as session:
            export_fn(session, filepath, days)
        messagebox.showinfo("Export complete", f"Saved to:\n{filepath}")

    def _export_selected_department(self) -> None:
        selected_rows = self.department_sheet.get_selected_rows()
        if not selected_rows:
            messagebox.showinfo("No selection", "Click on a department row first.")
            return
        row_index = next(iter(selected_rows))
        if row_index >= len(self._department_ids):
            messagebox.showinfo("No selection", "Click on a department row first.")
            return
        department_id = self._department_ids[row_index]

        filepath = self._choose_save_path("department_report.xlsx")
        if not filepath:
            return
        with get_session() as session:
            export_department_report(session, filepath, department_id)
        messagebox.showinfo("Export complete", f"Saved to:\n{filepath}")