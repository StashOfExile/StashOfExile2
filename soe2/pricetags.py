"""The one look of a price over an item in the game: a box round the item and its price at the foot, colored by what the
item is, as players know it from their loot filter. Owner, 25 Dec 2026: "switch the global styling for all of the price
highlighting for ritual, stash, inventory, everywhere, to draw a surrounding box around each item type that matches the
base neversink loot filter colors". The Ritual window, Scan stash, the inventory and Expedition's rewards use it.

The colors were taken by eye from a screenshot of his. No filter file is read or shipped.

Each item has a small window of its own, cut to the box and the price with a window region: nothing covers the item, and
no see-through color is needed (on some PCs that showed black over the whole game). Clicks go through to the game.
GGG ToS: windows over the game; nothing is sent to it."""
import sys
import tkinter as tk
from tkinter import font as tkfont

from . import buglog

# what: (fill, words, box)
LOOKS = {
    "top": ("#ffffff", "#c00000", "#ff2a2a"),           # Divine Orb, Mirror of Kalandra, a dear unique
    "chaos": ("#f2564a", "#140202", "#f2564a"),         # Chaos Orb
    "orange": ("#f49352", "#140a02", "#f49352"),        # Exalted Orb, Orb of Alchemy, Vaal Orb
    "common": ("#14100a", "#e0c48c", "#a88a55"),        # Orb of Transmutation, Orb of Augmentation
    "unique": ("#a8501a", "#ffffff", "#d9732e"),
    "unique_low": ("#1c1008", "#e08a4c", "#9a5426"),
    "tablet": ("#b400c4", "#ffffff", "#ee2cff"),
    "splinter": ("#5a1f78", "#f0d4ff", "#b04ae0"),
    "gem": ("#071a33", "#35d3e6", "#20b8cf"),
    "waystone": ("#101010", "#f0f0f0", "#dcdcdc"),
    "unsure": ("#1a1a1a", "#c4c4c4", "#7c7c7c"),        # seen, and not named for sure or without a price
}
NAMED = {"divine orb": "top", "mirror of kalandra": "top", "orb of annulment": "top", "chaos orb": "chaos",
         "exalted orb": "orange", "greater jeweller's orb": "orange", "orb of alchemy": "orange", "vaal orb": "orange",
         "orb of transmutation": "common", "orb of augmentation": "common", "lesser jeweller's orb": "common",
         "scroll of wisdom": "common"}
BOX = 2                                                  # the box's line, px


def look(name, each=None, unique=False, exalted=None):
    """Which look an item takes. each: one of it, in divines; exalted: an Exalted Orb in divines, for "worth more than"."""
    low = str(name or "").lower()
    if low in NAMED:
        return NAMED[low]
    ex = exalted or 1 / 300
    if unique:
        return "unsure" if each is None else "top" if each >= 1 else "unique" if each >= 5 * ex else "unique_low"
    if "splinter" in low:
        return "splinter"
    if low.startswith("uncut "):
        return "gem"
    if low.startswith("waystone"):
        return "waystone"
    if "tablet" in low:
        return "tablet"
    if each is None:
        return "unsure"
    return "top" if each >= .5 else "chaos" if each >= 5 * ex else "orange" if each >= ex else "common"


def _region(win, rects):
    """The window is only these rectangles; the rest of it isn't there."""
    if sys.platform != "win32":
        from . import linsys
        if not linsys.x_region(int(str(win.wm_frame()), 0), rects):
            raise OSError("no window region")
        return
    import ctypes
    g, u = ctypes.windll.gdi32, ctypes.windll.user32
    g.CreateRectRgn.restype = ctypes.c_void_p
    g.CombineRgn.argtypes = [ctypes.c_void_p] * 3 + [ctypes.c_int]
    g.DeleteObject.argtypes = [ctypes.c_void_p]
    u.SetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    u.GetParent.restype, u.GetParent.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    frame = u.GetParent(win.winfo_id())                  # (Tk makes a window's frame when it first shows)
    if not frame:
        raise OSError("no window frame")
    whole = g.CreateRectRgn(0, 0, 0, 0)
    for x0, y0, x1, y1 in rects:
        part = g.CreateRectRgn(int(x0), int(y0), int(x1), int(y1))
        g.CombineRgn(whole, whole, part, 2)
        g.DeleteObject(part)
    if not u.SetWindowRgn(frame, whole, True):      # (Windows owns the region from here)
        raise OSError("no window region")


