"""2.130.0 Helper alerts as one alert card (feedback: a more elegant solution than giant bold flashing letters): a
small card over the game in the overlay's Style - a colored edge, a mark (! or
✓) and a word, a line of detail, a click anywhere to close it early (2.138.2: was ×) and a thin line counting down its time. No flashing: it fades in
once. Where it shows (Top center - the default since 2.137.1 -, Center, Above the bar, Top right) and its size (Small, Medium, Large) are settings
(Settings › Overlay › Alerts show). Every helper's alert and the break reminders use it.
2.131.4: alerts that come together share one card - a row each, most urgent on top, one countdown."""
import re
import tkinter as tk

from . import buglog
from .config import SETTINGS

WHERE = {"top": "Top center", "center": "Center", "bar": "Above the bar", "topright": "Top right"}
SIZES = {"small": ("Small", 0.8), "medium": ("Medium", 1.0), "large": ("Large", 1.3)}
# 2.137.1 (feedback: the notification sat where it put the player at risk - move it elsewhere):
# Top center by default - Center sat on your character (settings that had Center move once: migrations)
DEFAULTS = {"where": "top", "size": "medium"}
# the fade in, one step every 35 ms; 3.4.1 owner (r120): it ends partly see-through
FADE = (0.2, 0.4, 0.6, 0.75, 0.85)
# 3.4.1 owner (r120: "it sits in the middle of my screen"): Top center is the top edge of the game, in the middle
TOP_GAP = 0.03
# Owner, 19 Dec 2026: the read mark is "supposed to be a tiny transparent box". Alone on the card, the Read Key's row
# is drawn small on Linux, where it showed large: a smaller title, less padding. COMPACT_K shrinks it against a normal
# alert. Owner, r211: on Windows it was too small, so Windows keeps the normal alert size.
COMPACT_TAG = "Read Key"
COMPACT_K = 0.62


def compact_here():
    """True where the read mark is drawn small: everywhere but Windows."""
    import sys
    return sys.platform != "win32"


def cfg():
    c = SETTINGS.setdefault("alert_card", {})
    for k, v in DEFAULTS.items():
        c.setdefault(k, v)
    if c["where"] not in WHERE:
        c["where"] = DEFAULTS["where"]
    if c["size"] not in SIZES:
        c["size"] = DEFAULTS["size"]
    return c


def no_focus(win):
    """Windows: the card never takes the keyboard from the game (a click on it is still its own)."""
    import sys
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from .alerts_page import _hwnd
        u = ctypes.windll.user32
        u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        h = _hwnd(win)
        u.SetWindowLongW(h, -20, u.GetWindowLongW(h, -20) | 0x80 | 0x08000000)    # tool window, no activate
    except Exception:
        buglog.caught()


CLICK_TIP = "Click to close"           # (the words a card that closes on a click may show)


def click_to_close(win, act):
    """Owner: make this universal for anything drawn on screen like that - a card or panel over the game that only
    shows something closes on a click anywhere on it, as the alert card does (2.138.2). The click is the card's (it
    doesn't reach the game); clicks beside it go to the game as before; it never takes the keyboard (no_focus); Esc
    in the game still clears it (readmark.ev_look_clear). Not for overlays with their own controls. -> win."""
    done = []

    def close(_e=None):
        if done:
            return None
        done.append(1)
        try:
            act()
        except Exception:
            buglog.caught()
        return "break"

    def hand(w):
        try:
            w.configure(cursor="hand2")
        except tk.TclError:
            pass
        for ch in w.winfo_children():
            hand(ch)
    hand(win)
    win.bind("<Button-1>", close)                # (a Toplevel's binding: every part of it, once)
    win.click_closes = True                      # (tests, tools/smoke_pages)
    no_focus(win)
    return win


# r74 owner: the Map Boss card colors each damage type and resist - the game's own colors for them - and keeps the
# word, so the color is never the only sign
ELEMENT_COL = {"Fire": "#ff6a3d", "Cold": "#5fb4ff", "Lightning": "#ffd84a", "Chaos": "#c77dff",
               "Physical": "#d8c3a0"}
_ELEMENT_RX = re.compile(r"\b(" + "|".join(ELEMENT_COL) + r")\b", re.I)


def spans(line):
    """'Fire 40% · Cold 20%' -> [('Fire', color), (' 40% · ', None), ('Cold', color), (' 20%', None)]."""
    out, at = [], 0
    for m in _ELEMENT_RX.finditer(line):
        if m.start() > at:
            out.append((line[at:m.start()], None))
        out.append((m.group(0), ELEMENT_COL[m.group(0).capitalize()]))
        at = m.end()
    if at < len(line):
        out.append((line[at:], None))
    return out


