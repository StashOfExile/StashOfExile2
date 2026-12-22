"""Link Catcher, BETA: the window that lists web links caught from game chat, its switch and its one prompt.

The logic and every word live in soe2/core/linkcatch.py. The helpers' Client.txt reader in alerts_page.py hands each
chat_link event to catch(). A link opens only when the player picks it and clicks Open or double-clicks it, or clicks its
row in the box on the Overlay, linkcatch_box.py. No safety marks or checks: the player decides.

GGG ToS: reads only the Client.txt lines the helpers already follow; never touches the game, never sends anything to
it, never opens anything by itself."""
import json
import os
import time
import tkinter as tk
import webbrowser
from tkinter import ttk

from .. import buglog
from ..config import P, SETTINGS, save_json
from ..core import linkcatch as LC

W = LC.WORDS
COLS = ("time", "channel", "site", "link")


# ---------------------------------------------------------------- the switch and the reader
def caught(app):
    """The one list, read from the saved history the first time. Loading never shows the box on the Overlay."""
    c = getattr(app, "_lc_caught", None)
    if c is None:
        c = app._lc_caught = LC.Caught()
        try:
            if c.load(_read_history()):
                buglog.record("caught", "Link Catcher history rows skipped")
        except Exception:
            buglog.caught()
    return c


def _read_history():
    """HISTORY_FILE's data, or None. A file that doesn't read as JSON is kept beside it as .bad and the list starts
    empty."""
    path = P(LC.HISTORY_FILE)
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        buglog.caught()
        try:
            os.replace(path, path + ".bad")
        except OSError:
            buglog.caught()
        return None


def save_history(app):
    return save_json(LC.HISTORY_FILE, caught(app).saved())


def clear_history(app):
    """Clear history: the list, the window and the box empty in place, and the saved file too."""
    caught(app).clear()
    save_history(app)
    win = getattr(app, "_lc_win", None)
    if win is not None:
        win.sync()
    from . import linkcatch_box
    linkcatch_box.refresh(app)


def delete_rows(app, ids):
    """Delete in the list's menu or the Del key: the picked links leave the list, the window and the box in place,
    and the saved file too."""
    if not caught(app).remove(ids):
        return 0
    save_history(app)
    win = getattr(app, "_lc_win", None)
    if win is not None:
        win.sync()
    from . import linkcatch_box
    linkcatch_box.refresh(app)
    return len(ids)


def set_on(app, want):
    """Overlay › Helpers' switch, Quick settings and the prompt. On starts the helpers' Client.txt reader."""
    LC.cfg()["on"] = bool(want)
    save_json("settings.json", SETTINGS)
    try:
        if want:
            from .. import newchip
            newchip.used(W["name"])
            app.breach_start()
        else:
            from . import linkcatch_box
            linkcatch_box.hide(app)
            if not app.log_wanted():
                app.br_reader = None
    except Exception:
        buglog.caught()


def catch(app, data):
    """A chat_link event from the log, while Link Catcher is on: the links go in the list, the window updates."""
    if not LC.active():
        return []
    rows, new = caught(app).add_links(data)
    if rows:
        app._lc_last = time.strftime("%H:%M")
        save_history(app)
        win = getattr(app, "_lc_win", None)
        if win is not None:
            win.sync()
        try:
            from . import linkcatch_box
            if new:                                  # only a link not in the history yet shows the box
                linkcatch_box.new_links(app)
            else:
                linkcatch_box.refresh(app)
        except Exception:
            buglog.caught()
    return rows


def state(app):
    if not LC.active():
        return "off"
    return "on" if getattr(app, "br_reader", None) is not None else "warn"


def status(app):
    if getattr(app, "br_reader", None) is None:
        return getattr(app, "br_note", "") or "On - looking for Client.txt…"
    n = len(caught(app).rows)
    last = getattr(app, "_lc_last", None)
    return W["status_last"].format(n=n, t=last) if n and last else W["status_on"]


# ---------------------------------------------------------------- opening a link: only on the player's click
def open_row(app, row, say=None):
    """The player clicked this row's link. -> True when the browser was asked to open it."""
    return _open(row, say or (lambda _t: None))