def _open(t, x, y, w, h, parts):
    """Shows the window cut to its parts: first far off the screen, as its frame, which is what is cut, doesn't exist
    before; then in its place. -> False when it can't be cut."""
    t.geometry(f"{w}x{h}+-32000+-32000")
    t.deiconify()
    t.update_idletasks()
    try:
        _region(t, parts)
    except (OSError, AttributeError, ValueError, tk.TclError):
        return False
    t.geometry(f"+{x}+{y}")
    return True


def brief(text):
    """A price for a quad tab's small cell: 4.9c is 5c, 0.95ex is 1ex. None when it's as short already."""
    import re
    m = re.fullmatch(r"(\d+\.\d+)(\D*)", text)
    return f"{float(m.group(1)):.0f}{m.group(2)}" if m and float(m.group(1)) >= .5 else None


def chip_size(root, text, short, room, px, bold=False, smallest=8):
    """(the words that fit, their font, width, height): smaller type first, then the short form."""
    from .favours_page import tag_fit
    f = tkfont.Font(root=root, family="Segoe UI", size=-px, weight="bold" if bold else "normal")
    text, px = tag_fit(text, short, room - 6, px, f.measure, lambda n: f.configure(size=-n), smallest=smallest)
    return text, f, f.measure(text) + 6, f.metrics("linespace")