def place(where, game, w, h):
    """Where the card goes over the game (x, y of its top-left)."""
    gx, gy, gw, gh = game
    if where == "bar":                                  # just above the overlay's bar, on the XP bar
        return gx + (gw - w) // 2, gy + int(gh * 0.86) - h
    if where == "top":
        return gx + (gw - w) // 2, gy + int(gh * TOP_GAP)
    if where == "topright":                             # left of the minimap
        return gx + int(gw * 0.80) - w, gy + int(gh * 0.07)
    return gx + (gw - w) // 2, gy + int(gh * 0.40) - h // 2


class _Text:
    """A row's title / detail / × as the card shows it (cget / config like a Label; config redraws the card)."""

    def __init__(self, row, text):
        self.row, self.text = row, text

    def cget(self, key):
        return self.text if key == "text" else ""

    def config(self, **kw):
        if "text" in kw:
            self.text = kw["text"]
            self.row.card.render()
    configure = config


class Row:
    """2.131.4 one alert in the card -> what show() gives back. Reads like the card's window (winfo_x, attributes...)
    so a caller can keep it as "the alert"; destroy() takes this one away quietly, card_close() as its × does."""

    def __init__(self, card, title, sub, color, mark, secs, tag, rank, on_close, vital=False, elements=False):
        self.card, self.color, self.mark, self.secs, self.tag, self.rank = card, color, mark, secs, tag, rank
        self.vital, self.elements = vital, elements
        self.on_close = on_close
        self.card_title = _Text(self, title)
        self.card_sub = _Text(self, sub) if sub else None

    def __getattr__(self, name):                     # the rest is the card's window
        return getattr(self.__dict__["card"].win, name)

    def winfo_exists(self):
        return self in self.card.rows and self.card.alive()

    def destroy(self):
        self.card.drop(self, quiet=True)

    def card_close(self, _e=None):
        self.card.drop(self)


