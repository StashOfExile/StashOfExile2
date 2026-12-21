"""The one dropdown: every list of choices in the app looks and works the same (owner, 6 Dec 2026).

    from .ui.dropdown import dropdown
    box = dropdown(parent, var, ["Gold", "Divine Orb"], on_pick=lambda value: ..., width=18)

A picked-from list, never free text: readonly, the theme's TCombobox look, typeable (typeahead.py: letters jump to the
first entry that starts with them), a click anywhere on the box opens the list, the list as wide as its longest entry, and one callback with the picked value.
A dropdown where typing a value of your own is the point (a search box with suggestions) passes free=True.

Every searchable dropdown narrows as you type: only the entries holding every typed word stay, their group's name
included. groups={value: group} sorts the list by group under a header row for each; a header can't be picked.
Every list of item bases passes groups=makeitem.base_groups(), so typing a base type such as "Dagger" lists all of its
bases and drops the rest."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from .typeahead import make_typeable
from . import fieldmark

MIN_CHARS, MAX_CHARS = 6, 40
HEAD = "── {} ──"                               # a group's header row in the list


def grouped(values, groups=None):
    """-> the list to show: values as given, or with groups, sorted by group then value, a header before each group."""
    if not groups:
        return list(values)
    out, last = [], object()
    for v in sorted(values, key=lambda v: (str(groups.get(v, "")), str(v))):
        g = groups.get(v, "")
        if g != last:
            if g:
                out.append(HEAD.format(g))
            last = g
        out.append(v)
    return out


def is_head(text):
    return str(text).startswith("── ") and str(text).endswith(" ──")


def narrowed(values, text, groups=None):
    """-> values holding every word of text, in the value or its group's name, grouped as grouped() does. No text:
    all of them."""
    words = str(text or "").lower().split()
    if not words:
        return grouped(values, groups)
    keep = [v for v in values if all(w in (str(v) + " " + str((groups or {}).get(v, ""))).lower() for w in words)]
    return grouped(keep, groups)


def fit_width(values, width=None):
    """The box's width in characters: as given, else its longest value, kept between MIN_CHARS and MAX_CHARS."""
    if width:
        return int(width)
    longest = max((len(str(v)) for v in values or ()), default=MIN_CHARS)
    return max(MIN_CHARS, min(MAX_CHARS, longest + 2))


def dropdown(parent, var, values, on_pick=None, width=None, free=False, style=None, groups=None, **kw):
    """-> a ttk.Combobox. var: its StringVar. on_pick(value): after a pick, not while you type. groups: {value: group}.
    A box you type in that starts with values narrows them as you type; one that starts empty has its page's own
    filter."""
    values = list(values or ())
    shown = grouped(values, groups)
    opts = dict(textvariable=var, values=shown, width=fit_width(shown, width),
                state="normal" if free else "readonly", **kw)
    if style:
        opts["style"] = style
    cb = fieldmark.nolinks(ttk.Combobox(parent, **opts))
    cb._soe2_all, cb._soe2_groups, cb._soe2_last = values, groups, var.get() if var is not None else ""
    narrow = free and bool(values)

    def picked(_e=None):
        if is_head(cb.get()):                          # a header row: the box keeps what it had
            cb.set(cb._soe2_last)
            return
        cb._soe2_last = cb.get()
        if narrow:
            full(cb)
        if on_pick is not None:
            try:
                on_pick(cb.get())
            except Exception:
                buglog.caught()
    cb.bind("<<ComboboxSelected>>", picked, add="+")
    if narrow:
        def typed(e=None):
            if getattr(e, "keysym", "") in ("Return", "Escape", "Tab", "Up", "Down", "Left", "Right"):
                return
            try:
                cb.configure(values=narrowed(cb._soe2_all, cb.get(), cb._soe2_groups))
            except tk.TclError:
                pass
        cb.bind("<KeyRelease>", typed, add="+")
        cb.bind("<FocusOut>", lambda _e: full(cb), add="+")
    try:
        make_typeable(cb)
    except tk.TclError:
        pass
    return cb


def full(cb):
    """The whole list again, grouped: after a pick, or when the box loses focus."""
    try:
        cb.configure(values=grouped(cb._soe2_all, getattr(cb, "_soe2_groups", None)))
    except (tk.TclError, AttributeError):
        pass


def set_values(cb, values, keep=True):
    """New choices; the picked one stays if it's still offered (keep), else the first."""
    values = list(values or ())
    if hasattr(cb, "_soe2_all"):
        cb._soe2_all = values
        values = grouped(values, getattr(cb, "_soe2_groups", None))
    cur = cb.get()
    cb.configure(values=values)
    if keep and cur in values:
        return
    if values and str(cb.cget("state")) == "readonly":
        cb.set(values[0])
