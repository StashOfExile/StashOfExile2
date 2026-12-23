"""Link Catcher, BETA: the small box on the Overlay that lists the links caught from game chat, newest first.

Built hidden once. It shows by itself one time ever, on the first new link after Link Catcher is turned on (owner, 23
Dec 2026); the setting box_seen remembers that. After that only the Link Catcher button on the Overlay bar shows or
hides it, and links are caught either way. Each row is a link's site, then its safety mark and word; a click on
a row opens it the same way the window's Open does. No safety marks or checks: each row shows its whole link. The × hides the box. It drags like the other boxes over the game and remembers its
spot for each screen size. It shows only while Link Catcher and the Overlay are on and the game is in front.

GGG ToS: a click is the player's own action on the app's own window; nothing is read from or sent to the game."""
import tkinter as tk

from .. import buglog
from ..config import SETTINGS, save_json
from ..core import linkcatch as LC

W = LC.WORDS
CLICK_SLOP = 4                       # a press that moves farther than this is a drag of the box, not a click


def _overlay_on(app):
    f = getattr(app, "ov_enabled", None)
    if callable(f):
        return bool(f())
    from .. import features as FEAT
    return bool(FEAT.on("overlay"))


def allowed(app):
    """The box may show: Link Catcher and the Overlay are on. The game in front is the window's own check."""
    try:
        return LC.active() and _overlay_on(app)
    except Exception:
        buglog.caught()
        return False


