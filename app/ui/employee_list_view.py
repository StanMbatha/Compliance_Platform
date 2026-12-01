"""
app/ui/employee_list_view.py

The Employee list screen. Uses tksheet instead of ttk.Treeview for the
data grid specifically because ttk.Treeview cannot draw real vertical
gridlines in any built-in theme -- tksheet gives us an actual
Excel-style grid, which matches how this data has always looked to
the people who'll use it.

Shows the full ID number (no masking -- the real source spreadsheet
displays it in full, and hiding it would make this screen less useful
than what it's replacing).

Deactivate/reactivate now writes an audit trail entry (Phase 15).
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tksheet import Sheet

from app.database import get_session
from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.services.audit_helper import log_status_change
from app.services.auth_service import AuthSession
from app.services.excel_import import (
    commit_employee_import,
    create_employee_import_template,
    parse_employee_import,
)
from app.ui.employee_form_view import EmployeeFormView
from app.ui.employee_profile_view import EmployeeProfileView
from app.ui.import_preview_dialog import ImportPreviewDialog
from app.ui.theme import BORDER_COLOR


class EmployeeListView(ttk.Frame):
    HEADERS = [
        "ID Number", "Name", "Employee No.", "Department",
        "Occupation", "Shift", "Status",
    ]

    def __init__(self, parent) -> None:
        super().__init__(parent)
        self._employee_ids: list[int] = []
        self._sort_column: int | None = None
        self._sort_reverse = False
        self._build_widgets()
        self._load_employees()

    def _build_widgets(self) -> None:
        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x", pady=(0, 10))

        ttk.Label(toolbar, text="Search:").pack(side="left")
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=30)
        search_entry.pack(side="left", padx=(5, 5))
        search_entry.bind("<Return>", lambda _event: self._load_employees())

        ttk.Button(toolbar, text="Search", command=self._load_employees).pack(side="left")
        ttk.Button(toolbar, text="Clear", command=self._clear_search).pack(
            side="left", padx=(5, 15)
        )

        ttk.Label(toolbar, text="Department:").pack(side="left", padx=(0, 5))

        self.department_var = tk.StringVar(value="All Departments")
        self._department_ids = {"All Departments": None}

        with get_session() as session:
            departments = department_repository.get_all(session)
            for department in departments:
                self._department_ids[department.name] = department.id

        self.department_dropdown = ttk.Combobox(
            toolbar,
            textvariable=self.department_var,
            values=list(self._department_ids.keys()),
            state="readonly",
            width=20,
        )
        self.department_dropdown.pack(side="left", padx=(0, 10))
        self.department_dropdown.bind(
            "<<ComboboxSelected>>", lambda _event: self._load_employees()
        )

        self.show_inactive_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            toolbar,
            text="Show inactive employees",
            variable=self.show_inactive_var,
            command=self._load_employees,
        ).pack(side="left")

        actions_row = ttk.Frame(self)
        actions_row.pack(fill="x", pady=(0, 10))

        ttk.Button(actions_row, text="+ Add Employee", command=self._open_add_form).pack(
            side="right"
        )
        ttk.Button(actions_row, text="Edit Selected", command=self._open_edit_form).pack(
            side="right", padx=(0, 10)
        )
        ttk.Button(
            actions_row, text="Deactivate/Reactivate", command=self._toggle_active_status
        ).pack(side="right", padx=(0, 10))
        ttk.Button(actions_row, text="View Profile", command=self._open_profile).pack(
            side="right", padx=(0, 10)
        )

        import_row = ttk.Frame(self)
        import_row.pack(fill="x", pady=(0, 10))
        ttk.Button(
            import_row, text="Download Import Template", command=self._download_template,
        ).pack(side="left")
        ttk.Button(
            import_row, text="Import Employees from Excel", command=self._import_employees,
        ).pack(side="left", padx=(10, 0))

        self.sheet = Sheet(
            self,
            headers=self.HEADERS,
            data=[],
        )
        self.sheet.enable_bindings(
            "single_select", "row_select", "column_select",
            "column_width_resize", "arrowkeys", "copy",
        )
        self.sheet.set_options(
            table_grid_fg=BORDER_COLOR,
            header_grid_fg=BORDER_COLOR,
            header_bg="#e6e6e6",
            table_bg="white",
        )
        self.sheet.pack(fill="both", expand=True)
        self.sheet.extra_bindings(
            "column_select", self._on_column_select
        )

    def _on_column_select(self, _event=None) -> None:
        selected_columns = self.sheet.get_selected_columns()
        if not selected_columns:
            return

        column = next(iter(selected_columns))
        if column < 0 or column >= len(self.HEADERS):
            return

        if self._sort_column == column:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_column = column
            self._sort_reverse = False

        self._load_employees()

    def _clear_search(self) -> None:
        self.search_var.set("")
        self._load_employees()
    def _download_template(self) -> None:
        filepath = filedialog.asksaveasfilename(
            defaultextension=".xlsx", initialfile="employee_import_template.xlsx",
            filetypes=[("Excel Workbook", "*.xlsx")],
        )
        if not filepath:
            return
        create_employee_import_template(filepath)
        messagebox.showinfo("Template saved", f"Saved to:\n{filepath}")

    def _import_employees(self) -> None:
        filepath = filedialog.askopenfilename(filetypes=[("Excel Workbook", "*.xlsx")])
        if not filepath:
            return

        with get_session() as session:
            preview = parse_employee_import(session, filepath)
            from app.repositories.department_repository import department_repository
            department_names = {d.id: d.name for d in department_repository.get_all(session)}

        def row_to_display(row: dict) -> list[str]:
            return [
                row["first_name"], row["last_name"], row["id_number"],
                row["employee_number"] or "", department_names.get(row["department_id"], ""),
                row["hire_date"].isoformat(),
            ]

        ImportPreviewDialog(
            self.winfo_toplevel(),
            title="Import Employees",
            preview=preview,
            commit_fn=commit_employee_import,
            column_headers=["First Name", "Last Name", "ID Number", "Employee No.", "Department", "Hire Date"],
            row_to_display=row_to_display,
            on_committed=self._load_employees,
        )

    def _get_selected_employee_id(self) -> int | None:
        selected_rows = self.sheet.get_selected_rows()
        if not selected_rows:
            messagebox.showinfo("No selection", "Click on an employee row first.")
            return None

        row_index = next(iter(selected_rows))
        if row_index >= len(self._employee_ids):
            messagebox.showinfo("No selection", "Click on an employee row first.")
            return None

        return self._employee_ids[row_index]

    def _open_add_form(self) -> None:
        EmployeeFormView(self.winfo_toplevel(), on_saved=self._load_employees)

    def _open_edit_form(self) -> None:
        employee_id = self._get_selected_employee_id()
        if employee_id is None:
            return
        EmployeeFormView(
            self.winfo_toplevel(), on_saved=self._load_employees, employee_id=employee_id
        )

    def _open_profile(self) -> None:
        employee_id = self._get_selected_employee_id()
        if employee_id is None:
            return
        EmployeeProfileView(self.winfo_toplevel(), employee_id=employee_id)

    def _toggle_active_status(self) -> None:
        employee_id = self._get_selected_employee_id()
        if employee_id is None:
            return

        current_user = AuthSession.get_current_user()
        user_id = current_user.id if current_user else None

        with get_session() as session:
            employee = employee_repository.get_by_id(session, employee_id)
            if employee is None:
                messagebox.showerror("Not found", "This employee no longer exists.")
                return

            name = employee.full_name
            if employee.is_active:
                confirmed = messagebox.askyesno(
                    "Deactivate employee",
                    f"Deactivate {name}? Their compliance history is kept, "
                    "and they can be reactivated later.",
                )
                if not confirmed:
                    return
                employee_repository.soft_delete(session, employee_id)
                log_status_change(session, "Employee", employee_id, "deactivate", user_id)
            else:
                employee_repository.reactivate(session, employee_id)
                log_status_change(session, "Employee", employee_id, "reactivate", user_id)

        self._load_employees()

    def _load_employees(self) -> None:
        query = self.search_var.get().strip()
        department_id = self._department_ids.get(self.department_var.get())
        include_inactive = self.show_inactive_var.get()

        with get_session() as session:
            if query or department_id is not None:
                employees = employee_repository.search(
                    session,
                    query,
                    include_inactive=include_inactive,
                    department_id=department_id,
                )
            else:
                employees = employee_repository.get_all(
                    session, include_inactive=include_inactive
                )

            rows = []
            self._employee_ids = []
            for emp in employees:
                self._employee_ids.append(emp.id)
                rows.append([
                    emp.id_number,
                    emp.full_name,
                    emp.employee_number or "",
                    emp.department.name,
                    emp.occupation or "",
                    emp.shift_allocation or "",
                    "Active" if emp.is_active else "Inactive",
                ])

        if hasattr(self, "_sort_column") and self._sort_column is not None:
            paired_rows = list(zip(rows, self._employee_ids))
            paired_rows.sort(
                key=lambda item: str(item[0][self._sort_column]).casefold(),
                reverse=self._sort_reverse,
            )
            rows = [item[0] for item in paired_rows]
            self._employee_ids = [item[1] for item in paired_rows]

        self.sheet.set_sheet_data(rows)