class Card:
    """2.131.4 (feedback: three cards back to back annoy players): one card for every alert that's up.
    An alert that comes while it shows joins it as a row - most urgent on top, one countdown (it starts again), × on a
    row closes that one, × at the top closes them all. One alone looks just as before."""

    def __init__(self, root):
        self.root, self.rows, self.win, self.game = root, [], None, None
        self.left = self.total = 0
        self.spot = None                                    # x, y, w, h: where render last put it
        self.job = None

    def alive(self):
        try:
            return self.win is not None and bool(self.win.winfo_exists())
        except tk.TclError:
            return False

    def add(self, row, game):
        self.rows.append(row)
        self.rows.sort(key=lambda r: r.rank)              # (stable: same rank keeps the order they came)
        self.game = game
        self.left = self.total = max(self.left, int(row.secs * 1000), 1)
        new = not self.alive()
        if new:
            self.make()
        self.render()
        if new:
            self.win.after(35, self.fade)
            self.tick()

    def make(self):
        win = self.win = tk.Toplevel(self.root)
        win.withdraw()
        win.bind("<Unmap>", self._unmapped, add="+")
        win.overrideredirect(True)
        try:
            win.attributes("-topmost", True)
            win.attributes("-alpha", FADE[0])
        except tk.TclError:
            pass

    def _unmapped(self, e):
        """Withdrawn or hidden: its saved spot is forgotten, so other cards stop keeping out of it."""
        if e.widget is self.win and self.spot is not None:
            self.spot = None
            changed(self.root)

    def fade(self, i=1):
        if i < len(FADE) and self.alive():
            try:
                self.win.attributes("-alpha", FADE[i])
            except tk.TclError:
                return
            self.win.after(35, lambda: self.fade(i + 1))

    def drop(self, row, quiet=False):
        if row not in self.rows:
            return
        self.rows.remove(row)
        if not self.rows:
            self.end()
        else:
            self.render()
        if not quiet and row.on_close:
            try:
                row.on_close()
            except Exception:
                buglog.caught()

    def close_all(self, _e=None):
        for r in list(self.rows):
            self.drop(r)

    def end(self):
        self.rows = []
        w, self.win, self.left, self.spot = self.win, None, 0, None
        try:
            if w is not None and w.winfo_exists():
                w.destroy()
        except tk.TclError:
            pass
        changed(self.root)

    def tick(self):
        if not self.alive() or not self.rows:
            return
        if self.left <= 0:
            return self.close_all()
        try:
            bw = self.bar.winfo_width()
            x1, col = int(bw * self.left / max(1, self.total)), self.rows[0].color
            if getattr(self, "_bar_item", None) is not None and self._bar_item[0] is self.bar:
                item = self._bar_item[1]                    # UI rule 22: the countdown bar moves, it is not redrawn
                self.bar.coords(item, 0, 0, x1, 2)
                self.bar.itemconfigure(item, fill=col)
            else:
                self.bar.delete("all")
                self._bar_item = (self.bar, self.bar.create_rectangle(0, 0, x1, 2, fill=col, outline=""))
        except tk.TclError:
            return
        self.left -= 100
        self.win.after(100, self.tick)

    def render(self):
        """(Re)draw the card from its rows."""
        if not self.alive() or not self.rows:
            return
        from .overlaywin import pal
        P = pal()
        c = cfg()
        k = SIZES[c["size"]][1]
        game = self.game or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        ui = max(0.6, game[3] / 1440.0) * k
        BG, TXT, MUT = P.get("bg", "#15111c"), P.get("big") or P.get("text", "#ece6f5"), P.get("muted", "#b3a9c6")
        LINE = P.get("rim") or P.get("line", "#3a3048")
        try:                                                # 2.132.0 (feedback: vital alert text should be red
            from .style import C as _C                      # on each vital alert card): a vital alert's words
            RED = P.get("bad") or _C.get("red") or "#ff6b5e"
        except Exception:
            RED = "#ff6b5e"
        # the style's fonts: its display font for the titles, its body font for the small text
        hfont, font = P.get("hfont") or "Segoe UI", P.get("body") or P.get("font") or "Segoe UI"
        win = self.win
        for ch in win.winfo_children():
            ch.destroy()
        top = self.rows[0]
        many = len(self.rows) > 1
        compact = not many and top.tag == COMPACT_TAG and compact_here()
        if compact:
            ui *= COMPACT_K
        # the style's own frame round the card (its edge, width and inner line), as the overlay's windows have
        from .overlaywin import skin_inner
        try:
            win.configure(bg=P.get("leather") or LINE, highlightthickness=1, highlightbackground=P.get("edge") or LINE)
        except tk.TclError:
            pass
        host = skin_inner(win, P, True, max(1, int(P.get("border") or 0)), BG)
        box = tk.Frame(host, bg=BG)
        box.pack(fill="both", expand=True)
        tk.Frame(box, bg=top.color, width=max(3, int(4 * ui))).pack(side="left", fill="y")
        body = tk.Frame(box, bg=BG, padx=int((8 if compact else 12) * ui), pady=int((5 if compact else 9) * ui))
        body.pack(side="left", fill="both", expand=True)

        def xbutton(parent, tip, act, size=16):
            """2.138.2 (feedback: click anywhere on the card to dismiss it instead of an X): no × any more - a
            click anywhere on the part closes it (a row: that alert; the card's top line: all of them)."""
            return clickable(parent, act)

        def clickable(w, act):
            w.config(cursor="hand2")
            w.bind("<Button-1>", act)
            for ch in w.winfo_children():
                clickable(ch, act)
            return w
        if many:
            head = tk.Frame(body, bg=BG)
            head.pack(fill="x", pady=(0, int(4 * ui)))
            self.head = tk.Label(head, text=f"{len(self.rows)} alerts", bg=BG, fg=TXT,
                                 font=(hfont, -int(19 * ui), "bold"), anchor="w")
            self.head.pack(side="left")
            tk.Label(head, text="click to close", bg=BG, fg=MUT, font=(font, -int(11 * ui))).pack(side="right")
            clickable(head, self.close_all)
        else:
            self.head = None
        shown = self.rows[:MAX_ROWS]
        for i, r in enumerate(shown):
            if many:
                tk.Frame(body, bg=LINE, height=1).pack(fill="x")
            row = tk.Frame(body, bg=BG)
            row.pack(fill="x", pady=(int(6 * ui), int(6 * ui)) if many else 0)
            tk.Label(row, text=r.mark, bg=r.color, fg="#120c0c", font=(font, -int(15 * ui), "bold"),
                     width=2).pack(side="left", padx=(0, int(10 * ui)))
            r.box = row
            if many and r.tag:
                # 3.0.6 (owner: [Map Profit] and [Read Key] looked like clickable buttons): which helper it's from -
                # plain words, no box (a box reads as a button)
                tk.Label(row, text=r.tag, bg=BG, fg=MUT, font=(font, -int(11 * ui), "italic"),
                         padx=0).pack(side="right", anchor="n")
            txt = tk.Frame(row, bg=BG)
            txt.pack(side="left", fill="x", expand=True)
            tk.Label(txt, text=r.card_title.text, bg=BG, fg=RED if r.vital else TXT, anchor="w", justify="left",
                     font=(hfont, -int((16 if many else 19) * ui), "bold")).pack(fill="x")
            sub_font = (font, -int((12 if many else 14) * ui))
            if r.card_sub is not None and getattr(r, "elements", False):
                for line in r.card_sub.text.split("\n"):
                    lf = tk.Frame(txt, bg=BG)
                    lf.pack(fill="x")
                    for part, col in spans(line) or [("", None)]:
                        tk.Label(lf, text=part, bg=BG, fg=col or MUT, padx=0, bd=0,
                                 font=sub_font + (("bold",) if col else ())).pack(side="left")
            elif r.card_sub is not None:
                tk.Label(txt, text=r.card_sub.text, bg=BG, fg=MUT, anchor="w", justify="left",
                         font=sub_font).pack(fill="x")
            clickable(row, r.card_close)
        more = len(self.rows) - len(shown)
        if more:
            tk.Label(body, text=f"+{more} more - close one to see it", bg=BG, fg=MUT, anchor="w",
                     font=(font, -int(12 * ui))).pack(fill="x", pady=(int(2 * ui), 0))
        # a Canvas asks for about 10 cm by default: the small read mark's countdown asks for no width of its own
        self.bar = tk.Canvas(body, height=2, bg=BG, highlightthickness=0, **({"width": 1} if compact else {}))
        self.bar.pack(fill="x", pady=(int((4 if compact else 8) * ui), 0))
        if not many:                                        # one alert: the whole card closes it
            clickable(box, top.card_close)
        else:                                               # the edges and the countdown close them all
            for w in (box, body, self.bar):
                w.config(cursor="hand2")
                w.bind("<Button-1>", self.close_all)
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        px, py = place(c["where"], game, w, h)
        win.geometry(f"{w}x{h}+{int(px)}+{int(py)}")
        self.spot = (int(px), int(py), w, h)
        win.deiconify()
        try:
            from .alerts_page import force_topmost
            force_topmost(win)
            no_focus(win)
        except Exception:
            buglog.caught()
        changed(self.root)


