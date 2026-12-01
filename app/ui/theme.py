
import tkinter as tk
from tkinter import ttk

BORDER_COLOR = "#333333"
BACKGROUND_COLOR = "#f4f4f4"
ACCENT_COLOR = "#1a5276"


def apply_theme(root: tk.Tk) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")

    root.configure(background=BACKGROUND_COLOR)

    style.configure("TFrame", background=BACKGROUND_COLOR)
    style.configure("TLabel", background=BACKGROUND_COLOR, font=("Segoe UI", 10))
    style.configure(
        "TCheckbutton", background=BACKGROUND_COLOR, font=("Segoe UI", 10)
    )

    style.configure(
        "TButton",
        font=("Segoe UI", 10),
        bordercolor=BORDER_COLOR,
        borderwidth=1,
        relief="solid",
        padding=6,
    )
    style.map("TButton", bordercolor=[("active", BORDER_COLOR)])

    style.configure(
        "TEntry",
        bordercolor=BORDER_COLOR,
        borderwidth=1,
        relief="solid",
        fieldbackground="white",
        padding=4,
    )

    style.configure(
        "TCombobox",
        bordercolor=BORDER_COLOR,
        borderwidth=1,
        relief="solid",
        fieldbackground="white",
        padding=4,
    )

    style.configure(
        "Treeview",
        bordercolor=BORDER_COLOR,
        borderwidth=1,
        relief="solid",
        rowheight=24,
        font=("Segoe UI", 10),
        fieldbackground="white",
    )
    style.configure(
        "Treeview.Heading",
        font=("Segoe UI", 10, "bold"),
        bordercolor=BORDER_COLOR,
        borderwidth=1,
        relief="solid",
    )
    style.map(
        "Treeview",
        background=[("selected", ACCENT_COLOR)],
        foreground=[("selected", "white")],
    )