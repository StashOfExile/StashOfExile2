"""Standard keys, right-click menus and striped rows everywhere (2.12.0).

Every list (Treeview), in every window:
  - rows alternate colors like a spreadsheet (in every theme), kept right after rows are added, removed or sorted;
  - Ctrl+C copies the selected rows (tab-separated, pastes into a spreadsheet); Ctrl+A / Delete / Ctrl+Z as before
    (listkeys.py);
  - right-click: the window's own actions for the row (2.36.0: tree.menu_actions), then Copy, Copy every row,
    Select all, and Delete / Undo where that list has them;
  - the Menu key / Shift+F10 opens the same menu from the keyboard (2.36.0).
Every box you type in (Entry, Spinbox, Combobox, Text):
  - Ctrl+A selects everything, Ctrl+Z undoes your last change (Ctrl+C / X / V as always);
  - right-click: Undo, Cut, Copy, Delete, Select all (pasting is Ctrl+V - a click never reads the clipboard).
A widget that already has its own right-click menu keeps it. Plain Tk class bindings - Windows and Linux alike.

Also the poe2db key (Ctrl+Shift+D by default, Settings > Keybinds): opens poe2db's modifier list in your browser. It's a
link only - nothing is read from or copied off that site."""
import tkinter as tk
from tkinter import ttk
import webbrowser

from . import buglog
from .style import C

POE2DB_URL = "https://poe2db.tw/us/Modifiers"
STRIPE = ("row_a", "row_b")
TYPING = ("Entry", "TEntry", "Spinbox", "TSpinbox", "TCombobox")
UNDO_DEPTH = 50


def _stripe_bg():
    return C.get("stripe", "#16213a")


# ================================================================ striped rows
def restripe(tree):
    """Give the visible rows alternating backgrounds, top to bottom (open branches included)."""
    try:
        if not tree.winfo_exists():
            return
        tree.tag_configure(STRIPE[0], background=C["panel"])
        tree.tag_configure(STRIPE[1], background=_stripe_bg())
        n = 0

        def walk(parent):
            nonlocal n
            for iid in tree.get_children(parent):
                cur = list(tree.item(iid, "tags") or ())                 # (read once - 2.25.1)
                want = [t for t in cur if t not in STRIPE and t not in ("odd", "even")] + [STRIPE[n % 2]]
                if cur != want:
                    tree.item(iid, tags=want)
                n += 1
                if tree.item(iid, "open"):
                    walk(iid)
        walk("")
    except tk.TclError:
        pass
    finally:
        try:
            tree._stripe_job = None
        except Exception:
            buglog.caught()


def schedule_restripe(tree):
    if getattr(tree, "_stripe_job", None) is None and not getattr(tree, "_restriping", False):
        try:
            tree._stripe_job = tree.after_idle(lambda: _run_restripe(tree))
        except tk.TclError:
            pass


def _run_restripe(tree):
    tree._restriping = True
    try:
        if getattr(tree, "sorter", None) is not None:      # 3.4.6: a refilled list keeps the order you picked
            from .ui.sortable import reapply
            reapply(tree)
        restripe(tree)
    finally:
        tree._restriping = False


def _patch_treeview():
    """Any change to a list's rows restripes it once things are idle (so a fill of 500 rows restripes once)."""
    if getattr(ttk.Treeview, "_soe2_striped", False):
        return
    ttk.Treeview._soe2_striped = True
    for name in ("insert", "delete", "move", "detach", "reattach"):
        orig = getattr(ttk.Treeview, name)

        def wrapped(self, *a, _orig=orig, **k):
            # 3.4.6: queued before the change, so it runs before the list's own redraw: a sorted list refilled by
            # delete and insert is never drawn for one frame in its fill order
            schedule_restripe(self)
            return _orig(self, *a, **k)
        setattr(ttk.Treeview, name, wrapped)
    orig_item = ttk.Treeview.item

    def item(self, iid, option=None, **kw):              # someone set new tags: put the stripe back
        if "tags" in kw and not getattr(self, "_restriping", False):
            # 2.25.1: keep this row's own stripe instead of restriping the whole list - with 2,000 rows every price
            # that came in restriped all of them (half the time of each update)
            try:
                have = [t for t in (orig_item(self, iid, "tags") or ()) if t in STRIPE]
            except tk.TclError:
                have = []
            new = kw["tags"]
            new = [new] if isinstance(new, str) else list(new or ())
            if have:
                kw["tags"] = [t for t in new if t not in STRIPE and t not in ("odd", "even")] + have[:1]
                return orig_item(self, iid, option, **kw)
            res = orig_item(self, iid, option, **kw)
            schedule_restripe(self)
            return res
        return orig_item(self, iid, option, **kw)
    ttk.Treeview.item = item


