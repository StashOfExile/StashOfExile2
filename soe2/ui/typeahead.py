"""Typeable dropdowns: in a ttk.Combobox's open list, letters jump to the first entry that starts with them.

Owner, 4 Dec 2026: every dropdown is typeable. Letters typed within a second add up, so "gr" goes past "Gold" to
"Greater Chaos Orb"; a pause starts over. Enter picks the marked entry, as the list already does.

3.4.6 owner, r185: dropdowns stopped opening on Windows once every box was made typeable at start. The list window
is now never made by us: Tk makes it when you open the box, as it always has, and the typing is hooked on after that,
through a bind tag that runs after the box's own class binding.

r193 owner, step 7: a click anywhere on a dropdown opens its list, the text part included: click_opens."""
import re
import time
import tkinter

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
    if key in _ready and w.bind_class(TAG):    # a new Tk with the same address has no bindings yet
        return
    _ready.add(key)

    def opened(e):
        try:
            _hook_list(e.widget)
        except Exception:
            from .. import buglog
            buglog.caught()

    def clicked(e):
        try:
            click_opens(e.widget, e.x, e.y)
            _hook_list(e.widget)
        except Exception:
            from .. import buglog
            buglog.caught()
    w.bind_class(TAG, "<ButtonPress-1>", clicked, add="+")
    for seq in ("<KeyPress-Down>", "<Alt-KeyPress-Down>", "<<Invoke>>"):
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


def click_opens(cb, x, y):
    """r193 owner, step 7: a click anywhere on a dropdown opens its list, the text part too, in a box you type in.
    Tk's own press already opened the list for a readonly box or the arrow, and set the cursor for a click on the
    text; this opens the list for that last case, with the text marked. Typing then goes into the box through the open
    list, _type_in, and replaces the marked text.
    -> True when this click opened the list."""
    if not cb.instate(["!disabled", "!readonly"]):
        return False
    if not str(cb.identify(x, y)).endswith("textarea"):
        return False
    if not cb.cget("values") and not getattr(cb, "_soe2_user", None):
        return False                          # nothing to list: the box stays a plain text box
    cb.selection_range(0, "end")              # as Item in Top Up: what you type next replaces the text
    cb.icursor("end")
    cb.tk.call("ttk::combobox::Post", cb)
    return True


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

    def on_key(ch, keysym=""):
        if not cb.instate(["readonly"]):
            return _type_in(cb, lb, ch, keysym)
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
            _mark(cb, lb, i)
        return "break"

    cmd = cb.register(on_key)
    tk_.call("bind", lb, "<KeyPress>", f"+if {{[{cmd} %A %K] eq \"break\"}} break")


def _mark(cb, lb, i):
    """Mark entry i of the open list, or none when i is None."""
    tk_ = cb.tk
    tk_.call(lb, "selection", "clear", 0, "end")
    if i is None:
        return
    tk_.call(lb, "selection", "set", i)
    tk_.call(lb, "activate", i)
    tk_.call(lb, "see", i)


def best(values, text):
    """The index of the first value that starts with text, else the first that holds it; None if none."""
    t = (text or "").strip().lower()
    if not t:
        return None
    i = match(values, t)
    if i is not None:
        return i
    return next((k for k, v in enumerate(values) if t in str(v).lower()), None)


def _type_in(cb, lb, ch, keysym):
    """r191 owner, step 9: a box you can type in takes the typing while its list is open. The letter goes into the
    box, the page's own filter runs as it does for a key in the box, the list shows the new choices and the best
    match is marked: Enter picks it, Esc keeps what you typed."""
    tk_ = cb.tk
    if keysym in ("BackSpace", "Delete"):
        if cb.selection_present():
            cb.delete("sel.first", "sel.last")
        elif keysym == "BackSpace" and cb.index("insert") > 0:
            cb.delete(cb.index("insert") - 1)
        elif keysym == "Delete":
            cb.delete("insert")
    elif keysym == "Down" and not tk_.splitlist(tk_.call(lb, "curselection")):
        _mark(cb, lb, 0 if int(tk_.call(lb, "size")) else None)
        return "break"
    elif ch and ch.isprintable() and keysym not in ("Return", "Escape", "Tab"):
        if cb.selection_present():
            cb.delete("sel.first", "sel.last")
        cb.insert("insert", ch)
    else:
        return ""
    before = tuple(tk_.splitlist(cb.cget("values")))
    _key_release(cb, keysym or "space", ch)
    if tuple(tk_.splitlist(cb.cget("values"))) != before:
        tk_.call("::ttk::combobox::ConfigureListbox", cb)
        tk_.call("::ttk::combobox::PlacePopdown", cb, f"{cb}.popdown")
    _mark(cb, lb, best(list(tk_.splitlist(tk_.call(lb, "get", 0, "end"))), cb.get()))
    return "break"


_FIELD = re.compile(r"%(.)")


def _key_release(cb, keysym, ch):
    """Run the box's own key-release bindings, as a key typed in the box runs them: the page's filter, the word
    check. A made-up key event goes to the window that has the keyboard, the open list, so each binding's script
    is run here with the key's fields filled in."""
    tk_ = cb.tk
    fields = {"%": "%", "K": keysym, "A": ch or "", "W": str(cb), "T": "3", "#": "0", "E": "0"}
    for tag in tk_.splitlist(tk_.call("bindtags", cb)):
        script = tk_.call("bind", tag, "<KeyRelease>")
        if not script:
            continue
        run = _FIELD.sub(lambda m: tkinter._stringify(fields.get(m.group(1), "??")), str(script))
        if str(tk_.call("catch", run)) == "3":                    # the script said break
            break
