

import tkinter as tk
from tkinter import messagebox, ttk

from tksheet import Sheet

from app.services.compliance_filters import matches_category_filter, matches_expiry_filter
from app.database import get_session
from app.repositories.employee_repository import employee_repository
from app.repositories.compliance_record_repository import compliance_record_repository
from app.services.compliance_engine import (
    ComplianceStatus,
    calculate_days_remaining,
    calculate_status,
)
from app.ui.compliance_record_form_view import ComplianceRecordFormView
from app.ui.theme import BORDER_COLOR

_STATUS_COLORS = {
    ComplianceStatus.COMPLIANT: {"bg": "#28a745", "fg": "white"},
    ComplianceStatus.WARNING: {"bg": "#ffc107", "fg": "black"},
    ComplianceStatus.EXPIRED: {"bg": "#dc3545", "fg": "white"},
    ComplianceStatus.NOT_APPLICABLE: {"bg": "#6c757d", "fg": "white"},
}

_FIELDS = [
    "ID Number", "Employee No.", "Department", "Occupation",
    "Shift", "Hire Date", "Status",
]


class EmployeeProfileView(tk.Toplevel):
    def __init__(self, parent, employee_id: int) -> None:
        super().__init__(parent)
        self.employee_id = employee_id
        self.title("Employee Profile")
        self.geometry("750x550")

        self.transient(parent)
        self.grab_set()

        self._field_vars = {name: tk.StringVar() for name in _FIELDS}
        self._record_ids: list[int] = []
        self._build_widgets()
        self._load_data()

    def _build_widgets(self) -> None:
        info_frame = ttk.Frame(self, padding=15)
        info_frame.pack(fill="x")

        self.name_label = ttk.Label(info_frame, text="", font=("Segoe UI", 14, "bold"))
        self.name_label.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 10))

        for index, name in enumerate(_FIELDS):
            row = (index // 2) + 1
            col = (index % 2) * 2
            ttk.Label(info_frame, text=f"{name}:", font=("Segoe UI", 10, "bold")).grid(
                row=row, column=col, sticky="w", padx=(0, 5), pady=3
            )
            ttk.Label(info_frame, textvariable=self._field_vars[name]).grid(
                row=row, column=col + 1, sticky="w", padx=(0, 25), pady=3
            )

        header_row = ttk.Frame(self)
        header_row.pack(fill="x", padx=15, pady=(10, 5))
        ttk.Label(
            header_row, text="Compliance Overview", font=("Segoe UI", 12, "bold")
        ).pack(side="left")
        ttk.Button(
            header_row, text="+ Add Record", command=self._open_add_record
        ).pack(side="right")
        ttk.Button(
            header_row, text="Edit Selected", command=self._open_edit_record
        ).pack(side="right", padx=(0, 10))
        ttk.Button(
            header_row, text="Deactivate/Reactivate", command=self._toggle_record_active
        ).pack(side="right", padx=(0, 10))

        filter_row = ttk.Frame(self)
        filter_row.pack(fill="x", padx=15, pady=(0, 8))

        ttk.Label(filter_row, text="Filter by status:").pack(
            side="left", padx=(0, 8)
        )

        self.status_filter_var = tk.StringVar(value="All Statuses")
        self.status_dropdown = ttk.Combobox(
            filter_row,
            textvariable=self.status_filter_var,
            values=[
                "All Statuses", "Compliant", "Warning",
                "Expired", "Not Applicable",
            ],
            state="readonly",
            width=20,
        )
        self.status_dropdown.pack(side="left")
        self.status_dropdown.bind(
            "<<ComboboxSelected>>", lambda _event: self._load_data()
        )

        ttk.Label(filter_row, text="Expiry:").pack(
            side="left", padx=(15, 8)
        )

        self.expiry_filter_var = tk.StringVar(value="All Expiry Dates")
        self.expiry_dropdown = ttk.Combobox(
            filter_row,
            textvariable=self.expiry_filter_var,
            values=[
                "All Expiry Dates",
                "Already Expired",
                "Expiring Within 30 Days",
                "Expiring Within 60 Days",
                "Expiring Within 90 Days",
                "No Expiry Date",
            ],
            state="readonly",
            width=24,
        )
        self.expiry_dropdown.pack(side="left")
        self.expiry_dropdown.bind(
            "<<ComboboxSelected>>", lambda _event: self._load_data()
        )

        category_row = ttk.Frame(self)
        category_row.pack(fill="x", padx=15, pady=(0, 8))

        ttk.Label(category_row, text="Category:").pack(
            side="left", padx=(0, 8)
        )

        self.category_filter_var = tk.StringVar(value="All Categories")
        self.category_dropdown = ttk.Combobox(
            category_row,
            textvariable=self.category_filter_var,
            values=["All Categories"],
            state="readonly",
            width=35,
        )
        self.category_dropdown.pack(side="left")
        self.category_dropdown.bind(
            "<<ComboboxSelected>>", lambda _event: self._load_data()
        )

        self.sheet = Sheet(
            self,
            headers=["Category", "Issue Date", "Expiry Date", "Days Remaining", "Status"],
            data=[],
        )
        self.sheet.enable_bindings("single_select", "arrowkeys", "copy")
        self.sheet.set_options(
            table_grid_fg=BORDER_COLOR,
            header_grid_fg=BORDER_COLOR,
            header_bg="#e6e6e6",
            table_bg="white",
        )
        self.sheet.pack(fill="both", expand=True, padx=15, pady=(0, 15))

    def _load_data(self) -> None:
        with get_session() as session:
            employee = employee_repository.get_by_id(session, self.employee_id)
            if employee is None:
                self.name_label.config(text="Employee not found")
                return

            self.name_label.config(text=employee.full_name)
            self._field_vars["ID Number"].set(employee.id_number)
            self._field_vars["Employee No."].set(employee.employee_number or "—")
            self._field_vars["Department"].set(employee.department.name)
            self._field_vars["Occupation"].set(employee.occupation or "—")
            self._field_vars["Shift"].set(employee.shift_allocation or "—")
            self._field_vars["Hire Date"].set(employee.hire_date.isoformat())
            self._field_vars["Status"].set("Active" if employee.is_active else "Inactive")

            records = compliance_record_repository.get_by_employee(session, self.employee_id)

            category_names = sorted(
                {record.category.name for record in records},
                key=str.casefold,
            )
            self.category_dropdown.configure(
                values=["All Categories", *category_names]
            )

            if self.category_filter_var.get() not in category_names:
                self.category_filter_var.set("All Categories")

            rows = []
            statuses = []
            self._record_ids = []
            selected_status = self.status_filter_var.get()

            for record in records:
                selected_category = self.category_filter_var.get()

                if not matches_category_filter(
                    record.category.name, selected_category
                ):
                    continue

                status = calculate_status(record)
                status_label = status.value.replace("_", " ").capitalize()

                if selected_status != "All Statuses" and status_label != selected_status:
                    continue

                days = calculate_days_remaining(record)
                selected_expiry = self.expiry_filter_var.get()

                if not matches_expiry_filter(days, selected_expiry):
                    continue

                self._record_ids.append(record.id)
                rows.append([
                    record.category.name,
                    record.issue_date.isoformat(),
                    record.expiry_date.isoformat() if record.expiry_date else "N/A",
                    str(days) if days is not None else "N/A",
                    status.value.replace("_", " ").capitalize(),
                ])
                statuses.append(status)

        self.sheet.set_sheet_data(rows)
        for row_index, status in enumerate(statuses):
            colors = _STATUS_COLORS[status]
            self.sheet.highlight_rows(
                rows=[row_index], bg=colors["bg"], fg=colors["fg"], redraw=False
            )
        self.sheet.redraw()

    def _get_selected_record_id(self) -> int | None:
        selected_rows = self.sheet.get_selected_rows()
        if not selected_rows:
            messagebox.showinfo("No selection", "Click on a compliance record row first.")
            return None
        row_index = next(iter(selected_rows))
        if row_index >= len(self._record_ids):
            messagebox.showinfo("No selection", "Click on a compliance record row first.")
            return None
        return self._record_ids[row_index]

    def _open_add_record(self) -> None:
        ComplianceRecordFormView(
            self, employee_id=self.employee_id, on_saved=self._load_data
        )

    def _open_edit_record(self) -> None:
        record_id = self._get_selected_record_id()
        if record_id is None:
            return
        ComplianceRecordFormView(
            self, employee_id=self.employee_id, on_saved=self._load_data, record_id=record_id
        )

    def _toggle_record_active(self) -> None:
        record_id = self._get_selected_record_id()
        if record_id is None:
            return

        with get_session() as session:
            record = compliance_record_repository.get_by_id(session, record_id)
            if record is None:
                messagebox.showerror("Not found", "This record no longer exists.")
                return

            if record.is_active:
                confirmed = messagebox.askyesno(
                    "Deactivate record",
                    "Deactivate this compliance record? It's kept for the audit trail "
                    "but won't count toward this employee's current compliance status.",
                )
                if not confirmed:
                    return
                compliance_record_repository.soft_delete(session, record_id)
            else:
                compliance_record_repository.reactivate(session, record_id)

        self._load_data()