# ================================================================ copying rows
def rows_text(tree, iids):
    """The rows as tab-separated text: only the columns the list shows, in the order it shows them (3.4.6: a hidden
    sort column never reaches the clipboard)."""
    lines = []
    cols = list(tree["columns"] or ())
    shown = list(tree["displaycolumns"] or ())
    if not shown or shown == ["#all"]:
        shown = cols
    for iid in iids:
        allv = list(tree.item(iid, "values") or ())
        vals = [allv[cols.index(c)] if c in cols and cols.index(c) < len(allv) else "" for c in shown]
        txt = tree.item(iid, "text")
        if txt:
            vals.insert(0, txt)
        lines.append("\t".join(str(v) for v in vals))
    return "\n".join(lines)


def copy_rows(tree, every=False):
    iids = tree.get_children("") if every else tree.selection()
    if not iids:
        return False
    own = getattr(tree, "copy_text", None)              # r223: a list may say what its Copy puts on the clipboard
    txt = own(iids) if callable(own) else rows_text(tree, iids)
    tree.clipboard_clear()
    tree.clipboard_append(txt)
    return True


# ================================================================ typing boxes: select all / undo
def _get(w):
    try:
        return w.get("1.0", "end-1c") if isinstance(w, tk.Text) else w.get()
    except tk.TclError:
        return None


def _set(w, text):
    if isinstance(w, tk.Text):
        w.delete("1.0", "end")
        w.insert("1.0", text)
    else:
        w.delete(0, "end")
        w.insert(0, text)
        w.icursor("end")


def _editable(w):
    try:
        return str(w.cget("state")) not in ("disabled", "readonly")
    except tk.TclError:
        return True


def select_all(w):
    try:
        if isinstance(w, tk.Text):
            w.tag_add("sel", "1.0", "end-1c")
            w.mark_set("insert", "end-1c")
        else:
            w.selection_range(0, "end")
            w.icursor("end")
    except (tk.TclError, AttributeError):
        pass
    return "break"


class History:
    """Undo for one-line boxes (Tk's own Entry has none). Remembers each value before a change."""

    def __init__(self):
        self.data = {}

    def note(self, w):
        cur = _get(w)
        if cur is None:
            return
        h = self.data.setdefault(str(w), {"last": cur, "stack": []})
        if cur != h["last"]:
            h["stack"].append(h["last"])
            del h["stack"][:-UNDO_DEPTH]
            h["last"] = cur

    def start(self, w):
        cur = _get(w)
        if cur is not None:
            h = self.data.setdefault(str(w), {"last": cur, "stack": []})
            if not h["stack"]:
                h["last"] = cur

    def undo(self, w):
        h = self.data.get(str(w))
        if not h or not h["stack"] or not _editable(w):
            return "break"
        prev = h["stack"].pop()
        h["last"] = prev
        _set(w, prev)
        return "break"


HISTORY = History()


# ================================================================ the menus
def _menu(widget):
    from .style import menu_colors                      # 3.3.0 owner: one menu look, the drop-down list's
    from . import themes as TH
    # r189 owner: the theme's own colors go to Tk as they are. Toned again, a light theme's hover text went pale
    with TH.raw():
        return tk.Menu(widget, tearoff=0, **{k.lower(): v for k, v in menu_colors().items()})