def _open(row, say):
    try:
        webbrowser.open(row["url"])
        say(W["opened"])
        return True
    except Exception:
        buglog.caught()
        return False


# ---------------------------------------------------------------- the window
def when(ts, now=None):
    """A row's time: 14:05 for today, Dec 20 14:05 for another day."""
    t, today = time.localtime(ts), time.localtime(now)
    if t[:3] == today[:3]:
        return time.strftime("%H:%M", t)
    return time.strftime("%b %d %H:%M", t)


class LinkWindow:
    """Built hidden and shown once, ready. Closing hides it; new links go in place, the list is never rebuilt."""

    def __init__(self, app):
        from ..chrome import EmptyState, section
        from ..style import C
        from ..ui.sortable import sortable
        self.app = app
        self.w = w = tk.Toplevel(app.root, bg=C["panel"])
        w.withdraw()
        w.title(W["win_title"])
        try:
            w.transient(app.root)
        except tk.TclError:
            pass
        w.protocol("WM_DELETE_WINDOW", self.hide)
        w.bind("<Escape>", lambda _e: self.hide())
        outer, body = section(w, W["win_title"], note=W["win_intro"], expand=True)
        outer.pack(fill="both", expand=True, padx=8, pady=8)
        bar = tk.Frame(body, bg=body["bg"])
        bar.pack(fill="x", pady=(0, 8))
        self.open_b = ttk.Button(bar, text=W["open"], style="Primary.TButton", command=self.open_pick)
        self.open_b.pack(side="left")
        self.open_b.state(["disabled"])
        from ..style import Tooltip
        Tooltip(self.open_b, W["open_tip"])
        tk.Label(bar, text="BETA", bg=body["bg"], fg=C["accent"], font=("Segoe UI", 9, "bold")).pack(side="right")
        self.note = tk.Label(bar, text="", bg=body["bg"], fg=C["muted"], anchor="w")
        self.note.pack(side="left", padx=(12, 0), fill="x", expand=True)
        self.holder = tk.Frame(body, bg=body["bg"])
        self.holder.pack(fill="both", expand=True)
        self.tv = tv = ttk.Treeview(self.holder, columns=COLS, show="headings", height=12, selectmode="extended")
        for col, key, wd in (("time", "col_time", 70), ("channel", "col_channel", 90), ("site", "col_site", 200),
                             ("link", None, 320)):
            tv.heading(col, text=W[key] if key else "")
            tv.column(col, width=wd, stretch=col in ("site", "link"), anchor="w")
        sortable(tv, {"time": "time", "channel": "word", "site": "word", "link": "word"}, first="time", desc=True,
                 values={"time": self._ts})
        tv.menu_actions = self.menu_actions
        tv.menu_on_empty = True                      # empty space still offers Clear history
        tv.copy_text = self.copy_text
        reg = getattr(app, "list_register", None)
        if callable(reg):                            # Select all, Delete and the Del key, as on every list
            reg("linkcatch", tv, delete=lambda ids: delete_rows(self.app, ids))
        tv.bind("<<TreeviewSelect>>", lambda _e: self.picked())
        tv.bind("<Double-1>", lambda _e: self.open_pick())
        tv.bind("<Return>", lambda _e: self.open_pick())
        self.empty = EmptyState(self.holder, "", W["empty"], bg_key="panel2")
        self.shown_ids = set()
        self.sync()
        from ..style import center_over
        center_over(w, app.root)

    def show(self):
        self.sync()
        self.w.deiconify()
        self.w.lift()
        try:
            self.tv.focus_set()
        except tk.TclError:
            pass

    def hide(self):
        self.w.withdraw()

    def say(self, text):
        try:
            self.note.config(text=text)
        except tk.TclError:
            pass

    def values(self, r):
        return (when(r["ts"]), r["channel"], r["site"], r["url"])

    def _ts(self, iid):
        r = caught(self.app).get(iid)
        return str(r["ts"]) if r else ""

    def copy_text(self, ids):
        """Copy in the list's menu and Ctrl+C: the picked links, one per line."""
        rows = [caught(self.app).get(i) for i in ids]
        return "\n".join(r["url"] for r in rows if r)

    def menu_actions(self, _sel):
        """The right-click menu, through listkit.list_menu: Open in bold, then Copy, Select all, Undo, Clear history
        with the remove lines, and Delete."""
        n = len(caught(self.app).rows)
        return [(W["open"], self.open_pick, self.pick() is not None), (W["clear"], self.ask_clear, bool(n))]

    def ask_clear(self):
        n = len(caught(self.app).rows)
        if not n:
            return None
        from ..ui.askbox import ask
        return ask(self.w, W["clear_ask"].format(n=n), [(W["clear_yes"], lambda: clear_history(self.app)),
                                                         (W["clear_no"], lambda: None)], title=W["name"])

    def sync(self):
        """Only what changed: a new link is added, a changed mark is set in place, a link past the limit goes."""
        try:
            rows = caught(self.app).rows
            ids = {r["id"] for r in rows}
            for gone in self.shown_ids - ids:
                self.tv.delete(gone)
            for r in rows:
                vals = self.values(r)
                if r["id"] in self.shown_ids:
                    if tuple(self.tv.item(r["id"], "values")) != vals:
                        self.tv.item(r["id"], values=vals)
                else:
                    self.tv.insert("", "end", iid=r["id"], values=vals)
            self.shown_ids = ids
            from ..ui.sortable import reapply
            reapply(self.tv)
            if rows:
                self.empty.pack_forget()
                if not self.tv.winfo_manager():
                    self.tv.pack(fill="both", expand=True)
            else:
                self.tv.pack_forget()
                if not self.empty.winfo_manager():
                    self.empty.pack(pady=16)
            self.picked()
        except tk.TclError:
            buglog.caught()

    def pick(self):
        """The one picked link; None with none or several picked."""
        sel = self.tv.selection()
        return caught(self.app).get(sel[0]) if len(sel) == 1 else None

    def picked(self):
        self.open_b.state(["!disabled"] if self.pick() is not None else ["disabled"])

    def open_pick(self):
        r = self.pick()
        if r is None:
            return False
        done = open_row(self.app, r, self.say)
        self.sync()
        from . import linkcatch_box
        linkcatch_box.refresh(self.app)
        return done


