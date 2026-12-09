"""A short question in the middle of the app, r188 owner: an ask like Continue where you left off? belongs in the
middle of the window, not in the corner with the toasts.

ask(app_root, text, actions) shows a small window over the app with the text and one button per action; the first
action is the main one. A click on a button runs it and closes the window. Esc or the window's close button closes
it with no answer. Built hidden and shown once, ready.
"""
import tkinter as tk
from tkinter import ttk

from .. import buglog


def ask(root, text, actions, title="Stash of Exile 2"):
    from ..style import C, center_over
    w = tk.Toplevel(root, bg=C["panel2"])
    w.withdraw()
    w.title(title)
    w.transient(root.winfo_toplevel())
    w.resizable(False, False)
    edge = tk.Frame(w, bg=C["accent"], padx=2, pady=2)
    edge.pack(fill="both", expand=True)
    box = tk.Frame(edge, bg=C["panel2"], padx=24, pady=16)
    box.pack(fill="both", expand=True)
    tk.Label(box, text=text, bg=C["panel2"], fg=C["text"], font=("Segoe UI", 12, "bold"), anchor="w",
             justify="left", wraplength=420).pack(fill="x", pady=(0, 16))
    row = tk.Frame(box, bg=C["panel2"])
    row.pack(fill="x")

    def run(fn):
        close()
        try:
            fn()
        except Exception:
            buglog.caught()

    def close(_e=None):
        try:
            w.destroy()
        except tk.TclError:
            pass
    for i, (label, fn) in enumerate(actions):
        ttk.Button(row, text=label, style="Primary.TButton" if i == 0 else "TButton",
                   command=lambda fn=fn: run(fn)).pack(side="left", padx=(0, 8))
    w.bind("<Escape>", close)
    w.protocol("WM_DELETE_WINDOW", close)
    center_over(w, root)
    w.deiconify()
    try:
        w.focus_set()
    except tk.TclError:
        pass
    return w