# ---------------------------------------------------------------- its spot, one for each screen size
def _screen(win):
    """The size of the monitor the box sits on, "2560x1440", or the main screen's."""
    try:
        from ..ovplace import monitor
        x, y, w, h = win._geo()
        left, top, right, bottom = monitor(win, x + w // 2, y + h // 2)
        return f"{right - left}x{bottom - top}"
    except Exception:
        buglog.caught()
        from ..ui.grip import screen_key
        return screen_key(win)


def _game_screen(root):
    try:
        from ..gamemon import monitor
        left, top, right, bottom = monitor(root, full=True)
        return f"{right - left}x{bottom - top}"
    except Exception:
        buglog.caught()
        from ..ui.grip import screen_key
        return screen_key(root)


def spot(app):
    """-> (x, y): where it was left on this screen size, else the right side of the game, near the top."""
    xy = (LC.cfg().get("box_xy") or {}).get(_game_screen(app.root))
    if isinstance(xy, (list, tuple)) and len(xy) == 2:
        return int(xy[0]), int(xy[1])
    from ..alerts_page import game_rect
    r = game_rect() or (0, 0, app.root.winfo_screenwidth(), app.root.winfo_screenheight())
    return r[0] + int(r[2] * 0.72), r[1] + int(r[3] * 0.12)


def _moved(win, x, y):
    c = LC.cfg()
    spots = c.get("box_xy")
    if not isinstance(spots, dict):
        spots = c["box_xy"] = {}
    spots[_screen(win)] = [int(x), int(y)]
    save_json("settings.json", SETTINGS)


# ---------------------------------------------------------------- the box
class LinkBox:
    """Five row slots made once; a new link changes their words in place, so nothing is built again."""

    def __init__(self, app):
        from ..overlaywin import OverlayWindow, body_font, pal

        class _Win(OverlayWindow):
            def sync(self, ok):                                   # the Overlay's game-in-front watch, plus our switch
                super().sync(ok and allowed(app))

        self.app, self.P = app, pal()
        P, bg = self.P, self.P["bg"]
        px = getattr(app, "ov_px", lambda n: n)
        fs = getattr(app, "ov_font", lambda n: n)
        tc = getattr(app, "tracker_cfg", None)
        x, y = spot(app)
        self.w = w = _Win(app.root, W["name"], "↗", (x, y, None, None), palette=P,
                          locked=bool(tc().get("mlocked")) if callable(tc) else True,
                          on_lock=getattr(app, "overlay_lock", None), on_close=self.close,
                          on_moved=lambda x, y, _w, _h: _moved(self.w, x, y), follow_game=True, no_activate=True,
                          resizable=False)
        w.withdraw()
        w.wanted = False
        font = body_font(P)
        self.body = body = tk.Frame(w.body, bg=bg, padx=px(10), pady=px(6))
        body.pack(fill="both", expand=True)
        self.slots = []
        for i in range(LC.BOX_MAX):
            fr = tk.Frame(body, bg=bg, cursor="hand2")
            site = tk.Label(fr, text="", bg=bg, fg=P.get("accent") or P["head"], anchor="w", cursor="hand2",
                            font=(font, fs(10), "bold"))
            site.pack(fill="x")
            mark = tk.Label(fr, text="", bg=bg, fg=P["text"], anchor="w", cursor="hand2", font=(font, fs(9)))
            mark.pack(fill="x")
            slot = {"frame": fr, "site": site, "mark": mark, "id": None}
            for wd in (fr, site, mark):
                wd.bind("<ButtonPress-1>", lambda e, s=slot: self._press(s, e), add="+")
                wd.bind("<ButtonRelease-1>", lambda e, s=slot: self._release(s, e), add="+")
            self.slots.append(slot)
        self.note = tk.Label(body, text="", bg=bg, fg=P.get("muted") or P["text"], anchor="w", justify="left",
                             font=(font, fs(9)))
        self._down = None
        self.sync()

    # ---- what it shows
    def sync(self):
        """The newest rows into the slots, in place: only words and colors change; empty slots are put away.
        With no links caught yet, the note line says so."""
        try:
            rows = LC.box_rows(_caught(self.app).rows)
            if not rows:
                self.say(W["empty"])
            elif self.note.cget("text") == W["empty"]:
                self.say("")
            for i, slot in enumerate(self.slots):
                r = rows[i] if i < len(rows) else None
                fr = slot["frame"]
                if r is None:
                    slot["id"] = None
                    if fr.winfo_manager():
                        fr.pack_forget()
                    continue
                slot["id"] = r["id"]
                site, mark, col = r["site"] + " ↗", r["url"], self.P.get("muted") or self.P["text"]
                if slot["site"].cget("text") != site:
                    slot["site"].config(text=site)
                if slot["mark"].cget("text") != mark or slot["mark"].cget("fg") != col:
                    slot["mark"].config(text=mark, fg=col)
                if not fr.winfo_manager():                       # filled slots are always the top ones, in order
                    if self.note.winfo_manager():
                        fr.pack(fill="x", pady=(0, 4), before=self.note)
                    else:
                        fr.pack(fill="x", pady=(0, 4))
        except tk.TclError:
            buglog.caught()

    def say(self, text):
        try:
            if self.note.cget("text") != text:
                self.note.config(text=text)
            if text and not self.note.winfo_manager():
                self.note.pack(fill="x", pady=(2, 0))
            elif not text and self.note.winfo_manager():
                self.note.pack_forget()
        except tk.TclError:
            buglog.caught()

    def shown(self):
        try:
            return bool(self.w.wanted) and self.w.winfo_exists()
        except tk.TclError:
            return False

    def show(self):
        if allowed(self.app):
            self.w.show()
        _mark(self.app)

    def close(self):
        """The × or the button on the Overlay bar: hidden until the next click on that button.
        The links stay in the list."""
        self.w.hide()
        _mark(self.app)

    # ---- a click on a row
    def _press(self, slot, e):
        self._down = (slot["id"], e.x_root, e.y_root)

    def _release(self, slot, e):
        down, self._down = self._down, None
        if down is None or down[0] != slot["id"] or slot["id"] is None:
            return False
        if abs(e.x_root - down[1]) > CLICK_SLOP or abs(e.y_root - down[2]) > CLICK_SLOP:
            return False                                          # the box was dragged
        return self.open_slot(slot)

    def open_slot(self, slot):
        from .linkcatch_win import open_row
        r = _caught(self.app).get(slot["id"]) if slot["id"] else None
        if r is None:
            return False
        done = open_row(self.app, r, self.say)
        self.sync()
        return done


def _mark(app):
    """The Link Catcher button on the Overlay bar shows whether the box is up: its icon's color, in place."""
    if getattr(app, "mg_win", None) is None or not hasattr(app, "merged_tool_mark"):
        return
    try:
        app.merged_tool_mark("linkcatch")
    except Exception:
        buglog.caught()


def _caught(app):
    from .linkcatch_win import caught
    return caught(app)


def box(app):
    """The one box, built hidden the first time."""
    b = getattr(app, "_lc_box", None)
    try:
        if b is not None and b.w.winfo_exists():
            return b
    except tk.TclError:
        buglog.caught()
    b = app._lc_box = LinkBox(app)
    return b


def new_links(app):
    """New links came: the rows go in place. The box shows by itself for the very first one only, and only when Link
    Catcher and the Overlay are on."""
    if not allowed(app) or (LC.cfg().get("box_seen") and not is_shown(app)):
        b = getattr(app, "_lc_box", None)
        if b is not None:
            b.sync()
        return None
    b = box(app)
    b.say("")
    b.sync()
    b.show()
    if not LC.cfg().get("box_seen"):
        LC.cfg()["box_seen"] = True
        save_json("settings.json", SETTINGS)
    return b


def is_shown(app):
    """The box is up: the bar button's lit state."""
    b = getattr(app, "_lc_box", None)
    return b is not None and b.shown()


def toggle(app):
    """The Link Catcher button on the Overlay bar: shows the box with the caught links, or hides it. -> shown now."""
    try:
        if is_shown(app):
            app._lc_box.close()
            return False
        if not allowed(app):
            return False
        b = box(app)
        b.sync()
        b.show()
        return b.shown()
    except Exception:
        buglog.caught()
        return False


def refresh(app):
    b = getattr(app, "_lc_box", None)
    if b is not None:
        b.sync()


def hide(app):
    b = getattr(app, "_lc_box", None)
    if b is not None:
        b.close()