def open_window(app):
    """Overlay › Helpers' Open: the list, built once."""
    try:
        win = getattr(app, "_lc_win", None)
        if win is None or not win.w.winfo_exists():
            win = app._lc_win = LinkWindow(app)
        win.show()
        from .. import newchip
        newchip.used(W["name"])
        return win
    except Exception:
        buglog.caught()
        return None


# ---------------------------------------------------------------- the one prompt for players who had the app before
def _busy(app):
    """Something that goes first is open or still due: What's new, Setup or the error report question."""
    from ..config import APP_VERSION
    if SETTINGS.get("seen_version") != APP_VERSION:
        return True
    for name in ("_whatsnew", "feat_win", "er_ask_win"):
        win = getattr(app, name, None)
        try:
            if win is not None and win.winfo_exists():
                return True
        except tk.TclError:
            continue
    return False


def maybe_ask(app, tries=20):
    """At start-up, after What's new and Setup: one prompt, Turn on, Not now or Never ask again. Closed with no
    answer, it asks again at the next start."""
    if not LC.ask_due() or getattr(app, "_lc_asked_run", False):
        return None
    if _busy(app):
        if tries > 0:
            app.root.after(3000, lambda: maybe_ask(app, tries - 1))
        return None
    app._lc_asked_run = True
    from ..ui.askbox import ask

    def answer(how):
        LC.ask_answer(how)
        save_json("settings.json", SETTINGS)
        if how == "on":
            app.alerts_toggle(LC.KEY, True)
    return ask(app.root, W["ask"], [(W["ask_on"], lambda: answer("on")), (W["ask_later"], lambda: answer("later")),
                                    (W["ask_never"], lambda: answer("never"))], title=W["name"])
