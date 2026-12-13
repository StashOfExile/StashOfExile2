"""Every input field is a URL field or a no-links field (owner, 9 Dec 2026). Mark each box where it is made:

    e = fieldmark.nolinks(ttk.Entry(parent, textvariable=v))
    e = fieldmark.url(ttk.Entry(parent, textvariable=v), "event")
    e = fieldmark.field(ttk.Entry(parent), link_field)   # url when link_field is given, else nolinks
    t = fieldmark.shown(tk.Text(parent))          # the app writes in it; the player never types there
    t = fieldmark.free(tk.Text(parent))           # the player's own private text, such as Overlay Notes

tools/check_inputs.py fails on an Entry, Text, Spinbox or Combobox that is made without one of these.

A free box is the player's own: it is never shared, so it takes any text. No link rule and no word filter, by the
owner's word on 9 Dec 2026: "notepad is theirs to use how they wish, no policing the notepad, no word filters on
the notepad."

A no-links box refuses a link when its value is taken: when the box is left for another box in its window or for
another program, when Enter is pressed in a one-line box, and when a page's save, add or post asks ok() or ok_in().
The text stays in the box for the player to fix, and a short line under the box says why. Typing is never blocked
key by key.

A URL box asks soe2.core.links.check_box(value, field), with field one of links.py's: source, trade, news or
event.

install() covers the one box made outside our code: tkinter's simpledialog.askstring, used for names. An answer with a
link is asked for again, with the answer kept in the box and the short line under the question."""
import tkinter as tk

from .. import buglog
from .. import cleanguard
from ..core import fieldrule
from ..core import links

NOLINKS, URL, SHOWN, FREE = "nolinks", "url", "shown", "free"
TAG = "SoE2Field"                        # a bind tag put before the box's own, so Enter is judged before a page's
_bound = set()                           # the Tk interpreters TAG's bindings are on


def nolinks(widget):
    """This box takes no links. -> the widget."""
    return _mark(widget, NOLINKS)


def url(widget, field):
    """This box takes a link; field names it for the link checker's per-field allow list. -> the widget."""
    return _mark(widget, URL, field)


def field(widget, link_field=None):
    """A URL box when link_field names one, else a no-links box. -> the widget."""
    return _mark(widget, URL, link_field) if link_field else _mark(widget, NOLINKS)


def shown(widget):
    """Text the app shows: the player never types in it. -> the widget."""
    return _mark(widget, SHOWN)


def free(widget):
    """The player's own private text: any words, any links. -> the widget."""
    cleanguard.free(widget)
    return _mark(widget, FREE)


def kind(widget):
    """NOLINKS, URL, SHOWN, FREE or None."""
    return getattr(widget, "_soe2_field", None)


def _mark(widget, how, field=None):
    try:
        widget._soe2_field = how
        widget._soe2_link_field = field
        if how not in (SHOWN, FREE):
            tags = tuple(widget.bindtags())
            if TAG not in tags:
                widget.bindtags((TAG,) + tags)
            _bind(widget)
    except (AttributeError, tk.TclError):
        buglog.caught()
    return widget


def _bind(widget):
    key = str(widget.tk.call("winfo", "id", "."))
    if key in _bound:
        return
    _bound.add(key)
    widget.bind_class(TAG, "<FocusOut>", _left, add="+")
    widget.bind_class(TAG, "<Return>", _enter, add="+")
    widget.bind_class(TAG, "<KP_Enter>", _enter, add="+")


def _left(e):
    """The box lost the keyboard. A dialog opened over the page, such as a name dialog, is not leaving the box: its
    line would show under a box the player is not using. Judged once the keyboard has landed."""
    w = e.widget
    try:
        w.after(60, lambda: _judge_left(w))
    except tk.TclError:
        buglog.caught()


def _judge_left(w):
    try:
        if not w.winfo_exists():
            return
        try:
            now = w.focus_get()
        except KeyError:                         # the keyboard is in a Tk menu or a native dialog
            return
        if now is not None and now.winfo_toplevel() is not w.winfo_toplevel():
            return
        if now is w:
            return
        refuse(w)
    except tk.TclError:
        buglog.caught()


def _enter(e):
    if isinstance(e.widget, tk.Text):           # Enter in a Text is a new line, never a submit
        return None
    return "break" if refuse(e.widget) else None


def _value(w):
    if isinstance(w, tk.Text):
        return w.get("1.0", "end-1c")
    return w.get()


def _editable(w):
    try:
        return str(w.cget("state")) not in ("disabled", "readonly")
    except tk.TclError:
        return False


def _url_reason(value, field):
    if not value.strip():
        return None
    why = links.check_box(value, field)
    return None if why == links.OK else why


def reason(widget):
    """Why this box's value can't be taken, or None."""
    try:
        how = kind(widget)
        if how not in (NOLINKS, URL) or not _editable(widget):
            return None
        value = _value(widget)
        if how == NOLINKS:
            return fieldrule.no_links_reason(value)
        return _url_reason(value, getattr(widget, "_soe2_link_field", None))
    except (tk.TclError, AttributeError, ValueError, TypeError):
        buglog.caught()
        return None


def refuse(widget, focus=False):
    """True when the box's value is refused; then a short line under the box says why."""
    why = reason(widget)
    if not why:
        return False
    try:
        cleanguard.say(widget, why)
        if focus:
            widget.focus_set()
    except tk.TclError:
        buglog.caught()
    return True


def ok(*widgets):
    """For a save, add or post: True when every box may be taken. Else the first refused box gets the focus and its
    line, and the caller keeps the value where it is."""
    for w in widgets:
        if w is not None and refuse(w, focus=True):
            return False
    return True


def boxes_in(container):
    """Every marked box inside container, the container itself included, in widget order."""
    out, todo = [], [container]
    while todo:
        w = todo.pop(0)
        if kind(w) in (NOLINKS, URL):
            out.append(w)
        try:
            todo.extend(w.winfo_children())
        except tk.TclError:
            buglog.caught()
    return out


def ok_in(container):
    """ok() for every marked box in a dialog or form."""
    return ok(*boxes_in(container))


def links_answer(ask):
    """Wraps simpledialog.askstring: an answer with a link is asked for again, the answer kept for the player to fix."""
    def asking(title, prompt, **kw):
        base = prompt
        while True:
            got = ask(title, prompt, **kw)
            if got is None or not fieldrule.looks_like_link(got):
                return got
            kw["initialvalue"] = got
            prompt = base + "\n\n✕ " + fieldrule.MESSAGE
    asking._soe2_links = True
    asking._soe2_plain = ask
    return asking


def ask_free(title, prompt, **kw):
    """simpledialog.askstring for the player's own private text, such as a note's name: any words, any links."""
    from tkinter import simpledialog
    ask = getattr(simpledialog.askstring, "_soe2_plain", simpledialog.askstring)
    with cleanguard.paused():
        return ask(title, prompt, **kw)


def install():
    """Once at start-up, after cleanguard.install."""
    from tkinter import simpledialog
    if not getattr(simpledialog.askstring, "_soe2_links", False):
        simpledialog.askstring = links_answer(simpledialog.askstring)
