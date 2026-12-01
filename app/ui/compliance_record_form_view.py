"""
app/ui/compliance_record_form_view.py

Add/Edit form for a single employee's compliance record. Launched
from the Employee Profile screen, for one specific employee -- there's
no global "all compliance records" list, since every record is
meaningless without the employee it belongs to.

Uses tkcalendar's DateEntry for real date-picker widgets instead of
free-text date entry, for both issue and expiry dates.

This is the first real (non-test) caller of validate_record_dates()
from Phase 8 -- the exact same rule the engine was built around now
governs what a user can actually enter here.
"""

import tkinter as tk
from tkinter import messagebox, ttk

from sqlalchemy.exc import IntegrityError
from tkcalendar import DateEntry

from app.database import get_session
from app.repositories.compliance_category_repository import compliance_category_repository
from app.repositories.compliance_record_repository import compliance_record_repository
from app.services.compliance_engine import validate_record_dates


class ComplianceRecordFormView(tk.Toplevel):
    def __init__(self, parent, employee_id: int, on_saved=None, record_id: int | None = None) -> None:
        super().__init__(parent)
        self.employee_id = employee_id
        self.on_saved = on_saved
        self.record_id = record_id
        self.title("Edit Compliance Record" if record_id else "Add Compliance Record")
        self.geometry("420x340")
        self.resizable(False, False)

        self.transient(parent)
        self.grab_set()

        # (category_id, name, requires_expiry) for every active
        # category -- requires_expiry drives whether the expiry field
        # below is enabled, per the category's own Phase 11 setting.
        self._category_choices: list[tuple[int, str, bool]] = []
        self._build_form()

        if self.record_id is not None:
            self._load_existing_record()

    def _build_form(self) -> None:
        padding = {"padx": 10, "pady": 6}
        form = ttk.Frame(self, padding=15)
        form.pack(fill="both", expand=True)

        ttk.Label(form, text="Category:").grid(row=0, column=0, sticky="w", **padding)
        self.category_var = tk.StringVar()
        self.category_combo = ttk.Combobox(
            form, textvariable=self.category_var, width=27, state="readonly"
        )
        self.category_combo.grid(row=0, column=1, **padding)
        self.category_combo.bind("<<ComboboxSelected>>", self._on_category_changed)

        ttk.Label(form, text="Issue Date:").grid(row=1, column=0, sticky="w", **padding)
        self.issue_date_entry = DateEntry(
            form, width=27, date_pattern="yyyy-mm-dd", state="readonly",
        )
        self.issue_date_entry.grid(row=1, column=1, **padding)

        ttk.Label(form, text="Expiry Date:").grid(row=2, column=0, sticky="w", **padding)
        self.expiry_date_entry = DateEntry(
            form, width=27, date_pattern="yyyy-mm-dd", state="readonly",
        )
        self.expiry_date_entry.grid(row=2, column=1, **padding)

        ttk.Label(form, text="Notes:").grid(row=3, column=0, sticky="nw", **padding)
        self.notes_text = tk.Text(form, width=30, height=4)
        self.notes_text.grid(row=3, column=1, **padding)

        button_row = ttk.Frame(form)
        button_row.grid(row=4, column=0, columnspan=2, pady=(20, 0))
        ttk.Button(button_row, text="Save", command=self._save).pack(side="left", padx=5)
        ttk.Button(button_row, text="Cancel", command=self.destroy).pack(side="left", padx=5)

        # Loaded LAST, since it triggers _apply_expiry_field_state(),
        # which needs self.expiry_date_entry to already exist.
        self._load_categories()

    def _load_categories(self) -> None:
        with get_session() as session:
            categories = compliance_category_repository.get_all(session)
            self._category_choices = [
                (c.id, c.name, c.requires_expiry) for c in categories
            ]

        self.category_combo["values"] = [name for _id, name, _req in self._category_choices]
        if self._category_choices:
            self.category_combo.current(0)
            self._apply_expiry_field_state()

    def _on_category_changed(self, _event=None) -> None:
        self._apply_expiry_field_state()

    def _apply_expiry_field_state(self) -> None:
        index = self.category_combo.current()
        if index < 0 or index >= len(self._category_choices):
            return
        _id, _name, requires_expiry = self._category_choices[index]
        # DateEntry always holds SOME date internally -- when the
        # category doesn't require expiry, we disable the widget and
        # simply ignore its value entirely in _save(), rather than
        # trying to represent "no date" inside the widget itself.
        self.expiry_date_entry.configure(state="readonly" if requires_expiry else "disabled")

    def _load_existing_record(self) -> None:
        with get_session() as session:
            record = compliance_record_repository.get_by_id(session, self.record_id)
            if record is None:
                messagebox.showerror("Not found", "This compliance record no longer exists.")
                self.destroy()
                return

            self.issue_date_entry.set_date(record.issue_date)

            if record.expiry_date:
                self.expiry_date_entry.configure(state="readonly")
                self.expiry_date_entry.set_date(record.expiry_date)

            if record.notes:
                self.notes_text.insert("1.0", record.notes)

            for index, (cat_id, _name, _req) in enumerate(self._category_choices):
                if cat_id == record.category_id:
                    self.category_combo.current(index)
                    break

        # Re-applies the correct enabled/disabled state for the
        # SELECTED category -- may re-disable the field we just set
        # a date into above, which is fine: a disabled field's value
        # is ignored in _save() regardless.
        self._apply_expiry_field_state()

    def _save(self) -> None:
        if not self._category_choices:
            messagebox.showerror(
                "No categories", "Create at least one compliance category first."
            )
            return

        index = self.category_combo.current()
        if index < 0:
            messagebox.showerror("Missing information", "Please select a category.")
            return
        category_id, _name, requires_expiry = self._category_choices[index]

        issue_date = self.issue_date_entry.get_date()
        notes = self.notes_text.get("1.0", "end").strip()

        expiry_date = None
        if str(self.expiry_date_entry.cget("state")) != "disabled":
            expiry_date = self.expiry_date_entry.get_date()

        # The exact same rule from Phase 8, now actually gating what a
        # user can save -- not just proven by tests anymore.
        try:
            validate_record_dates(issue_date, expiry_date, requires_expiry)
        except ValueError as error:
            messagebox.showerror("Invalid dates", str(error))
            return

        try:
            with get_session() as session:
                if self.record_id is not None:
                    compliance_record_repository.update(
                        session,
                        self.record_id,
                        category_id=category_id,
                        issue_date=issue_date,
                        expiry_date=expiry_date,
                        notes=notes or None,
                    )
                else:
                    compliance_record_repository.create(
                        session,
                        employee_id=self.employee_id,
                        category_id=category_id,
                        issue_date=issue_date,
                        expiry_date=expiry_date,
                        notes=notes or None,
                    )
        except IntegrityError:
            messagebox.showerror("Error", "This record could not be saved.")
            return

        verb = "updated" if self.record_id is not None else "added"
        messagebox.showinfo("Saved", f"Compliance record {verb} successfully.")
        if self.on_saved:
            self.on_saved()
        self.destroy()