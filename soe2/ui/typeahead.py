"""Typeable dropdowns: in a ttk.Combobox's open list, letters jump to the first entry that starts with them.

Owner, 4 Dec 2026: every dropdown is typeable. Letters typed within a second add up, so "gr" goes past "Gold" to
"Greater Chaos Orb"; a pause starts over. Enter picks the marked entry, as the list already does."""
import time

PAUSE = 1.0                                  # seconds between keys before the typed prefix starts over


def match(values, prefix, start=0):
    """The index of the first value at or after start that starts with prefix, wrapping round; None if none."""
    p = prefix.lower()
    n = len(values)
    for k in range(n):
        i = (start + k) % n
        if str(values[i]).lower().startswith(p):
            return i
    return None


def everywhere(root):
    """Every dropdown in the app is typeable: each ttk.Combobox gets type-ahead the first time it shows.
    Owner, 6 Dec 2026: one pass so they all work the same. Called once, at start."""
    def shown(e):
        try:
            make_typeable(e.widget)
        except Exception:
            from .. import buglog
            buglog.caught()
    root.bind_class("TCombobox", "<Map>", shown, add="+")


def make_typeable(cb):
    """Bind type-ahead to cb's drop-down list. -> None. Safe to call more than once."""
    if getattr(cb, "_typeahead", False):
        return
    cb._typeahead = True
    state = {"prefix": "", "at": 0.0}

    try:
        pop = cb.tk.call("ttk::combobox::PopdownWindow", cb)
    except Exception:                         # a Tk without the stock popdown: the entry still takes typing
        from .. import buglog
        buglog.caught()
        return
    lb = f"{pop}.f.l"                         # a Tcl-made listbox: Python has no widget object for it
    tk_ = cb.tk

    def on_key(ch):
        if not ch or not ch.isprintable() or not ch.strip():
            return ""
        now = time.monotonic()
        state["prefix"] = (state["prefix"] if now - state["at"] < PAUSE else "") + ch
        state["at"] = now
        values = list(tk_.splitlist(tk_.call(lb, "get", 0, "end")))
        cur = [int(x) for x in tk_.splitlist(tk_.call(lb, "curselection"))]
        start = cur[0] if cur and len(state["prefix"]) > 1 else (cur[0] + 1 if cur else 0)
        i = match(values, state["prefix"], start)
        if i is not None:
            tk_.call(lb, "selection", "clear", 0, "end")
            tk_.call(lb, "selection", "set", i)
            tk_.call(lb, "activate", i)
            tk_.call(lb, "see", i)
        return "break"

    cmd = cb.register(on_key)
    tk_.call("bind", lb, "<KeyPress>", f"+if {{[{cmd} %A] eq \"break\"}} break")