def _own_menu(widget):
    """True when this widget has its own right-click (Game search look-up, Wealth's item menu ...)."""
    try:
        return bool(widget.bind("<Button-3>"))
    except tk.TclError:
        return False


def edit_menu(e):
    w = e.widget
    if _own_menu(w) or not isinstance(w, tk.Misc):
        return None
    try:
        w.focus_set()
    except tk.TclError:
        pass
    ed = _editable(w)
    try:
        has_sel = bool(w.tag_ranges("sel")) if isinstance(w, tk.Text) else w.selection_present()
    except (tk.TclError, AttributeError):
        has_sel = False
    st = lambda on: "normal" if on else "disabled"                       # noqa: E731
    h = HISTORY.data.get(str(w))
    can_undo = ed and (bool(h and h["stack"]) if not isinstance(w, tk.Text) else True)
    m = _menu(w)
    m.add_command(label="Undo", accelerator="Ctrl+Z", state=st(can_undo),
                  command=lambda: w.event_generate("<<Undo>>") if isinstance(w, tk.Text) else HISTORY.undo(w))
    m.add_separator()
    m.add_command(label="Cut", accelerator="Ctrl+X", state=st(ed and has_sel), command=lambda: _edit(w, "<<Cut>>"))
    m.add_command(label="Copy", accelerator="Ctrl+C", state=st(has_sel), command=lambda: w.event_generate("<<Copy>>"))
    # (GGG policy: no Paste here - a click never reads the clipboard; Ctrl+V in the box is a key press)
    m.add_command(label="Delete", accelerator="Del", state=st(ed and has_sel), command=lambda: _edit(w, "<<Clear>>"))
    m.add_separator()
    m.add_command(label="Select all", accelerator="Ctrl+A", command=lambda: select_all(w))
    m.tk_popup(e.x_root, e.y_root)
    return "break"


def _edit(w, ev):
    w.event_generate(ev)
    HISTORY.note(w)


def list_menu(app, e):
    tree = e.widget
    if _own_menu(tree):
        return None
    row = tree.identify_row(e.y)
    if row and row not in tree.selection():
        tree.selection_set(row)
        tree.focus(row)
    try:
        tree.focus_set()
    except tk.TclError:
        pass
    key, delete = app.listkit_owner(tree)
    sel = tree.selection()
    st = lambda on: "normal" if on else "disabled"                       # noqa: E731
    m = _menu(tree)
    n = len(sel)
    acts = getattr(tree, "menu_actions", None)          # 2.36.0: the window's own actions for the rows
    # r223: a list with menu_on_empty set gets its own lines on empty space too, Clear history on Link Catcher
    acts = acts(sel) if callable(acts) and (sel or getattr(tree, "menu_on_empty", False)) else []
    blocks = menu_blocks(acts)

    def put(block):
        for label, fn, *rest in block:
            on = rest[0] if rest else True
            m.add_command(label=label, state=st(on), command=fn, accelerator=rest[1] if len(rest) > 1 else "")
        return bool(block)

    # 3.3.0 owner: menus differed from page to page. One order on every list: the main action in bold and what
    # opens elsewhere, Copy; rename, tags, key, move; post, add, report; select all, undo, delete; admin lines.
    if put(blocks["top"]):
        try:
            import tkinter.font as tkfont
            bold = tkfont.nametofont("TkMenuFont").copy()
            bold.configure(weight="bold")
            m._soe2_bold = bold                                 # kept alive with the menu
            m.entryconfigure(0, font=bold)
        except tk.TclError:
            pass
    m.add_command(label=f"Copy {n} rows" if n > 1 else "Copy", accelerator="Ctrl+C",
                  state=st(n), command=lambda: copy_rows(tree))
    m.add_command(label="Copy every row", state=st(tree.get_children("")), command=lambda: copy_rows(tree, every=True))
    for name in ("edit", "share"):
        if blocks[name]:
            m.add_separator()
            put(blocks[name])
    m.add_separator()
    multi = str(tree.cget("selectmode")) == "extended"
    m.add_command(label="Select all", accelerator="Ctrl+A", state=st(multi and tree.get_children("")),
                  command=lambda: tree.selection_set(tree.get_children("")))
    m.add_command(label="Undo", accelerator="Ctrl+Z", state=st(key is not None and app.can_undo(key)),
                  command=lambda: app.undo_last(key))
    put(blocks["remove"])
    if delete is not None:
        m.add_command(label=f"Delete {n}" if n > 1 else "Delete", accelerator="Del", state=st(n),
                      command=lambda: delete(tree.selection()))
    if blocks["admin"]:
        m.add_separator()
        put(blocks["admin"])
    m.tk_popup(e.x_root, e.y_root)
    return "break"


