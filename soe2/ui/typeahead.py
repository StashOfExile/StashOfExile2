"""Typeable dropdowns: in a ttk.Combobox's open list, letters jump to the first entry that starts with them.

Owner, 4 Dec 2026: every dropdown is typeable. Letters typed within a second add up, so "gr" goes past "Gold" to
"Greater Chaos Orb"; a pause starts over. Enter picks the marked entry, as the list already does.

3.4.6 owner, r185: dropdowns stopped opening on Windows once every box was made typeable at start. The list window
is now never made by us: Tk makes it when you open the box, as it always has, and the typing is hooked on after that,
through a bind tag that runs after the box's own class binding."""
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


TAG = "SoeTypeahead"                         # runs after TCombobox's own bindings: the list exists by then
_ready = set()                               # the Tcl interpreters that have the tag's bindings


def everywhere(root):
    """Every dropdown in the app is typeable: each ttk.Combobox gets the tag the first time it shows.
    Owner, 6 Dec 2026: one pass so they all work the same. Called once, at start."""
    def shown(e):
        try:
            make_typeable(e.widget)
        except Exception:
            from .. import buglog
            buglog.caught()
    root.bind_class("TCombobox", "<Map>", shown, add="+")


def _ensure_tag(w):
    key = str(w.tk)
    if key in _ready:
        return
    _ready.add(key)

    def opened(e):
        try:
            _hook_list(e.widget)
        except Exception:
            from .. import buglog
            buglog.caught()
    for seq in ("<ButtonPress-1>", "<KeyPress-Down>", "<Alt-KeyPress-Down>", "<<Invoke>>"):
        w.bind_class(TAG, seq, opened, add="+")
    w.bind_class(TAG, "<<ComboboxSelected>>", unmark, add="+")


def unmark(e):
    """Owner, 12 Dec 2026: after a pick, no text is marked. Tk marks the whole text on a pick; focus stays on the box
    and shows as its border."""
    try:
        e.widget.selection_clear()
        e.widget.icursor("end")
    except Exception:
        from .. import buglog
        buglog.caught()


def make_typeable(cb):
    """Make cb's drop-down list typeable. Nothing is made now: the hook runs when the list opens. Safe to call more
    than once. -> None."""
    if getattr(cb, "_typeahead", False):
        return
    cb._typeahead = True
    try:
        _ensure_tag(cb)
        tags = list(cb.bindtags())
        if TAG not in tags:
            at = tags.index("TCombobox") + 1 if "TCombobox" in tags else 1
            cb.bindtags(tuple(tags[:at] + [TAG] + tags[at:]))
    except Exception:
        from .. import buglog
        buglog.caught()


def _hook_list(cb):
    """The list is open (Tk made it): bind the typing to it, once."""
    if getattr(cb, "_typeahead_list", False):
        return
    tk_ = cb.tk
    pop = f"{cb}.popdown"
    if not int(tk_.call("winfo", "exists", pop)):
        return                                # (not opened after all - disabled, or a press on the text part)
    cb._typeahead_list = True
    state = {"prefix": "", "at": 0.0}
    lb = f"{pop}.f.l"                         # a Tcl-made listbox: Python has no widget object for it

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