def tag(root, x, y, w, h, text, kind, short=None, px=12, best=False, through=True):
    """One item's box and price. x, y, w, h: the item on the screen. -> its window, shown."""
    fill, ink, line = LOOKS[kind]
    t = tk.Toplevel(root)
    t.withdraw()
    t.overrideredirect(True)
    try:
        t.attributes("-topmost", True)
    except tk.TclError:
        pass
    x, y, w, h = int(x), int(y), int(w), int(h)
    b = BOX + bool(best)
    text, font, cw, ch = chip_size(t, text, short, w - 2 * b, px, best)
    cw = min(w, cw + 2)
    x0, y0 = (w - cw) // 2, h - ch
    cv = tk.Canvas(t, width=w, height=h, bg=line, highlightthickness=0, bd=0)
    cv.pack()
    cv.create_rectangle(x0 + 1, y0 + 1, x0 + cw - 1, y0 + ch - 1, fill=fill, outline="")
    cv.create_text(x0 + cw // 2, y0 + ch // 2, text=text, fill=ink, font=font)
    t._tag_font, t.said, t.kind, t.at = font, text, kind, (x, y, w, h)
    if not _open(t, x, y, w, h, [(0, 0, w, b), (0, h - b, w, h), (0, 0, b, h), (w - b, 0, w, h), (x0, y0, x0 + cw, h)]):  # (never a window that covers the item: the price alone)
        cv.move("all", -x0, -y0)
        cv.configure(width=cw, height=ch)
        t.geometry(f"{cw}x{ch}+{x + x0}+{y + y0}")
    _show(t, through)
    return t


def _show(t, through=True):
    try:
        from .alerts_page import click_through, force_topmost, never_active
        from .overlaywin import linux_click_through
        if through:
            click_through(t)
        else:
            never_active(t)
        linux_click_through(t, through)
        force_topmost(t)
    except Exception:
        buglog.caught()


def row(root, x0, y0, x1, y1, text, kind, px=14, best=False):
    """A line of a list in the game (Expedition's rewards): a box round it and its price to the right. Screen pixels.
    -> (its window, the parts of the screen it covers), shown."""
    fill, ink, line = LOOKS[kind]
    t = tk.Toplevel(root)
    t.withdraw()
    t.overrideredirect(True)
    try:
        t.attributes("-topmost", True)
    except tk.TclError:
        pass
    text, font, cw, ch = chip_size(t, text, None, 10_000, px, best)
    cw, ch, b = cw + 6, ch + 4, BOX + bool(best)
    x0, y0, x1, y1 = int(x0) - 5, int(y0) - 4, int(x1) + 5, int(y1) + 4
    high = max(y1 - y0, ch)
    wide = x1 - x0 + 6 + cw
    top, chip = (high - (y1 - y0)) // 2, (high - ch) // 2
    cv = tk.Canvas(t, width=wide, height=high, bg=line, highlightthickness=0, bd=0)
    cv.pack()
    cx = x1 - x0 + 6
    cv.create_rectangle(cx + 1, chip + 1, wide - 1, chip + ch - 1, fill=fill, outline="")
    cv.create_text(cx + cw // 2, chip + ch // 2, text=text, fill=ink, font=font)
    t._tag_font, t.said, t.kind = font, text, kind
    left, up, w, h = x0, y0 - top, x1 - x0, y1 - y0
    parts = [(0, top, w, top + b), (0, top + h - b, w, top + h), (0, top, b, top + h), (w - b, top, w, top + h),
             (cx, chip, wide, chip + ch)]
    if not _open(t, left, up, wide, high, parts):
        parts = parts[-1:]
        cv.move("all", -cx, -chip)
        cv.configure(width=cw, height=ch)
        t.geometry(f"{cw}x{ch}+{left + cx}+{up + chip}")
    _show(t)
    t.rm_x = left                                        # (its place before it's drawn: the tips go beside it)
    return t, [(left + a, up + c, left + d, up + e) for a, c, d, e in parts]


def _on_click(t, fn):
    """A click on the box or the price is ours: fn runs. The game never gets that click, and keeps the keyboard."""
    for w in (t, *t.winfo_children()):
        w.bind("<Button>", lambda _e: (fn(), "break")[1])


CATCH = sys.platform == "win32"            # (Linux without a compositor would show it black: the price and the lines there)


def _catcher(root, area):
    """r238: a click anywhere over the game takes the prices off. A window over the whole game that can't be seen (1% there:
    Windows gives a window at 0% no clicks) takes that one click; no click is listened for anywhere else. The app's own
    windows over the game stay above it, so their buttons still work. -> [it], or [] when it can't be made."""
    t = tk.Toplevel(root)
    t.withdraw()
    t.overrideredirect(True)
    try:
        t.attributes("-topmost", True)
        t.attributes("-alpha", .01)
        x, y, w, h = (int(v) for v in area)
        t.geometry(f"{w}x{h}+{x}+{y}")
        t.deiconify()
        t.update_idletasks()
        _show(t, False)
        _above(root, t)
        return [t]
    except tk.TclError:
        buglog.caught()
    t.destroy()
    return []


def _above(root, under):
    """Every window of the app that is kept on top goes above this one again, in the order they were."""
    from .alerts_page import force_topmost
    for name in root.tk.splitlist(root.tk.call("wm", "stackorder", str(root))):
        win = root.nametowidget(name)
        if win is not under and win.attributes("-topmost"):
            force_topmost(win)


def sheet(root, x, y, w, h, tags, px=18, click=None, area=None):
    """Many boxes and prices in one window over a stash tab (one window per item would be 150 of them).
    tags: [(x, y, w, h, text, kind)] inside it. click: what a click on one of them does, else clicks go through to the
    game. area: (x, y, w, h) where a click does it too (Windows). -> [its window], or without window regions one small window a price."""
    under = _catcher(root, area) if click and area and CATCH else []
    t = tk.Toplevel(root)
    t.withdraw()
    t.overrideredirect(True)
    try:
        t.attributes("-topmost", True)
    except tk.TclError:
        pass
    cv = tk.Canvas(t, width=w, height=h, bg="#000000", highlightthickness=0, bd=0)
    cv.pack()
    cut, fonts = [], []
    for a, b, c, d, text, kind in tags:
        fill, ink, line = LOOKS[kind]
        words, font, cw, ch = chip_size(t, text, brief(text), c + 4, px, True, max(8, px * 7 // 9))   # A157: "too
        cw = min(c, cw)                                       # hard to read, text too small": bold, never under 14 px
        ch = font.metrics("ascent") + 2                       # at 1440p. No room is left for a g or a y: digits
        a0, b0 = a + (c - cw) // 2, b + d - ch
        cv.create_rectangle(a, b, a + c, b + d, fill=line, outline="")
        cv.create_rectangle(a0 + 1, b0 + 1, a0 + cw - 1, b0 + ch - 1, fill=fill, outline="")
        cv.create_text(a0 + cw // 2, b0 + ch // 2, text=words, fill=ink, font=font)
        fonts.append(font)
        cut += [(a, b, a + c, b + 1), (a, b + d - 1, a + c, b + d), (a, b, a + 1, b + d), (a + c - 1, b, a + c, b + d),
                (a0, b0, a0 + cw, b0 + ch)]
    t._tag_font = fonts
    if not _open(t, int(x), int(y), int(w), int(h), cut):       # (never a black window over the stash)
        t.destroy()
        wins = [tag(root, x + a, y + b, c, d, text, kind, None, px, through=not click) for a, b, c, d, text, kind in tags]
    else:
        _show(t, not click)
        wins = [t]
    wins += under
    for w in wins if click else ():
        _on_click(w, click)
    return wins


def exalted():
    """An Exalted Orb in divines, by the prices held now, or None."""
    from .wealth import WPRICES
    try:
        return WPRICES.named("Exalted Orb")
    except Exception:
        return None
