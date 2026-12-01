

import tkinter as tk
from tkinter import messagebox, ttk

from sqlalchemy.exc import IntegrityError

from app.database import get_session
from app.repositories.compliance_category_repository import compliance_category_repository


class CategoryFormView(tk.Toplevel):
    def __init__(self, parent, on_saved=None, category_id: int | None = None) -> None:
        super().__init__(parent)
        self.on_saved = on_saved
        self.category_id = category_id
        self.title("Edit Category" if category_id else "Add Category")
        self.geometry("420x360")
        self.resizable(False, False)

        self.transient(parent)
        self.grab_set()

        self._build_form()
        if self.category_id is not None:
            self._load_existing_category()

    def _build_form(self) -> None:
        padding = {"padx": 10, "pady": 6}
        form = ttk.Frame(self, padding=15)
        form.pack(fill="both", expand=True)

        ttk.Label(form, text="Name:").grid(row=0, column=0, sticky="w", **padding)
        self.name_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.name_var, width=30).grid(row=0, column=1, **padding)

        ttk.Label(form, text="Description:").grid(row=1, column=0, sticky="nw", **padding)
        self.description_text = tk.Text(form, width=30, height=4)
        self.description_text.grid(row=1, column=1, **padding)

        ttk.Label(form, text="Warning Period (days):").grid(
            row=2, column=0, sticky="w", **padding
        )
        self.warning_period_var = tk.StringVar(value="30")
        ttk.Entry(form, textvariable=self.warning_period_var, width=10).grid(
            row=2, column=1, sticky="w", **padding
        )

        self.requires_expiry_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            form, text="Requires an expiry date", variable=self.requires_expiry_var
        ).grid(row=3, column=0, columnspan=2, sticky="w", **padding)

        button_row = ttk.Frame(form)
        button_row.grid(row=4, column=0, columnspan=2, pady=(20, 0))
        ttk.Button(button_row, text="Save", command=self._save).pack(side="left", padx=5)
        ttk.Button(button_row, text="Cancel", command=self.destroy).pack(side="left", padx=5)

    def _load_existing_category(self) -> None:
        with get_session() as session:
            category = compliance_category_repository.get_by_id(session, self.category_id)
            if category is None:
                messagebox.showerror("Not found", "This category no longer exists.")
                self.destroy()
                return

            self.name_var.set(category.name)
            if category.description:
                self.description_text.insert("1.0", category.description)
            self.warning_period_var.set(str(category.warning_period_days))
            self.requires_expiry_var.set(category.requires_expiry)

    def _save(self) -> None:
        name = self.name_var.get().strip()
        description = self.description_text.get("1.0", "end").strip()
        warning_period_text = self.warning_period_var.get().strip()
        requires_expiry = self.requires_expiry_var.get()

        if not name:
            messagebox.showerror("Missing information", "Category name is required.")
            return

        try:
            warning_period_days = int(warning_period_text)
            if warning_period_days < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid value", "Warning period must be a whole number of days (0 or more)."
            )
            return

        try:
            with get_session() as session:
                if self.category_id is not None:
                    compliance_category_repository.update(
                        session,
                        self.category_id,
                        name=name,
                        description=description or None,
                        warning_period_days=warning_period_days,
                        requires_expiry=requires_expiry,
                    )
                else:
                    compliance_category_repository.create(
                        session,
                        name=name,
                        description=description or None,
                        warning_period_days=warning_period_days,
                        requires_expiry=requires_expiry,
                    )
        except IntegrityError:
            messagebox.showerror(
                "Duplicate entry", "A category with this name already exists."
            )
            return

        verb = "updated" if self.category_id is not None else "added"
        messagebox.showinfo("Saved", f"'{name}' was {verb} successfully.")
        if self.on_saved:
            self.on_saved()
        self.destroy()