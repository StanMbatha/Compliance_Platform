"""
app/ui/employee_form_view.py

The Add/Edit Employee form. As of Phase 15, every save now writes an
audit trail entry: a "create" row for new employees, or one "update"
row per actually-changed field for edits -- using the currently
logged-in user (AuthSession) as who's responsible.
"""

import tkinter as tk
from tkinter import messagebox, ttk

from sqlalchemy.exc import IntegrityError
from tkcalendar import DateEntry

from app.database import get_session
from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.services.audit_helper import log_creation, log_field_changes
from app.services.auth_service import AuthSession


class EmployeeFormView(tk.Toplevel):
    def __init__(self, parent, on_saved=None, employee_id: int | None = None) -> None:
        """
        on_saved: optional callback run after a successful save, so the
        Employee list screen can refresh itself without this form
        needing to know how that screen works internally.

        employee_id: if given, the form opens in EDIT mode -- loads
        that employee's current data, pre-fills every field, and
        updates the existing record on save instead of creating a new
        one. If omitted, this is the original Add flow, unchanged.
        """
        super().__init__(parent)
        self.on_saved = on_saved
        self.employee_id = employee_id
        self.title("Edit Employee" if employee_id else "Add Employee")
        self.geometry("420x420")
        self.resizable(False, False)

        # Keeps this popup on top of and tied to the main window,
        # rather than letting it get lost behind it.
        self.transient(parent)
        self.grab_set()

        self._department_choices: list[tuple[int, str]] = []
        self._build_form()

        if self.employee_id is not None:
            self._load_existing_employee()

    def _build_form(self) -> None:
        padding = {"padx": 10, "pady": 6}

        form = ttk.Frame(self, padding=15)
        form.pack(fill="both", expand=True)

        ttk.Label(form, text="First Name:").grid(row=0, column=0, sticky="w", **padding)
        self.first_name_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.first_name_var, width=30).grid(
            row=0, column=1, **padding
        )

        ttk.Label(form, text="Last Name:").grid(row=1, column=0, sticky="w", **padding)
        self.last_name_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.last_name_var, width=30).grid(
            row=1, column=1, **padding
        )

        ttk.Label(form, text="ID Number:").grid(row=2, column=0, sticky="w", **padding)
        self.id_number_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.id_number_var, width=30).grid(
            row=2, column=1, **padding
        )

        ttk.Label(form, text="Employee Number:").grid(row=3, column=0, sticky="w", **padding)
        self.employee_number_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.employee_number_var, width=30).grid(
            row=3, column=1, **padding
        )

        ttk.Label(form, text="Department:").grid(row=4, column=0, sticky="w", **padding)
        self.department_var = tk.StringVar()
        self.department_combo = ttk.Combobox(
            form, textvariable=self.department_var, width=27, state="readonly"
        )
        self.department_combo.grid(row=4, column=1, **padding)
        self._load_departments()

        ttk.Label(form, text="Occupation:").grid(row=5, column=0, sticky="w", **padding)
        self.occupation_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.occupation_var, width=30).grid(
            row=5, column=1, **padding
        )

        ttk.Label(form, text="Shift Allocation:").grid(row=6, column=0, sticky="w", **padding)
        self.shift_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.shift_var, width=30).grid(
            row=6, column=1, **padding
        )

        ttk.Label(form, text="Hire Date:").grid(row=7, column=0, sticky="w", **padding)
        self.hire_date_entry = DateEntry(
            form, width=27, date_pattern="yyyy-mm-dd", state="readonly",
        )
        self.hire_date_entry.grid(row=7, column=1, **padding)

        button_row = ttk.Frame(form)
        button_row.grid(row=8, column=0, columnspan=2, pady=(20, 0))
        ttk.Button(button_row, text="Save", command=self._save).pack(side="left", padx=5)
        ttk.Button(button_row, text="Cancel", command=self.destroy).pack(side="left", padx=5)

    def _load_departments(self) -> None:
        with get_session() as session:
            departments = department_repository.get_all(session)
            self._department_choices = [(d.id, d.name) for d in departments]

        self.department_combo["values"] = [name for _id, name in self._department_choices]
        if self._department_choices:
            self.department_combo.current(0)

    def _load_existing_employee(self) -> None:
        with get_session() as session:
            employee = employee_repository.get_by_id(session, self.employee_id)
            if employee is None:
                messagebox.showerror("Not found", "This employee no longer exists.")
                self.destroy()
                return

            self.first_name_var.set(employee.first_name)
            self.last_name_var.set(employee.last_name)
            self.id_number_var.set(employee.id_number)
            self.employee_number_var.set(employee.employee_number or "")
            self.occupation_var.set(employee.occupation or "")
            self.shift_var.set(employee.shift_allocation or "")
            self.hire_date_entry.set_date(employee.hire_date)

            # Select the employee's current department in the dropdown
            for index, (dept_id, _name) in enumerate(self._department_choices):
                if dept_id == employee.department_id:
                    self.department_combo.current(index)
                    break

    def _save(self) -> None:
        first_name = self.first_name_var.get().strip()
        last_name = self.last_name_var.get().strip()
        id_number = self.id_number_var.get().strip()
        employee_number = self.employee_number_var.get().strip()
        occupation = self.occupation_var.get().strip()
        shift = self.shift_var.get().strip()

        # --- Basic form validation, BEFORE touching the database ---
        if not first_name or not last_name:
            messagebox.showerror("Missing information", "First and last name are required.")
            return

        if not id_number:
            messagebox.showerror("Missing information", "ID number is required.")
            return

        if not self._department_choices:
            messagebox.showerror(
                "No departments", "Create at least one department before adding an employee."
            )
            return

        selected_index = self.department_combo.current()
        if selected_index < 0:
            messagebox.showerror("Missing information", "Please select a department.")
            return
        department_id = self._department_choices[selected_index][0]

        hire_date = self.hire_date_entry.get_date()

        current_user = AuthSession.get_current_user()
        user_id = current_user.id if current_user else None

        # --- Save, translating database-level errors into plain English ---
        try:
            with get_session() as session:
                if self.employee_id is not None:
                    existing = employee_repository.get_by_id(session, self.employee_id)
                    before = {
                        "first_name": existing.first_name,
                        "last_name": existing.last_name,
                        "id_number": existing.id_number,
                        "employee_number": existing.employee_number,
                        "occupation": existing.occupation,
                        "shift_allocation": existing.shift_allocation,
                        "department_id": existing.department_id,
                        "hire_date": existing.hire_date,
                    }

                    employee_repository.update(
                        session,
                        self.employee_id,
                        first_name=first_name,
                        last_name=last_name,
                        id_number=id_number,
                        employee_number=employee_number or None,
                        occupation=occupation or None,
                        shift_allocation=shift or None,
                        hire_date=hire_date,
                        department_id=department_id,
                    )

                    after = {
                        "first_name": first_name,
                        "last_name": last_name,
                        "id_number": id_number,
                        "employee_number": employee_number or None,
                        "occupation": occupation or None,
                        "shift_allocation": shift or None,
                        "department_id": department_id,
                        "hire_date": hire_date,
                    }
                    log_field_changes(session, "Employee", self.employee_id, before, after, user_id)
                else:
                    new_employee = employee_repository.create(
                        session,
                        first_name=first_name,
                        last_name=last_name,
                        id_number=id_number,
                        employee_number=employee_number or None,
                        occupation=occupation or None,
                        shift_allocation=shift or None,
                        hire_date=hire_date,
                        department_id=department_id,
                    )
                    log_creation(session, "Employee", new_employee.id, user_id)
        except IntegrityError:
            messagebox.showerror(
                "Duplicate entry",
                "An employee with this ID number or employee number already exists.",
            )
            return

        verb = "updated" if self.employee_id is not None else "added"
        messagebox.showinfo("Saved", f"{first_name} {last_name} was {verb} successfully.")
        if self.on_saved:
            self.on_saved()
        self.destroy()
