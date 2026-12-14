"""Surface check: tick boxes and dropdowns drawn the way the owner's rules say, on every page smoke_pages.py opens.

Owner, 14 Dec 2026: a control takes the background of the surface it sits on, never a black box behind a switch;
dropdowns break often, so they get the same kind of check. Each rule names what is wrong in plain words:

  tick box   - a Checkbutton or Radiobutton whose background, plain or under the mouse, differs from the surface it
               sits on. Toolbutton chips have a button face of their own and are left out.
  dropdown   - a Combobox whose field is not the theme's field color, whose list is not the theme's list colors, or
               that is not typeable.
  corners    - in a round theme, a button, field or dropdown whose rounded corners were drawn for another surface.

Read only: it looks at widgets and styles and changes nothing, except that Tk builds a dropdown's hidden list window
the first time it is asked for it, as it does on the first click."""
import tkinter as tk
from tkinter import ttk

TYPEAHEAD_TAG = "SoeTypeahead"           # soe2/ui/typeahead.py TAG: the bindings that make a dropdown typeable


def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)


def _norm(w, color):
    """A color as #rrggbb, so names and hex compare equal; "" stays ""."""
    color = str(color or "")
    if not color:
        return ""
    try:
        r, g, b = w.winfo_rgb(color)
    except tk.TclError:
        return color.lower()
    return f"#{r >> 8:02x}{g >> 8:02x}{b >> 8:02x}"


def surface(w):
    """The background color a widget paints, plain or ttk, as #rrggbb; "" when it has none."""
    try:
        if isinstance(w, ttk.Widget):
            style = str(w.cget("style")) or w.winfo_class()
            return _norm(w, ttk.Style(w).lookup(style, "background"))
        return _norm(w, w.cget("background"))
    except tk.TclError:
        return ""


def _name(w, top):
    text = ""
    try:
        text = " ".join(str(w.cget("text")).split())[:30]
    except tk.TclError:
        pass
    return f"{type(w).__name__} {text!r} ({str(w).replace(str(top), '')[-60:] or '.'})"


def tick_faults(w, top):
    if not isinstance(w, (ttk.Checkbutton, ttk.Radiobutton, tk.Checkbutton, tk.Radiobutton)):
        return []
    if isinstance(w, ttk.Widget) and str(w.cget("style")).endswith("Toolbutton"):
        return []                                # a chip drawn as a button, with its own face, not a tick box
    under = surface(w.master)
    if not under:
        return []
    out = []
    if isinstance(w, ttk.Widget):
        style = str(w.cget("style")) or w.winfo_class()
        st = ttk.Style(w)
        for label, state in (("", None), ("under the mouse ", ["active"])):
            own = _norm(w, st.lookup(style, "background", state) if state else st.lookup(style, "background"))
            if own and own != under:
                out.append(f"tick box {_name(w, top)}: {label}background {own} on a {under} surface")
                break                                    # one line a box: the plain fault covers the hover one
    else:
        for label, opt in (("", "background"), ("under the mouse ", "activebackground")):
            own = _norm(w, w.cget(opt))
            if own and own != under:
                out.append(f"tick box {_name(w, top)}: {label}background {own} on a {under} surface")
                break
    return out


def dropdown_faults(w, top, theme):
    """theme: soe2.style.C, the colors the app's look set."""
    if not isinstance(w, ttk.Combobox):
        return []
    out = []
    style = str(w.cget("style")) or "TCombobox"
    st = ttk.Style(w)
    readonly = "readonly" in str(w.cget("state"))
    field = _norm(w, st.lookup(style, "fieldbackground", ["readonly"] if readonly else None))
    want = _norm(w, theme.get("odd"))
    if field and want and field != want:
        out.append(f"dropdown {_name(w, top)}: field {field}, the theme's field is {want}")
    try:
        pd = w.tk.call("ttk::combobox::PopdownWindow", w)
        lb = w.nametowidget(f"{pd}.f.l")
        bg, fg = _norm(w, lb.cget("background")), _norm(w, lb.cget("foreground"))
        want_bg, want_fg = _norm(w, theme.get("panel2")), _norm(w, theme.get("text"))
        if want_bg and bg != want_bg or want_fg and fg != want_fg:
            out.append(f"dropdown {_name(w, top)}: list {bg} on {fg}, the theme's list is {want_bg} on {want_fg}")
    except (tk.TclError, KeyError):
        pass
    if TYPEAHEAD_TAG not in w.bindtags():
        out.append(f"dropdown {_name(w, top)}: not typeable")
    return out


def corner_faults(w, top):
    """Round themes give a button or field a style made for the color behind it, Bg<rrggbb>.<style>; drawn on another
    color its corners show."""
    if not isinstance(w, (ttk.Button, ttk.Entry, ttk.Combobox, ttk.Spinbox)):
        return []
    style = str(w.cget("style"))
    if not style.startswith("Bg") or "." not in style:
        return []
    made = _norm(w, "#" + style.split(".", 1)[0][2:])
    under = surface(w.master)
    if under and made != under:
        what = "dropdown" if isinstance(w, ttk.Combobox) else "control"
        return [f"{what} {_name(w, top)}: corners drawn for {made} on a {under} surface"]
    return []


def faults(top, theme):
    """-> every fault under top, shown widgets only, one line each."""
    out = []
    for w in walk(top):
        try:
            if not w.winfo_ismapped():
                continue
            out += tick_faults(w, top)
            out += dropdown_faults(w, top, theme)
            out += corner_faults(w, top)
        except tk.TclError:
            continue
    return out


def seen(top):
    """-> (tick boxes, dropdowns) shown under top: how much the check looked at."""
    ticks = drops = 0
    for w in walk(top):
        try:
            if not w.winfo_ismapped():
                continue
        except tk.TclError:
            continue
        if isinstance(w, (ttk.Checkbutton, ttk.Radiobutton, tk.Checkbutton, tk.Radiobutton)):
            ticks += 1
        elif isinstance(w, ttk.Combobox):
            drops += 1
    return ticks, drops
