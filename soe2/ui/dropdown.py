"""The one dropdown: every list of choices in the app looks and works the same (owner, 6 Dec 2026).

    from .ui.dropdown import dropdown
    box = dropdown(parent, var, ["Gold", "Divine Orb"], on_pick=lambda value: ..., width=18)

A picked-from list, never free text: readonly, the theme's TCombobox look, typeable (typeahead.py: letters jump to the
first entry that starts with them), a click anywhere on the box opens the list, the list as wide as its longest entry, and one callback with the picked value.
A dropdown where typing a value of your own is the point (a search box with suggestions) passes free=True."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from .typeahead import make_typeable
from . import fieldmark

MIN_CHARS, MAX_CHARS = 6, 40


def fit_width(values, width=None):
    """The box's width in characters: as given, else its longest value, kept between MIN_CHARS and MAX_CHARS."""
    if width:
        return int(width)
    longest = max((len(str(v)) for v in values or ()), default=MIN_CHARS)
    return max(MIN_CHARS, min(MAX_CHARS, longest + 2))


def dropdown(parent, var, values, on_pick=None, width=None, free=False, style=None, **kw):
    """-> a ttk.Combobox. var: its StringVar. on_pick(value): after a pick, not while you type."""
    values = list(values or ())
    opts = dict(textvariable=var, values=values, width=fit_width(values, width),
                state="normal" if free else "readonly", **kw)
    if style:
        opts["style"] = style
    cb = fieldmark.nolinks(ttk.Combobox(parent, **opts))
    if on_pick is not None:
        def picked(_e=None):
            try:
                on_pick(cb.get())
            except Exception:
                buglog.caught()
        cb.bind("<<ComboboxSelected>>", picked, add="+")
    try:
        make_typeable(cb)
    except tk.TclError:
        pass
    return cb


def set_values(cb, values, keep=True):
    """New choices; the picked one stays if it's still offered (keep), else the first."""
    values = list(values or ())
    cur = cb.get()
    cb.configure(values=values)
    if keep and cur in values:
        return
    if values and str(cb.cget("state")) == "readonly":
        cb.set(values[0])