MAX_ROWS = 4
_CARDS = {}


def taken(root):
    """r74 owner: where the alert card is over the game now -> (x, y, w, h), or None. Other cards (the map rank
    card) keep out of it."""
    c = _CARDS.get(str(root))
    try:
        if c is not None and c.alive() and c.rows and getattr(c, "spot", None):   # where render put it, even
            return c.spot                                                         # before Tk has drawn it
        if c is not None and c.alive() and c.rows and c.win.winfo_ismapped():
            return c.win.winfo_rootx(), c.win.winfo_rooty(), c.win.winfo_width(), c.win.winfo_height()
    except (tk.TclError, AttributeError):
        pass
    return None


def below(spot, x, y, w, gap=8):
    """y for a card at (x, y, width w) that doesn't cover `spot` (the alert card): under it when they'd meet."""
    if not spot:
        return y
    sx, sy, sw, sh = spot
    if x < sx + sw and sx < x + w and y < sy + sh + gap:
        return sy + sh + gap
    return y


def below_all(spots, x, y, w, gap=8):
    """y for a card at (x, y, width w) under every spot it would meet: the alert card, trade whisper cards."""
    spots = [sp for sp in spots if sp]
    for _ in range(len(spots) + 1):                     # moving under one can meet another lower down
        ny = y
        for sp in spots:
            ny = below(sp, x, ny, w, gap)
        if ny == y:
            return y
        y = ny
    return y


_LISTEN = {}


def on_change(root, fn):
    """fn() runs each time the alert card shows, changes size or goes: the map rank card keeps out of its way."""
    fns = _LISTEN.setdefault(str(root), [])
    if fn not in fns:
        fns.append(fn)


def changed(root):
    for fn in list(_LISTEN.get(str(root), ())):
        try:
            fn()
        except Exception:
            buglog.caught()


def card(root):
    """The one alert card of this app."""
    c = _CARDS.get(str(root))
    if c is None or c.root is not root:
        c = _CARDS[str(root)] = Card(root)
    return c


def show(root, title, sub="", color="#ffb347", mark="!", secs=8, game=None, on_close=None, tag="", rank=5, vital=False,
         elements=False):
    """An alert -> its Row (reads like the card's window). Joins the card when one is up. game: (x, y, w, h) of the
    game (None: the screen). tag: the helper's name, shown on its row when there are more than one. rank: lower is
    more urgent (it goes higher). vital: something to do before it's too late (Hiveblood, End Delirium)
    - its words are red."""
    if game is None:
        game = (0, 0, root.winfo_screenwidth(), root.winfo_screenheight())
    cd = card(root)
    row = Row(cd, title, sub, color, mark, secs, tag, rank, on_close, vital, elements)
    cd.add(row, game)
    return row