EDIT_WORDS = ("rename", "edit", "duplicate", "tags", "key", "move", "group", "note", "pin")
SHARE_WORDS = ("post", "add to mine", "report", "share", "publish")
REMOVE_WORDS = ("remove", "delete", "forget", "clear")


def menu_blocks(acts):
    """A list's own menu lines, sorted into the one order every menu uses. A line is (label, command, enabled,
    key). -> {"top", "edit", "share", "remove", "admin"}, each in the order the page gave. The page's own
    separators are dropped: the blocks are the separators now."""
    out = {"top": [], "edit": [], "share": [], "remove": [], "admin": []}
    for a in acts or ():
        if a is None:
            continue
        low = str(a[0]).lower().lstrip("☆▲⚑⌨🏷📤📋 ").strip()
        if low.startswith("admin"):
            name = "admin"
        elif low.startswith(REMOVE_WORDS):
            name = "remove"
        elif low.startswith(SHARE_WORDS):
            name = "share"
        elif any(w in low for w in EDIT_WORDS) and not low.startswith(("open", "search", "copy")):
            name = "edit"
        else:
            name = "top"
        out[name].append(a)
    return out


def menu_key(e=None):
    """2.36.0: the Menu key / Shift+F10 opens the right-click menu of whatever has the keyboard (a list: at its focused
    row; a box: at the cursor) - so every menu works without a mouse."""
    root = e.widget.winfo_toplevel() if e is not None else None
    try:
        w = (root or tk._default_root).focus_get()
    except (tk.TclError, KeyError, AttributeError):
        w = None
    if w is None:
        return None
    x, y = 12, 12
    try:
        if isinstance(w, ttk.Treeview):
            row = w.focus() or (w.selection() or ("",))[0]
            if row and not w.selection():
                w.selection_set(row)
            box = w.bbox(row) if row else ""
            if box:
                x, y = box[0] + 24, box[1] + box[3] // 2
        else:
            x, y = min(40, max(4, w.winfo_width() // 2)), max(4, w.winfo_height() // 2)
        w.event_generate("<Button-3>", x=x, y=y, rootx=w.winfo_rootx() + x, rooty=w.winfo_rooty() + y)
    except tk.TclError:
        return None
    return "break"


# ================================================================ wiring (once, at start-up)
def install(app):
    root = app.root
    C.setdefault("stripe", "#16213a")
    _patch_treeview()
    try:                                               # GGG policy: a click never reads the clipboard - Tk's
        root.event_delete("<<PasteSelection>>")        # middle-click paste is off (Ctrl+V, a key press, stays)
    except tk.TclError:
        pass
    try:
        root.option_add("*Text.undo", True)            # Text boxes made from now on keep an undo history
        root.option_add("*Text.autoSeparators", True)
    except tk.TclError:
        pass
    from . import cleanguard                           # 3.3.0 owner: every typing box refuses the filtered words
    cleanguard.install(root)
    from .ui import fieldmark                          # owner, 9 Dec: a name asked for in a small window takes no links
    fieldmark.install()
    for cls in TYPING + ("Text",):
        root.bind_class(cls, "<Button-3>", edit_menu, add="+")
        root.bind_class(cls, "<Control-a>", lambda e: select_all(e.widget))
        root.bind_class(cls, "<Control-A>", lambda e: select_all(e.widget))
    for cls in TYPING:
        root.bind_class(cls, "<FocusIn>", lambda e: HISTORY.start(e.widget), add="+")
        root.bind_class(cls, "<KeyRelease>", lambda e: HISTORY.note(e.widget), add="+")
        root.bind_class(cls, "<<Paste>>", lambda e: e.widget.after_idle(lambda w=e.widget: HISTORY.note(w)), add="+")
        root.bind_class(cls, "<Control-z>", lambda e: HISTORY.undo(e.widget))
        root.bind_class(cls, "<Control-Z>", lambda e: HISTORY.undo(e.widget))
    # 2.38.0: the mouse wheel never changes a dropdown. On Windows Tk sends the wheel to the box that has the keyboard,
    # not the one under the mouse, so after picking e.g. Mirror of Kalandra, scrolling the list below quietly changed
    # the pick (Stash tab's currency "went back"). Pick with a click or the arrow keys.
    # (Replacing the class binding - not "break" - so the page around it still scrolls with the wheel.)
    for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        root.bind_class("TCombobox", seq, lambda e: None)
    root.bind_class("Treeview", "<Button-3>", lambda e: list_menu(app, e), add="+")
    for seq in ("<Shift-F10>", "<KeyPress-App>", "<KeyPress-Menu>"):    # 2.36.0: menus without a mouse
        try:
            root.bind_all(seq, menu_key, add="+")
        except tk.TclError:
            pass
    root.bind_class("Treeview", "<Control-c>", lambda e: copy_rows(e.widget) and "break", add="+")
    root.bind_class("Treeview", "<Control-C>", lambda e: copy_rows(e.widget) and "break", add="+")
    for ev in ("<<TreeviewOpen>>", "<<TreeviewClose>>"):
        root.bind_class("Treeview", ev, lambda e: schedule_restripe(e.widget), add="+")
    excel_columns(root)


# Owner, 7 Dec 2026: dragging a column's edge works like a spreadsheet. Tk's own drag keeps the table's total width,
# so it shrinks or grows the columns to the right as you drag; and Tk fits every stretching column back into the
# list's width, so the dragged one jumps back. Here nothing stretches while you drag, the drag changes that one
# column only, and afterwards only the last column stretches to fill the space.
_EXCEL_TCL = r"""
namespace eval ttk::treeview {}
proc ttk::treeview::soe2.cols {w} {
    set cols [$w cget -displaycolumns]
    if {$cols eq "#all" || $cols eq ""} { set cols [$w cget -columns] }
    return [llength $cols]
}
proc ttk::treeview::resize.press {w x y} {
    variable State
    set State(pressMode) "resize"
    set State(resizeColumn) [$w identify column $x $y]
    set start [expr {[lsearch -exact [$w cget -show] tree] >= 0 ? 0 : 1}]
    set last [soe2.cols $w]
    for {set i $start} {$i <= $last} {incr i} { $w column #$i -stretch 0 }
}
proc ttk::treeview::resize.drag {w x} {
    variable State
    set col $State(resizeColumn)
    set n [string range $col 1 end]
    set start [expr {[lsearch -exact [$w cget -show] tree] >= 0 ? 0 : 1}]
    set last [soe2.cols $w]
    set left 0
    set total 0
    for {set i $start} {$i <= $last} {incr i} {
        set cw [$w column #$i -width]
        if {$i < $n} { incr left $cw }
        incr total $cw
    }
    set xo [expr {round([lindex [$w xview] 0] * $total)}]
    set new [expr {max([$w column $col -minwidth], $x - $left + $xo)}]
    $w column $col -width $new
}
proc ttk::treeview::resize.release {w x} {
    set start [expr {[lsearch -exact [$w cget -show] tree] >= 0 ? 0 : 1}]
    set last [soe2.cols $w]
    for {set i $start} {$i <= $last} {incr i} {
        $w column #$i -stretch [expr {$i == $last}]
    }
}
"""


def excel_columns(root):
    """Once per app: column edges drag like a spreadsheet's, in every list (Tk's own drag code, replaced)."""
    try:
        root.tk.eval("package require Ttk")
        root.tk.eval(_EXCEL_TCL)
    except tk.TclError:
        buglog.caught()


NINJA_URL = "https://poe.ninja/"


def open_ninja():
    """3.3.0 owner: Ctrl+Shift+N - poe.ninja's Path of Exile 2 economy pages."""
    try:
        webbrowser.open(NINJA_URL)
        return True
    except Exception:
        return False


def open_poe2db():
    try:
        webbrowser.open(POE2DB_URL)
        return True
    except Exception:
        return False


def fit_shares(widths, floors, room):
    """Column widths that fill `room` exactly, each in proportion to its width now and never under its floor.
    widths, floors: lists in display order. When even the floors don't fit, the floors (the list then scrolls)."""
    n = len(widths)
    if not n or room <= 0:
        return list(widths)
    if sum(floors) >= room:
        return [int(f) for f in floors]
    out, free, left = [None] * n, room, list(range(n))
    while left:                                   # a column pinned at its floor gives its share to the others
        total = sum(max(1, widths[i]) for i in left)
        pinned = [i for i in left if max(1, widths[i]) * free / total < floors[i]]
        if not pinned:
            for i in left:
                out[i] = int(max(1, widths[i]) * free / total)
            break
        for i in pinned:
            out[i] = int(floors[i])
            free -= out[i]
            left.remove(i)
    out[-1] += room - sum(out)                    # (rounding: the last column takes the odd pixels)
    return out


def _tree_col(tree):
    """The width the first tree column takes, when the list shows it; 0 for a list of headings only."""
    try:
        return int(tree.column("#0", "width")) if "tree" in str(tree.cget("show")) else 0
    except (tk.TclError, ValueError):
        return 0


def fit_columns(tree, floor=lambda cid: 40, with_tree=False):
    """Owner, 8 Dec 2026: the columns fill the list's full width and refit when it resizes, so every column stays
    in view. One refit per resize, in place. with_tree: the first tree column "#0" is fitted with the others;
    otherwise it keeps its width and the others share the rest."""
    job = [None]

    def shown():
        cols = [c for c in tree["displaycolumns"] if c != "#all"] or list(tree["columns"])
        return (["#0"] + cols) if with_tree and _tree_col(tree) else cols

    def refit():
        job[0] = None
        try:
            cols = shown()
            room = tree.winfo_width() - 4 - (0 if with_tree else _tree_col(tree))
            if room < 50 or not cols:
                return
            now = [int(tree.column(c, "width")) for c in cols]
            new = fit_shares(now, [int(floor(c)) for c in cols], room)
            for c, w0, w1 in zip(cols, now, new):
                if w0 != w1:
                    tree.column(c, width=w1)
        except tk.TclError:
            pass

    def soon(_e=None):
        if job[0] is None:
            job[0] = tree.after_idle(refit)

    def dragged(_e=None):
        """A heading border was dragged: the widths you set stay, the last column takes up the difference."""
        try:
            cols = shown()
            room = tree.winfo_width() - 4 - (0 if with_tree else _tree_col(tree))
            now = [int(tree.column(c, "width")) for c in cols]
            last = now[-1] + room - sum(now)
            if room < 50 or sum(now) == room:
                return
            if last >= int(floor(cols[-1])):
                tree.column(cols[-1], width=last)
            else:
                soon()
        except tk.TclError:
            pass
    tree.bind("<Configure>", soon, add="+")
    tree.bind("<ButtonRelease-1>", lambda e: tree.after_idle(dragged), add="+")
    tree.fit_now = soon
    return soon

