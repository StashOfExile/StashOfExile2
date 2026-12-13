"""The gray words inside an empty search box, such as "Search maps". They show while the box is empty and does not
have the keyboard; a click on them puts the keyboard in the box. One part for every page's search box."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from ..style import C


def _field_bg(entry):
    """The box's own field color from the theme's style, so the words sit on it with no edge."""
    try:
        bg = ttk.Style(entry).lookup(entry.winfo_class(), "fieldbackground") if isinstance(entry, ttk.Widget) else ""
        return bg or entry.cget("background")
    except tk.TclError:
        buglog.caught()
        return C["odd"]


def hint(entry, var, text):
    """Put text inside entry while var is empty and entry is not focused. -> the label, kept and reused."""
    lab = tk.Label(entry, text=text, bg=_field_bg(entry), fg=C["muted"], font=("Segoe UI", 9), cursor="xterm",
                   padx=0, pady=0, bd=0)
    lab.bind("<Button-1>", lambda e: entry.focus_set())

    def paint(*_a):
        try:
            if var.get() or entry.focus_get() is entry:
                if lab.winfo_manager():
                    lab.place_forget()
            elif not lab.winfo_manager():
                lab.place(x=4, rely=0.5, anchor="w")
        except (tk.TclError, KeyError):
            buglog.caught()

    for ev in ("<FocusIn>", "<FocusOut>"):
        entry.bind(ev, paint, add="+")
    var.trace_add("write", paint)
    entry.after_idle(paint)
    return lab
