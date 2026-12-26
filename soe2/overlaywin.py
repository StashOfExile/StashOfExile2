"""One look for every small window shown over the game (2.0 beta 13): Notes, the Session timer, and anything added
later. Same frame as the app's own windows: a thin title bar (utility colors), a 1px border, resize edges and a
lock button. Callers put their content in .body and get told when the window was moved or resized.

    w = OverlayWindow(root, "Notes", "📌", (x, y, w, h), opacity=215, locked=False,
                      on_close=..., on_lock=lambda locked: ..., on_moved=lambda x, y, w, h: ...)
    tk.Text(w.body, ...).pack(fill="both", expand=True)
"""
import sys
import time
import weakref
import tkinter as tk

from . import gearicon
from . import buglog
from .style import C, Tooltip
from .shell import GradientBar, UTIL_TITLE, TITLE_ON, BORDER_OFF

BAR_H = 22
EDGE = 4
NOACTIVATE = 0x08000000            # WS_EX_NOACTIVATE: a click never hands the window the keyboard
WS_EX_COMPOSITED = 0x02000000
WM_SETREDRAW = 0x000B               # r217: no drawing while a resize step lays out
RDW_ALL_NOW = 0x0001 | 0x0004 | 0x0080 | 0x0100 | 0x0400   # invalidate, erase, all children, update now, frame
# r217 owner, live resize: mode -> (ms between steps, freeze drawing during a step). r218: he picked sync30
RESIZE_MODES = {"sync": (0, False), "freeze": (0, True), "freeze30": (33, True), "sync30": (33, False)}      # r214: Windows paints a window and its parts double-buffered, all in one step
OUTLINE = "#5b77ad"              # the same 1px outline as the app's windows
BODY_BG = "#0d1424"

# ---- 2.43.0 / 2.47.0: the look of the windows over the game (Overlays › Appearance). Four PoE2-style skins from the
# 2.43.0 mockups - C, Runeshape parchment, became the default, with all four to choose from - plus the
# Classic dark look of 2.42.
#   parchment  the Expedition remnant's reward book: grungy parchment (made by texture(), no image file) in a dark
#              leather binding, ink text, serif title, diamond icons
#   relic      item / relic tooltips: near-black glass, a gold title band, a thin bronze rule
#   carved     Inventory / Currency Exchange: stone panel, double bronze frame, a raised title plate
#   hud        the area info top right: almost no box, a dark band between two gold hairlines, game-orange text
#   codex      2.55.0 (from the mockups): obsidian panel, bronze corner marks, small caps headings, clean
#              numbers - modern and clean but PoE
#   minimal    2.55.0: just the basics - time, map time and the four switches, no title bar
LOOKS = {"parchment": "Runeshape parchment (default)", "codex": "Codex", "minimal": "Minimal",
         "relic": "Relic tooltip", "carved": "Carved frame", "hud": "Quiet HUD", "classic": "Classic dark"}
LOOK = ["parchment"]
SERIF = "Palatino Linotype"
_P = {"halo": "#000000", "title_size": 10, "align": "w", "texture": False, "on_icon": "\u25c6", "off_icon": "\u25c7", "rules": False,
      "plate": False, "frame2": None, "cell_bg": None, "cell_line": None, "caps": False, "corners": None,
      "minimal": False, "hfont": None, "on_bg": None, "on_line": None}
PALETTES = {
    "parchment": dict(_P, leather="#2a1f16", edge="#000000", border=5, bg="#d8c49a", band="#d8c49a", head="#4a3520",
                      text="#2e2216", muted="#5d4630", line="#a88a5c", on="#1f8a1c", off="#c0261b", warn="#a86a00",
                      field="#e6d6b0", big="#2e2216", font=SERIF, texture=True, cell_bg="#ead9b2", cell_line="#a88a5c",
                      halo="#e6d6b2"),
    "codex": dict(_P, leather="#3b3126", edge="#000000", border=1, bg="#151311", band="#1a1714", head="#c9a96a",
                  text="#efe6d2", muted="#a3957e", line="#2a231b", on="#6fcf6a", off="#e0705f", warn="#e0a352",
                  field="#110f0d", big="#efe6d2", font="Segoe UI", hfont=SERIF, title_size=9, caps=True,
                  corners="#c9a96a", cell_bg="#1a1714", cell_line="#2f281f", on_bg="#18200f", on_line="#3d5a32"),
    "minimal": dict(_P, leather="#3b3126", edge="#000000", border=1, bg="#110f0d", band="#110f0d", head="#a3957e",
                    text="#efe6d2", muted="#a3957e", line="#2a231b", on="#6fcf6a", off="#e0705f", warn="#e0a352",
                    field="#110f0d", big="#efe6d2", font="Segoe UI", title_size=8, caps=True, minimal=True,
                    cell_bg="#110f0d", cell_line="#110f0d"),
    "relic": dict(_P, leather="#6e5b3a", edge="#000000", border=1, bg="#0c0a08", band="#17130e", head="#e6d39f",
                  text="#e9e2cf", muted="#a89a7c", line="#6e5b3a", on="#62c45a", off="#d24b3a", warn="#e0a352",
                  field="#14110d", big="#f2e6c4", font=SERIF, align="center", cell_bg="#0c0a08", cell_line="#2c251b"),
    "carved": dict(_P, leather="#8a7046", edge="#000000", border=2, bg="#1a1714", band="#1a1714", head="#f0dca4",
                   text="#e9e2cf", muted="#a89a7c", line="#4d3f2a", on="#62c45a", off="#d24b3a", warn="#e0a352",
                   field="#12100d", big="#f2e6c4", font=SERIF, align="center", plate=True, frame2="#4d3f2a",
                   cell_bg="#12100d", cell_line="#4f6a3a"),
    "hud": dict(_P, leather="#000000", edge="#000000", border=0, bg="#0a0907", band="#0a0907", head="#e0a352",
                text="#f3e3bd", muted="#d9c79e", line="#7a5a2e", on="#6fd36a", off="#e5604c", warn="#e0a352",
                field="#0a0907", big="#f3e3bd", font=SERIF, rules=True, on_icon="\u2713", off_icon="\u2715",
                cell_bg="#0a0907", cell_line="#0a0907"),
    "classic": dict(_P, leather=BORDER_OFF, edge=OUTLINE, border=0, bg=BODY_BG, band=BODY_BG, head="#ffe2b8",
                    text="#e8eefc", muted="#9fb0cc", line="#8a6a3a", on="#5ee08a", off="#ff5c5c", warn="#ffb347",
                    field=BODY_BG, big="#ffd9a8", font="Segoe UI", on_icon="\u25cf", off_icon="\u25cf"),
}


def _keep_overlay_colors():
    """2.60.0: the looks over the game keep their own colors in every app theme (not "classic" - that one is the
    app's look and follows the theme)."""
    from . import themes as _th
    for name, p in PALETTES.items():
        if name != "classic":
            _th.KEEP.update(v.lower() for v in p.values() if _th.is_hex(v))
    _th.KEEP.difference_update({"#000000", "#ffffff"})


_keep_overlay_colors()


_THEME_PAL = {}


def theme_palette():
    """2.66.0: the windows over the game take the app's theme (one look everywhere - no separate overlay styles).
    Built from the running theme pack: its surfaces, text, accent and border colors, its heading font; the Bar
    artwork uses the same colors (metal from the border and accent, the gem in the accent)."""
    from . import themes as TH
    t = TH.ST.theme
    if t is None:
        return PALETTES["codex"]
    key = (t.id, C.get("accent"), C.get("panel"), C.get("text"))
    if key in _THEME_PAL:
        P = _THEME_PAL[key]
        if TH.ST.cache.get(P["bg"].lower()) is None:
            _seed(TH, P)
        return P
    c, mix = t.c, TH.mix
    acc = C.get("accent") or c("accent")
    light = bool(getattr(t, "light", False) or t.data.get("light"))
    metal = mix(c("border_light"), acc, 0.35)
    P = dict(_P, leather=c("border_dark"), edge="#000000", border=1, bg=c("surface"), band=c("surface_raised"),
             head=acc, text=c("text"), muted=c("text_muted"), line=c("border"), on=c("good"), off=c("bad"),
             warn=c("warn"), field=c("surface_sunken"), big=c("text_strong"), font="Segoe UI", hfont=TH.head_font(),
             title_size=9, caps=True, corners=metal, cell_bg=c("surface_sunken"), cell_line=c("border"),
             on_bg=mix(c("good"), c("surface_sunken"), 0.82), on_line=mix(c("good"), c("border"), 0.5),
             bg_top=c("surface_raised"), rim=metal, rim_hi=mix(metal, "#ffffff", 0.45),
             rim_lo=mix(metal, "#000000", 0.6), accent=acc, light=light, theme=t.id)
    _THEME_PAL.clear()
    _THEME_PAL[key] = P
    _seed(TH, P)
    return P


def _seed(TH, P):
    """The palette's colors are the theme's own already: Tk gets them as they are (not re-toned)."""
    for v in P.values():
        if isinstance(v, str) and TH.is_hex(v):
            TH.ST.cache[v.lower()] = v.lower()


OV_PAL = [None]                  # 2.109.0: App.ov_palette - the overlay's own Style / Colors / Layout


def pal():
    """The colors, font and shape of everything over the game (2.109.0: the overlay's chosen style - the bar, Notes,
    Calc, Regex favorites, Rates and every card match it; the app theme only when nothing is set)."""
    f = OV_PAL[0]
    if f is not None:
        try:
            return f()
        except Exception:
            buglog.caught()
    return theme_palette()


def body_font(P):
    """The style's body font - for every small text over the game (a skin's display font - Cinzel, Marcellus SC... -
    is for titles only: it blurs small)."""
    return P.get("body") or P.get("font") or "Segoe UI"


def parchment():
    return False


def skinned():
    """The windows over the game are drawn in the theme's colors, on a canvas (2.66.0: always)."""
    return True


def corner_marks(canvas, w, h, color, top=False, size=10):
    """2.55.0 Codex: small L-shaped bronze marks in the corners, like a PoE item frame. h None = top only."""
    canvas.delete("corners")
    for x0, sx in ((1, 1), (w - 2, -1)):
        if top:
            canvas.create_line(x0, size, x0, 1, x0 + sx * size, 1, fill=color, width=2, tags="corners")
        if h is not None:
            canvas.create_line(x0, h - 1 - size, x0, h - 2, x0 + sx * size, h - 2, fill=color, width=2, tags="corners")
    canvas.tag_raise("corners")


_TEX = {}


def texture(root, w, h, seed=7, calm=False):
    """2.47.0: a grungy parchment (feedback: too clean) - made here, no image file: the base color, fibers and
    grain, a few stains and darker, burned edges. A Tk PhotoImage (None without Pillow)."""
    key = (w // 16 * 16 + 16, h // 16 * 16 + 16, seed, calm)
    if key in _TEX:
        return _TEX[key]
    try:
        import random
        from PIL import Image, ImageDraw, ImageFilter, ImageTk
    except Exception:
        return None
    W, H = key[0], key[1]
    rnd = random.Random(seed)
    img = Image.new("RGB", (W, H), (216, 196, 154))
    px = img.load()
    for y in range(H):                                     # grain
        for x in range(W):
            n = rnd.randint(-4, 4) if calm else rnd.randint(-10, 10)
            r, g, b = px[x, y]
            px[x, y] = (r + n, g + n, b + n - 2)
    d = ImageDraw.Draw(img, "RGBA")
    # 2.51.0 calm: where text sits (feedback: barely legible) - lighter grain, faint stains and fibers
    for _ in range(max(6, W * H // 6000)):                 # stains
        cx, cy, rr = rnd.randint(0, W), rnd.randint(0, H), rnd.randint(8, 40)
        d.ellipse((cx - rr, cy - rr * 0.7, cx + rr, cy + rr * 0.7),
                  fill=(120, 86, 40, rnd.randint(4, 10) if calm else rnd.randint(10, 28)))
    for _ in range(W * H // 900):                          # fibers
        x0, y0 = rnd.randint(0, W), rnd.randint(0, H)
        d.line((x0, y0, x0 + rnd.randint(-14, 14), y0 + rnd.randint(-3, 3)),
               fill=(110, 80, 40, rnd.randint(6, 14) if calm else rnd.randint(14, 34)))
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    edge = Image.new("L", (W, H), 0)                       # burned, darker edges
    de = ImageDraw.Draw(edge)
    for i in range(max(0, min(14, W // 2 - 1, H // 2 - 1))):
        de.rectangle((i, i, W - 1 - i, H - 1 - i), outline=int(150 * (1 - i / 14) ** 2))
    edge = edge.filter(ImageFilter.GaussianBlur(3))
    dark = Image.new("RGB", (W, H), (92, 62, 30))
    img = Image.composite(dark, img, edge)
    photo = ImageTk.PhotoImage(img, master=root)
    _TEX[key] = photo
    return photo


def paint_texture(canvas, seed=7, calm=False):
    """Keep a canvas' background the parchment texture (redrawn when it changes size)."""
    def draw(_e=None):
        w, h = max(8, canvas.winfo_width()), max(8, canvas.winfo_height())
        img = texture(canvas, w, h, seed, calm)
        canvas.delete("tex")
        if img is not None:
            canvas.create_image(0, 0, image=img, anchor="nw", tags="tex")
            canvas.tag_lower("tex")
    from .style import fit                              # 3.4.1: drawn once the size settles
    fit(canvas, draw, min_delta=1, delay=40, both=True, draw_first=True)
    draw()


class CanvasText:
    """A text on a canvas that answers like a Label (config / cget of text, fg, bg) - the skinned overlays draw their
    text straight on the textured canvas, and the code that fills them still says lab.config(text=...)."""

    def __init__(self, canvas, item, bg=None, halo=None):
        self.canvas, self.item, self._bg = canvas, item, bg
        self.halos = []
        if halo:                                  # 2.51.0: a soft outline in the page color round every letter,
            x, y = canvas.coords(item)            # so ink stays readable on the texture and over the game behind it
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):     # 2.53.0: no diagonals - softer
                h = canvas.create_text(x + dx, y + dy, text=canvas.itemcget(item, "text"), fill=halo,
                                       font=canvas.itemcget(item, "font"), anchor=canvas.itemcget(item, "anchor"),
                                       justify=canvas.itemcget(item, "justify"))
                self.halos.append((h, dx, dy))
                canvas.tag_lower(h, item)

    def place(self, x, y):
        self.canvas.coords(self.item, x, y)
        for h, dx, dy in self.halos:
            self.canvas.coords(h, x + dx, y + dy)

    def config(self, **kw):
        o = {}
        if "text" in kw:
            o["text"] = kw["text"]
        if "fg" in kw:
            o["fill"] = kw["fg"]
        if o:
            try:
                self.canvas.itemconfigure(self.item, **o)
                if "text" in o:
                    for h, _dx, _dy in self.halos:
                        self.canvas.itemconfigure(h, text=o["text"])
            except tk.TclError:
                pass
        if hasattr(self, "on_change"):
            self.on_change()
    configure = config

    def cget(self, key):
        if key == "bg":
            return self._bg
        return self.canvas.itemcget(self.item, {"fg": "fill"}.get(key, key))

    def winfo_exists(self):
        try:
            return bool(self.canvas.winfo_exists())
        except tk.TclError:
            return False

# ---- over-the-game windows only show while the game is in front (2.0 beta 15)
GAME_ONLY = [True]                # always (2.119.0: its Settings › Window switch is gone; kept for the tests)
GAME_TITLE = ["Path of Exile 2"]  # the Chat commands window's game title
_LIVE = []                        # windows that follow the game
_JOB = [None]
TICK_MS = 350
LAST_OK = [False]                 # 2.88.3: the last answer of foreground_ok
GATE = [True]                     # False after a game launch until Client.txt says you're in: helpers/ovgate_ov.py


def _fg_hwnd():
    import ctypes
    return ctypes.windll.user32.GetForegroundWindow()


def _child_hwnds(w):
    """The window handles of the small windows a window opened (a list's dropdown, a tooltip) - Tk's own children
    of it that are windows of their own."""
    out, todo = set(), [str(w)]
    try:
        import ctypes
        u = ctypes.windll.user32 if sys.platform == "win32" else None
        while todo and len(out) < 64:
            path = todo.pop()
            for c in w.tk.splitlist(w.tk.call("winfo", "children", path)):
                todo.append(c)
                try:
                    if str(w.tk.call("winfo", "toplevel", c)) == str(c) and w.tk.call("winfo", "ismapped", c):
                        hid = int(str(w.tk.call("winfo", "id", c)), 0)
                        out.add(hid)
                        if u is not None:
                            out.add(u.GetParent(hid) or hid)
                except tk.TclError:                  # (closed meanwhile)
                    continue
    except Exception:
        buglog.caught()
    return out


def linux_click_through(w, on):
    """i0560, Linux X11 and XWayland: clicks go through window w, or not. -> True when set; False when nothing could,
    such as no X or a window not made yet."""
    if not sys.platform.startswith("linux"):
        return False
    try:
        wid = int(str(w.wm_frame()), 0)
    except (tk.TclError, ValueError):
        return False
    from . import linsys
    try:
        return bool(wid) and linsys.x_click_through(wid, on)
    except Exception:
        buglog.caught()
        return False


def foreign_foreground():
    """3.0.1, Windows: the window in front when it isn't one of the app's own (the game, as a card over it opens), or
    None - the window to hand the keyboard back to once you've typed in the card."""
    if sys.platform != "win32":
        return None
    try:
        import os
        from . import drawer as D
        fg = D._user32().GetForegroundWindow()
        return fg if fg and D._pid_of(fg) != os.getpid() else None
    except Exception:
        buglog.caught()
        return None


OVER_GAME = []                 # the app's boxes over the game that aren't OverlayWindows: Quick settings, Card settings


def over_game(w):
    """While box w is in front, the Overlay stays on screen as it does over the game."""
    OVER_GAME[:] = [x for x in OVER_GAME if _alive(x)] + [w]


def foreground_ok():
    """May over-the-game windows show right now? Yes while Path of Exile 2 is the window in front, or one of these
    windows itself is (you clicked the note to type in it). 2.0 beta 17: not just because the app is in front - they
    popped up over the app's own windows."""
    if not GAME_ONLY[0]:
        return True
    if not GATE[0]:
        return False
    if sys.platform != "win32":                      # Linux: Hyprland or X11's window hints can tell; else don't block
        if sys.platform.startswith("linux"):
            from . import linsys
            if linsys.can_tell():
                return linsys.game_active(GAME_TITLE[0] or "Path of Exile 2") or bool(linsys.app_in_front())
        return True
    try:
        from .overlay import game_active, game_open
        if game_active(GAME_TITLE[0] or "Path of Exile 2"):
            LAST_OK[0] = True
            return True
        import ctypes
        u = ctypes.windll.user32
        fg = _fg_hwnd()
        for w in _LIVE:
            if _alive(w) and (u.GetParent(w.winfo_id()) or w.winfo_id()) == fg:
                LAST_OK[0] = True
                return True
        for w in OVER_GAME:                         # owner, 25 Dec 2026: Quick settings hid the Overlay it sets
            if _alive(w) and ((u.GetParent(w.winfo_id()) or w.winfo_id()) == fg or fg in _child_hwnds(w)) \
                    and game_open(GAME_TITLE[0] or "Path of Exile 2"):
                LAST_OK[0] = True
                return True
        # 2.125.3 (feedback: the route card disappeared to the background until clicked again and again): a
        # list's dropdown or a tooltip opened from one of these windows is in front now - that counts as the window
        for w in _LIVE:
            if _alive(w) and fg in _child_hwnds(w):
                LAST_OK[0] = True
                return True
        LAST_OK[0] = False
        return False
    except Exception:
        return LAST_OK[0]          # 2.88.3: a failed check keeps the last answer (it showed the overlay before)


def _tick(root):
    _JOB[0] = None
    _LIVE[:] = [w for w in _LIVE if _alive(w)]
    if not _LIVE:
        if sys.platform.startswith("linux"):
            from . import linclicks                # the Overlay is off: it stops hearing clicks (TOS.md)
            linclicks.stop()
        return
    if sys.platform.startswith("linux"):
        from . import linclicks                    # clicks on these windows while the game holds the mouse
        linclicks.start(root._root())
    try:
        ok = foreground_ok()
        for w in list(_LIVE):
            try:
                w.sync(ok)
            except Exception:                      # 2.124.0 (feedback: the overlay vanished for good after a burst
                buglog.caught()                    # of clicks on the route card): one window's error no longer
    finally:                                       # stops the watch for all of them
        try:
            _JOB[0] = root.after(TICK_MS, _tick, root)
        except tk.TclError:
            pass


def _alive(w):
    try:
        return bool(w.winfo_exists())
    except Exception:
        return False


def skin_inner(host, P, parch, edge, body_bg):
    """The frame inside a window over the game: the skin's second (inner) line, the hud's gold rules. -> the inner
    frame. 2.118.0: shared with OverlayFrame, so a preview has the very same frame."""
    outer = host
    if parch and P.get("frame2"):                         # carved: the second, inner bronze line
        outer = tk.Frame(host, bg=P["frame2"])
        outer.pack(fill="both", expand=True, padx=edge, pady=edge)
        edge = 1
    inner = tk.Frame(outer, bg=body_bg)
    inner.pack(fill="both", expand=True, padx=edge, pady=edge)
    if parch and P.get("rules"):                          # hud: a gold hairline above and below
        tk.Frame(inner, height=1, bg=P["line"]).pack(fill="x", side="top")
        tk.Frame(inner, height=1, bg=P["line"]).pack(fill="x", side="bottom")
    return inner


GRIP_PAD = 8                 # 3.4.1 owner: the space between the ⠿ grip and what follows it, on every overlay


def grip_clear(cv):
    """Every overlay's one rule (owner, 3.4.1: the grip overlapped titles on the price check, Notes and the
    others): text, pictures and marks that start under the ⠿ grip move right to GRIP_PAD past it. Backgrounds,
    lines and embedded buttons stay. Runs after the grip is drawn and on every resize of the canvas."""
    gb = cv.bbox("ov_grip")
    if not gb:
        return 0
    zone = gb[2] + GRIP_PAD
    moved = 0
    for it in cv.find_overlapping(gb[0], gb[1], zone, gb[3]):
        tags = cv.gettags(it)
        if "ov_grip" in tags or cv.type(it) not in ("text", "image", "polygon", "bitmap"):
            continue
        b = cv.bbox(it)
        if b and b[0] < zone and b[2] > gb[0]:
            cv.move(it, zone - b[0], 0)
            moved += 1
    return moved


OPACITY_MIN = 128       # 3.4.1 owner (r120): one slider fades the whole window, text too, from 100% to 50%
OPACITY_DEFAULT = 242   # 95%
# 3.4.1 owner (Finish Line 7): one opacity and one lock for every overlay window but the price check card
CURRENT_OPACITY = [None]            # the slider's value (Quick settings), set by the app
UNLOCKED = [False]                  # the one lock (🔒 on the Bar) is off
OWN_LOOK = ("Price check", "Drawer", "How Wealth works")     # keep their own opacity and lock
_ALL = weakref.WeakSet()


def all_windows():
    """Every open overlay window that follows the one opacity and the one lock."""
    out = []
    for w in list(_ALL):
        try:
            if w.winfo_exists() and getattr(w, "_title", "") not in OWN_LOOK:
                out.append(w)
        except tk.TclError:
            continue
    return out


def set_all_opacity(v):
    CURRENT_OPACITY[0] = int(v)
    for w in all_windows():
        try:
            w.set_opacity(v)
        except Exception:
            buglog.caught()


def set_all_unlocked(on):
    """The one lock changed: every overlay window shows (or drops) the unlocked look."""
    UNLOCKED[0] = bool(on)
    for w in all_windows():
        try:
            if on:
                w.locked = False
                w.unlock_look(force=True)
            else:
                w.locked = True
                w.lock_look()
        except Exception:
            buglog.caught()


def alpha(opacity):
    """An opacity (0-255) -> the window's -alpha, never under OPACITY_MIN."""
    try:
        v = int(opacity)
    except (TypeError, ValueError):
        v = 255
    return max(OPACITY_MIN, min(255, v)) / 255


class OverlayWindow(tk.Toplevel):
    keeps_round = True                              # 3.3.0: the overlay keeps its own corners in every theme
    def set_opacity(self, opacity):
        """2.43.0: Quick settings: applied immediately."""
        self.opacity_value = opacity
        try:
            self.attributes("-alpha", alpha(opacity))
            from . import layered
            layered.keep(self)                    # (its see-through color, if it has one, with the new opacity)
            for c in self.companions:             # (Round 18: the lines' own window, over the bar)
                c.match()
        except Exception:
            buglog.caught()

    def __init__(self, root, title, icon, geo, *, opacity=None, locked=False, body_bg=BODY_BG, min_size=(140, 60),
                 on_close=None, on_lock=None, on_moved=None, drag_body=False, app_colours=False, lockable=True,
                 follow_game=False, no_activate=False, resizable=True, titlebar=True, resize_axes="xy", palette=None,
                 extra=None, center_title=False, place_rules=True, composited=False, outline_resize=False,
                 resize_sync=False):
        """geo = (x, y, w, h); w / h None = as big as the content. app_colours: the blue title bar of the app's own
        windows (for small pop-ups of the app) instead of the utility colors (things shown over the game).
        follow_game: only visible while the game (or the window itself) is in front; show() / hide() say whether you want it.
        no_activate: clicking it never takes the keyboard away from the game (for windows you don't type in).
        resizable=False: always the size of its content (2.38.0: the Helpers bar).
        titlebar=False (2.55.0): no title bar - the Minimal look and the Strip layout draw their own lock and ×.
        extra (2.121.1): more title bar buttons, [(icon, command, tooltip)], left of × (the price check card's gear:
        gearicon.GEAR is drawn, not written).
        center_title (3.4.0): the title centered in every style, with the buttons' width kept clear on both sides, so
        the lock and × never cover it (the Session timer window).
        place_rules (3.4.1, r114): snaps to screen edges and other overlays, stays on its screen edge when its content
        changes size, never off the monitor (ovplace.py). False: the caller places it (the Drawer tab)."""
        self.composited, self.outline_resize = composited, outline_resize    # r214 owner, the price check card:
        self._rs_box = None                                 # no half-drawn window, no lag on a resize
        self.resize_sync = resize_sync                    # r216 owner: each resize step lays out and draws in full
        self.resize_mode = "sync"                         # r218 owner picked D, sync30, for the price check card
        self.resize_step = 0                              # r218: the width moves in steps of this many px, 0 = any
        if opacity is None or title not in OWN_LOOK:     # 3.4.1 owner: the one opacity (but the price check card)
            opacity = CURRENT_OPACITY[0] if CURRENT_OPACITY[0] is not None else (opacity or OPACITY_DEFAULT)
        self.opacity_value = opacity
        parch = (skinned() or palette is not None) and not app_colours   # 2.43.0 / 2.47.0: a PoE2-style skin
        P = palette or pal()                              # 2.65.0: a layout may bring its own (the Bar)
        if parch:
            body_bg = P["bg"]
        super().__init__(root, bg=P["leather"] if parch else BORDER_OFF, highlightthickness=1,
                         highlightbackground=P["edge"] if parch else OUTLINE)
        if P.get("look") == "card":                       # owner d60: the Card layout keeps its own dark design on
            from . import themes as _th                   # every app theme, so nothing in its window is re-colored
            _th.RAW_TOPS.add(str(self))
            self.bind("<Destroy>", lambda e: _th.RAW_TOPS.discard(str(self)) if e.widget is self else None, add="+")
            self.configure(bg=P["leather"] if parch else BORDER_OFF,
                           highlightbackground=P["edge"] if parch else OUTLINE)
        self.parch, self.P = parch, P
        self.companions = []                              # Round 18: windows that move / show / hide with this one
        self.bind("<Configure>", self._companions_follow, add="+")
        self.overrideredirect(True)
        try:
            self.attributes("-topmost", True)
            self.attributes("-alpha", alpha(opacity))
        except Exception:
            buglog.caught()
        self.place_rules = bool(place_rules)
        if self.place_rules:
            from . import ovplace
            ovplace.register(self)
            self._kept_edges = ovplace.edges_of(title)
            self._last_size = None
            self.bind("<Configure>", self._settle, add="+")
        x, y, w, h = geo
        if w is None or h is None:
            self.geometry(f"+{int(x)}+{int(y)}")
        else:
            self.geometry(f"{max(min_size[0], int(w))}x{max(min_size[1], int(h))}+{int(x)}+{int(y)}")
        if self.place_rules:                              # 3.4.1 owner (monitors): on the game's monitor when shown
            from . import gamemon as _gm
            _gm.log_place(f"overlay {title}", self, geo)
            from . import ovplace as _op
            self.bind("<Map>", lambda e: e.widget is self and self.after(30, lambda: _op.to_game_monitor(self)),
                      add="+")
        self.locked, self.min_size = bool(locked), min_size
        self.lockable = bool(lockable)
        # A142, owner: the Campaign window could not be moved once the one lock was on. A window with no lock button of
        # its own always moves by its title bar and resizes, whatever the lock says.
        self.free = not lockable
        if title not in OWN_LOOK and place_rules:       # 3.4.1 owner: every overlay follows the one lock
            _ALL.add(self)
            if not lockable:
                self.lockable, self.locked = True, not UNLOCKED[0]
        if self.lockable and not self.locked:             # 3.4.1 owner: unlocked - drag from anywhere, an outline
            self.after(150, self.unlock_look)
            self.bind("<Map>", lambda e: e.widget is self and self.after(160, self.unlock_look), add="+")
        self.on_moved, self.on_lock, self.on_close = on_moved, on_lock, on_close
        # 3.4.1 owner (r114: locking Exchange Rates shrank it away from the screen edge): the same edge locked or
        # unlocked, so a lock never changes the window's size - unlocked, the edge is where you resize it
        edge = EDGE
        if parch:                                         # the binding / frame shows round the page, locked or not
            edge = max(P["border"], 1)
        inner = self.inner = skin_inner(self, P, parch, edge, body_bg)
        title_fg, btn_bg, btn_line, accent = (("#ffffff", "#22345a", "#5b77ad", C["accent"]) if app_colours else
                                              (P["head"], P["band"], P["band"], P["line"]) if parch else
                                              ("#ffe2b8", "#3a3020", "#6a5a3a", "#8a6a3a"))
        self._title = title
        self.center_title = bool(center_title)
        self.resize_axes = resize_axes                    # 2.56.1: "x" = only wider / narrower (the Strip)
        self.has_bar = bool(titlebar)
        self._btns = []
        if not titlebar:
            self.bar = None
            self.body = tk.Frame(inner, bg=body_bg)
            self.body.pack(fill="both", expand=True)
            self._drag, self._size = {}, {}
            self.wanted, self.follow_game, self.no_activate, self._noact_done = True, follow_game, no_activate, False
            if follow_game:
                _LIVE.append(self)
                if _JOB[0] is None:
                    _JOB[0] = root.after(TICK_MS, _tick, root)
            if not self.locked and resizable:
                self._edges()
            return
        if parch:                                         # (wide enough for its title and buttons)
            from tkinter import font as tkfont
            self._tfont = (P["font"], P["title_size"], "bold")
            nbtn = (2 if lockable else 1) + len(extra or ())
            tf = tkfont.Font(root=root, family=P["font"], size=P["title_size"], weight="bold")
            need = tf.measure(title) + 24 + 22 * nbtn
            if self.center_title:                         # (the buttons' width clear on both sides of the title)
                need = tf.measure(self._title_shown()) + 2 * self._title_clear(nbtn)
            self.bar = tk.Canvas(inner, height=BAR_H + (6 if P.get("plate") else 0), width=need, bg=P["band"],
                                 highlightthickness=0)
        else:
            self.bar = GradientBar(inner, BAR_H, TITLE_ON if app_colours else UTIL_TITLE)
        self.bar.pack(fill="x")
        self.bar.configure(cursor="fleur" if self.free or not self.locked else "")
        self._btns = []
        buttons = [("×", self._close, btn_bg if parch else "#7a2a20")]
        if lockable:
            buttons.append(("🔒" if self.locked else "🔓", self._toggle_lock, btn_bg))
        tips = {0: "Close", 1: "Lock / unlock"} if lockable else {0: "Close"}
        for txt, cmd, tip in extra or ():
            tips[len(buttons)] = tip
            buttons.append((txt, cmd, btn_bg))
        if parch:
            if P.get("texture"):
                paint_texture(self.bar, seed=3)
            self._title_items = []
            self.bar_note_item = self.bar.create_text(0, BAR_H // 2, text="", anchor="e", fill=P["muted"],
                                                      font=(P.get("body") or P["font"], 9))
            for i, (txt, cmd, _bg) in enumerate(buttons):     # drawn on the canvas: no flat box on the texture
                tag = f"btn{i}"
                if txt == gearicon.GEAR:                      # (UI overhaul: drawn - the ⚙ glyph looked like a flower)
                    it = gearicon.draw(self.bar, 0, BAR_H // 2, 14, P["muted"], anchor="e", tags=(tag,))
                else:
                    it = self.bar.create_text(0, BAR_H // 2, text=txt, fill=P["muted"],
                                              font=("Segoe UI Symbol", 10, "bold"), anchor="e", tags=(tag,))
                self.bar.tag_bind(tag, "<Button-1>", lambda e, c=cmd: c())
                self.bar.tag_bind(tag, "<Enter>", lambda e, t=tips.get(i, ""): (self.bar.configure(cursor="hand2"),
                                                                                  self._bar_tip(t)))
                self.bar.tag_bind(tag, "<Leave>", lambda e: (self.bar.configure(cursor="fleur" if self.free or not self.locked else ""),
                                                            self._bar_tip("")))
                self._btns.append(it)
            self.bar.bind("<Configure>", self._paint_title, add="+")
            self._paint_title()
        else:
            self.bar.create_text(8, BAR_H // 2, text=f"{icon}  {title}", anchor="w", fill=title_fg,
                                 font=("Segoe UI", 9, "bold"))
            for i, (txt, cmd, bg) in enumerate(buttons):
                if txt == gearicon.GEAR:
                    b = gearicon.label(self.bar, 12, title_fg, bg=bg, width=18, highlightthickness=1,
                                       highlightbackground=btn_line, cursor="hand2")
                else:
                    b = tk.Label(self.bar, text=txt, bg=bg, fg=title_fg, font=("Segoe UI", 9, "bold"),
                                 width=2, highlightthickness=1, highlightbackground=btn_line, cursor="hand2")
                b.bind("<Button-1>", lambda e, c=cmd: c())
                if tips.get(i):
                    Tooltip(b, tips[i])
                self._btns.append(self.bar.create_window(0, BAR_H // 2, window=b, anchor="e"))
        self.bar.bind("<Configure>", self._place_btns, add="+")
        if not (parch and P.get("plate")):
            tk.Frame(inner, height=1 if not app_colours else 2, bg=accent).pack(fill="x")     # the accent line
        self.body = tk.Frame(inner, bg=body_bg)
        self.body.pack(fill="both", expand=True)
        self._drag, self._size = {}, {}
        self.wanted, self.follow_game, self.no_activate, self._noact_done = True, follow_game, no_activate, False
        if follow_game:
            _LIVE.append(self)
            if _JOB[0] is None:
                _JOB[0] = root.after(TICK_MS, _tick, root)
        if self.free or not self.locked:
            self.draggable(self.bar)
            if drag_body:
                self.draggable(self.body)
            if resizable:
                self._edges()

    # ---- showing / hiding
    def show(self):
        self.wanted = True
        self.sync(foreground_ok() if self.follow_game else True)

    def hide(self):
        self.wanted = False
        self.withdraw()
        self._companions_follow()

    def sync(self, ok):
        """ok = the game (or this window) is in front."""
        try:
            mapped = self.state() != "withdrawn"
        except tk.TclError:
            return
        if self.wanted and ok and not mapped:
            self._show_quietly()
        elif mapped and not (self.wanted and ok):
            self.withdraw()
            self._companions_follow()
        elif self.companions:
            self._companions_follow()

    def _companions_follow(self, e=None):
        if e is not None and e.widget is not self:
            return
        for c in list(self.companions):
            try:
                c.follow()
            except tk.TclError:
                pass

    def _show_quietly(self):
        """Show it without taking the keyboard away from whatever is in front (the game)."""
        fg = None
        if sys.platform == "win32":
            try:
                fg = _fg_hwnd()
            except Exception:
                fg = None
        self.deiconify()
        try:
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        self._companions_follow()
        if sys.platform != "win32":
            return
        self._win_style(fg)

    def _win_style(self, fg, tries=0):
        """No-activate style + the keyboard back to the game. 2.133.1: no update_idletasks (a theme change that keeps
        a page laying itself out never let it return); a window without its frame yet is tried again in 50 ms."""
        try:
            import ctypes
            u = ctypes.windll.user32
            hwnd = u.GetParent(self.winfo_id())
            if not hwnd and tries < 20:
                self.after(50, lambda: self.winfo_exists() and self._win_style(fg, tries + 1))
                return
            hwnd = hwnd or self.winfo_id()
            if self.no_activate and not self._noact_done:
                u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x08000000)    # WS_EX_NOACTIVATE
                self._noact_done = True
            if self.composited:                       # r214 owner: Windows draws the window and all its parts
                ex = u.GetWindowLongW(hwnd, -20)      # off screen, then shows them in one step
                if not ex & WS_EX_COMPOSITED:
                    u.SetWindowLongW(hwnd, -20, ex | WS_EX_COMPOSITED)
            from . import layered
            layered.keep(self)                        # (a style change / shown again: its see-through color back)
            if fg and u.GetForegroundWindow() != fg:
                u.SetForegroundWindow(fg)                     # hand the keyboard straight back
        except Exception:
            buglog.caught()

    # ---- 3.0.1: typing in a window over the game (the price check overlay's Min / Max)
    def take_keyboard(self, widget=None):
        """A box in this window was clicked to type in: it gets the keyboard. Windows: a borderless window over the
        game isn't always handed the keyboard by the click, and one that is no-activate or click-through never is -
        so the window is made one that can have it (WS_EX_NOACTIVATE / WS_EX_TRANSPARENT off) and put in front, then
        Tk puts the keyboard in the box. -> the window that had the keyboard before (the game), or None when that was
        one of the app's own. GGG ToS: the app's own window's style - nothing is sent to the game."""
        before = None
        if sys.platform == "win32":
            try:
                import os
                from . import drawer as D
                from . import layered
                u, du = layered.user32(), D._user32()
                h = u.GetParent(self.winfo_id()) or self.winfo_id()
                fg = du.GetForegroundWindow()
                ex = u.GetWindowLongW(h, layered.GWL_EXSTYLE)
                stuck = ex & (NOACTIVATE | layered.WS_EX_TRANSPARENT)
                if stuck:
                    u.SetWindowLongW(h, layered.GWL_EXSTYLE, ex & ~stuck)
                    layered.keep(self)
                self.no_activate, self._noact_done = False, False      # (shown again: it stays one you can type in)
                if fg and fg != h:
                    if D._pid_of(fg) != os.getpid():
                        before = fg
                    D.force_foreground(h)            # (r75: plain SetForegroundWindow is often refused)
            except Exception:
                buglog.caught()
        try:
            (widget if widget is not None else self).focus_force()
        except tk.TclError:
            pass
        return before

    def give_keyboard_back(self, hwnd):
        """The window closes after you typed in it: the keyboard goes back to hwnd (the game) - only if one of the
        app's own windows has it now (you didn't click somewhere else meanwhile). -> True when it was handed back."""
        if sys.platform != "win32" or not hwnd:
            return False
        try:
            import os
            from . import drawer as D
            fg = D._user32().GetForegroundWindow()
            if fg and fg != hwnd and D._pid_of(fg) == os.getpid():
                D.set_foreground(hwnd)
                return True
        except Exception:
            buglog.caught()
        return False

    # ---- title bar buttons
    def _bar_tip(self, text):
        """2.121.1: what a title bar button does, shown in the bar while the mouse is on it (icons need words)."""
        try:
            self.bar.itemconfigure(self.bar_note_item, text=text or getattr(self, "_note_kept", ""))
        except (tk.TclError, AttributeError):
            pass

    def _place_btns(self, _e=None):
        if self.bar is None:
            return
        w = self.bar.winfo_width()
        step = 22 if self.parch else 24
        for n, item in enumerate(self._btns):
            self.bar.coords(item, w - 6 - n * step, self._bar_mid() if self.parch else BAR_H // 2)
        if self.parch:
            self.bar.coords(self.bar_note_item, w - 10 - len(self._btns) * step, self._bar_mid())

    def _bar_mid(self):
        return (BAR_H + (6 if self.P.get("plate") else 0)) // 2

    def _title_shown(self):
        """The title as _paint_title writes it - upper case in the styles that write it so."""
        P = self.P
        if P.get("skin") or P.get("plate"):
            return self._title
        if P.get("align") == "center" or P.get("rules") or P.get("caps"):
            return self._title.upper()
        return self._title

    @staticmethod
    def _title_clear(nbtn):
        """center_title: the room kept clear at each end of the title bar - the buttons (22 px each from 6 px in,
        _place_btns) and a 10 px gap."""
        return 6 + 22 * nbtn + 10

    def title_x(self):
        """Where a left-aligned title starts: clear of the ⠿ grip when there is one (grip_clear's rule)."""
        c = self.bar
        try:
            gb = c.bbox("ov_grip") if c is not None else None
        except tk.TclError:
            gb = None
        return max(10, gb[2] + GRIP_PAD) if gb else 10

    def _paint_title(self, _e=None):
        """The title as the skin draws it: left (parchment, hud), centered on a gold band (relic) or on a raised
        plate (carved), with a small diamond."""
        P, c = self.P, self.bar
        if c is None:
            return
        w = max(c.winfo_width(), int(c.cget("width")))
        mid = self._bar_mid()
        c.delete("title")
        if P.get("skin"):                                 # 2.110.0: an ornate style (ovskins.py)
            h = mid * 2
            grad = P.get("band_grad") or ()
            if grad:                                      # a lacquered / enamelled band: horizontal strips
                n = len(grad)
                for i, col in enumerate(grad):
                    c.create_rectangle(0, h * i / n, w, h * (i + 1) / n + 1, fill=col, outline="", tags="title")
                c.create_line(0, 1, w, 1, fill=P["frame2"] or P["line"], tags="title")
            c.create_line(0, h - 1, w, h - 1, fill=P["frame2"] or P["line"], tags="title")
            c.create_text(w // 2, mid, text=self._title, fill=P["head"], font=self._tfont, tags="title")
            if P.get("corners"):
                corner_marks(c, w, None, P["corners"], top=True)
            for it in list(self._btns) + [getattr(self, "bar_note_item", None)]:
                if it is not None:
                    c.tag_raise(it)
            self._place_btns()
            return
        if P.get("plate"):
            from tkinter import font as tkfont
            tw = tkfont.Font(root=c, family=P["font"], size=P["title_size"], weight="bold").measure(self._title)
            x0 = max(4, (w - tw) // 2 - 16)
            c.create_rectangle(x0, 2, x0 + tw + 32, mid * 2 - 2, fill="#2a2219", outline="#b08e56", tags="title")
            c.create_text(x0 + 16 + tw // 2, mid, text=self._title, fill=P["head"], font=self._tfont, tags="title")
        elif P["align"] == "center":
            c.create_polygon(10, mid, 14, mid - 4, 18, mid, 14, mid + 4, fill="#a8874e", tags="title")
            c.create_text(w // 2, mid, text=self._title.upper(), fill=P["head"], font=self._tfont, tags="title")
        else:
            txt = self._title.upper() if (P.get("rules") or P.get("caps")) else self._title
            if self.center_title:
                c.create_text(w // 2, mid, text=txt, fill=P["head"], font=self._tfont, tags="title")
            else:
                c.create_text(self.title_x(), mid, text=txt, anchor="w", fill=P["head"], font=self._tfont,
                              tags="title")
            if not P.get("rules"):
                c.create_line(8 if not P.get("corners") else 0, mid * 2 - 1, w - (8 if not P.get("corners") else 0),
                              mid * 2 - 1, fill=P["line"], tags="title")
        if P.get("corners"):                              # 2.55.0 Codex: bronze marks in the top corners
            corner_marks(c, w, None, P["corners"], top=True)
        self._place_btns()

    def bar_note(self, text):
        """Small text on the title bar, left of its buttons (the Session timer's clock). -> False when it doesn't fit
        between the title and the buttons (2.50.0: it ran into "Session" on a narrow timer) - nothing is shown then."""
        if not self.parch or self.bar is None:
            return False
        from tkinter import font as tkfont
        try:
            w = max(self.bar.winfo_width(), int(self.bar.cget("width")))
            title_end = 10 + tkfont.Font(root=self.bar, family=self.P["font"], size=self.P["title_size"],
                                         weight="bold").measure(self._title)
            need = tkfont.Font(root=self.bar, family=self.P.get("body") or self.P["font"], size=9).measure(text)
            right = w - 10 - len(self._btns) * 22
        except tk.TclError:
            return False
        fits = not text or right - need >= title_end + 12
        self._note_kept = text if fits else ""
        self.bar.itemconfigure(self.bar_note_item, text=self._note_kept)
        return fits

    def canvas_body(self):
        """A canvas filling the body, with the skin's background (the parchment texture): draw text straight on it."""
        cv = tk.Canvas(self.body, bg=self.P["bg"], highlightthickness=0)
        cv.pack(fill="both", expand=True)
        if self.P.get("texture"):
            paint_texture(cv, seed=11, calm=True)
        if self.parch and self.P.get("corners"):          # 2.55.0 Codex: the bottom corner marks (and the top ones
            def marks(e):                                 # when there's no title bar)
                corner_marks(cv, e.width, e.height, self.P["corners"], top=self.bar is None)
            cv.bind("<Configure>", marks, add="+")
        return cv

    def _close(self):
        if self.on_close:
            self.on_close()
        else:
            self.destroy()

    def _toggle_lock(self):
        if self.on_lock:
            self.on_lock(not self.locked)

    # ---- moving
    def draggable(self, widget):
        """Let this widget (and nothing else in the content) move the window: e.g. a label in the body."""
        widget.bind("<ButtonPress-1>", self._press, add="+")
        widget.bind("<B1-Motion>", self._move, add="+")
        widget.bind("<ButtonRelease-1>", self._moved, add="+")
        if isinstance(widget, tk.Canvas):
            self.grip(widget)

    GRIP = "⠿"

    def grip(self, cv):
        """3.4.1 owner (r121, unlock mockup approved): no ⠿ grip any more - an unlocked window is dragged from anywhere
        and shows a dashed outline (unlock_look). Kept so older callers still work."""
        if True:
            return
        P = self.P if isinstance(getattr(self, "P", None), dict) else {}
        col = P.get("muted") or P.get("text") or "#c8c8c8"
        cv.create_text(3, 0, text=self.GRIP, anchor="w", fill=col, font=("Segoe UI Symbol", 10), tags=("ov_grip",))

        def place(_e=None):
            try:
                cv.coords("ov_grip", 3, max(cv.winfo_height(), int(cv.cget("height") or 0)) / 2)
                cv.tag_raise("ov_grip")
                grip_clear(cv)                            # (after the canvas drew its own parts again)
            except tk.TclError:
                pass
        cv.bind("<Configure>", place, add="+")
        cv.after_idle(place)
        if cv is self.bar:
            try:
                self._paint_title()                       # (the title moves clear of the grip)
            except Exception:
                pass
        cv.tag_bind("ov_grip", "<Enter>", lambda e: cv.configure(cursor="fleur"), add="+")
        cv.tag_bind("ov_grip", "<Leave>", lambda e: cv.configure(cursor=""), add="+")
        try:
            from .style import TagTip
            TagTip(cv, "ov_grip", "Drag to move the overlay.")
        except Exception:
            pass

    UNLOCK_LINE = "#e8862a"                           # the dashed outline of an unlocked window
    UNLOCK_FAINT = "#202020"                          # behind a see-through (hairline) window while unlocked

    def lock_look(self):
        """Locked again (the one lock): the outline goes, drags only where they were, see-through parts back."""
        for c in getattr(self, "_outline_parts", None) or ():
            try:
                c.destroy()
            except tk.TclError:
                pass
        self._outline_parts = None
        tag = f"ovdrag{id(self)}"

        def walk(w):
            try:
                tags = w.bindtags()
                if tag in tags:
                    w.bindtags(tuple(t for t in tags if t != tag))
                for c in w.winfo_children():
                    if not isinstance(c, tk.Toplevel):
                        walk(c)
            except tk.TclError:
                pass
        walk(self)
        key = getattr(self, "_unlock_key", None)
        if key and sys.platform == "win32":
            try:
                self._recolor(self, self.UNLOCK_FAINT, key)
                self.attributes("-transparentcolor", key)
            except tk.TclError:
                pass
        if sys.platform == "win32" and getattr(self, "click_through", False):
            try:
                from . import layered
                layered.apply(self, click_through=True)
            except Exception:
                buglog.caught()
        elif getattr(self, "click_through", False):
            linux_click_through(self, True)

    def unlock_look(self, force=False):
        """3.4.1 owner (r121): while unlocked, the whole window catches the mouse and drags - see-through parts too,
        with a faint background - inside a dashed outline. Locked windows are built again without any of this, so
        they are click-through where they were before. Moves the app's own window only; reads nothing."""
        if (self.locked or not self.lockable) and not force:
            return
        try:
            if not self.winfo_exists():
                return
            key = str(self.attributes("-transparentcolor") or "") if sys.platform == "win32" else ""
            if key:                                       # (a see-through style: its empty space shows faintly)
                self._unlock_key = key
                self.attributes("-transparentcolor", "")
                self._recolor(self, key, self.UNLOCK_FAINT)
            if sys.platform == "win32":
                from . import layered
                layered.apply(self, click_through=False)
            else:
                linux_click_through(self, False)          # unlocked: the window takes the mouse to be dragged
            tag = f"ovdrag{id(self)}"

            def walk(w):
                if isinstance(w, tk.Toplevel) and w is not self:
                    return
                tags = w.bindtags()
                if tag not in tags:
                    w.bindtags((tag,) + tuple(tags))
                for c in w.winfo_children():
                    walk(c)
            walk(self)
            self.bind_class(tag, "<ButtonPress-1>", self._press, add="+")
            self.bind_class(tag, "<B1-Motion>", self._move, add="+")
            self.bind_class(tag, "<ButtonRelease-1>", self._moved, add="+")
            self._outline()
        except tk.TclError:
            pass
        except Exception:
            buglog.caught()

    def _recolor(self, w, old, new):
        """Every part of w painted the see-through color gets the faint one (frames, labels, canvases)."""
        try:
            if str(w.cget("bg")).lower() == old.lower():
                w.configure(bg=new)
        except tk.TclError:
            pass
        if isinstance(w, tk.Canvas):
            for it in w.find_all():
                for opt in ("fill", "outline"):
                    try:
                        if str(w.itemcget(it, opt)).lower() == old.lower():
                            w.itemconfigure(it, **{opt: new})
                    except tk.TclError:
                        pass
        for c in w.winfo_children():
            if not isinstance(c, tk.Toplevel):
                self._recolor(c, old, new)

    def _outline(self):
        """Four dashed lines round the window, on top of its content."""
        old = getattr(self, "_outline_parts", None)
        if old:
            for c in old:
                try:
                    c.tk.call("raise", c._w)                  # (a Canvas's own lift() raises its items)
                except tk.TclError:
                    pass
            return
        parts = []
        for side, kw in (("n", dict(x=0, y=0, relwidth=1, height=2)), ("s", dict(x=0, rely=1, y=-2, relwidth=1, height=2)),
                         ("w", dict(x=0, y=0, width=2, relheight=1)), ("e", dict(relx=1, x=-2, y=0, width=2, relheight=1))):
            c = tk.Canvas(self, highlightthickness=0, bd=0, bg=self.UNLOCK_FAINT, cursor="fleur")
            c.place(**kw)
            horiz = side in ("n", "s")

            def draw(_e=None, c=c, horiz=horiz):
                try:
                    c.delete("all")
                    n = c.winfo_width() if horiz else c.winfo_height()
                    c.create_line(*((0, 1, n, 1) if horiz else (1, 0, 1, n)), fill=self.UNLOCK_LINE, width=2,
                                  dash=(6, 4))
                except tk.TclError:
                    pass
            c.bind("<Configure>", draw)
            c.bind("<ButtonPress-1>", self._press)
            c.bind("<B1-Motion>", self._move)
            c.bind("<ButtonRelease-1>", self._moved)
            c.tk.call("raise", c._w)
            parts.append(c)
        self._outline_parts = parts

    def _press(self, e):
        self._drag = {"x": e.x_root - self.winfo_x(), "y": e.y_root - self.winfo_y()}

    def _move(self, e):
        if self._drag:
            x, y = e.x_root - self._drag["x"], e.y_root - self._drag["y"]
            if self.place_rules:
                from . import ovplace
                box = ovplace.monitor(self, e.x_root, e.y_root)
                x, y, self._drag["edges"] = ovplace.snap(x, y, self.winfo_width(), self.winfo_height(), box,
                                                         ovplace._others(self))
            self.geometry(f"+{x}+{y}")

    def _moved(self, _e=None):
        edges = self._drag.get("edges") if self._drag else None
        self._drag = {}
        if edges is not None and self.place_rules:
            from . import ovplace
            self._kept_edges = tuple(edges)
            ovplace.keep_edges(self._title, edges)
        self.report()

    def _geo(self):
        """(x, y, w, h) as Tk has it, shown or not."""
        import re
        m = re.match(r"(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)", self.geometry())
        if not m:
            return self.winfo_x(), self.winfo_y(), self.winfo_width(), self.winfo_height()
        w, h, x, y = (int(v.lstrip("+")) for v in m.groups())   # Tk writes a spot left of the main screen as +-1920
        return x, y, w, h

    def _settle(self, e=None):
        """3.4.1 owner (r114): a new size keeps the window on the screen edges it was left on, and on its monitor."""
        if e is not None and e.widget is not self:
            return
        try:
            x, y, w, h = self._geo()
            if w <= 1 or h <= 1 or (w, h) == self._last_size or getattr(self, "_drag", None):
                return
            self._last_size = (w, h)
            from . import ovplace
            box = ovplace.monitor(self, x + w // 2, y + h // 2)
            nx, ny = ovplace.settle(x, y, w, h, box, self._kept_edges)
            if (nx, ny) != (x, y):
                self.geometry(f"+{nx}+{ny}")
                self.after_idle(self.report)
        except tk.TclError:
            pass
        except Exception:
            buglog.caught()

    def report(self):
        if self.on_moved and self.winfo_ismapped() and self.winfo_width() > 1:
            self.on_moved(self.winfo_x(), self.winfo_y(), self.winfo_width(), self.winfo_height())

    # ---- resizing from every edge and corner
    def _edges(self):
        k = 14
        for sd, cur, kw in (e for e in (("n", "sb_v_double_arrow", dict(x=0, y=0, relwidth=1, height=EDGE)),
                            ("s", "sb_v_double_arrow", dict(x=0, rely=1, y=-EDGE, relwidth=1, height=EDGE)),
                            ("w", "sb_h_double_arrow", dict(x=0, y=0, width=EDGE, relheight=1)),
                            ("e", "sb_h_double_arrow", dict(relx=1, x=-EDGE, y=0, width=EDGE, relheight=1)),
                            ("nw", "top_left_corner", dict(x=0, y=0, width=k, height=EDGE)),
                            ("nw", "top_left_corner", dict(x=0, y=0, width=EDGE, height=k)),
                            ("ne", "top_right_corner", dict(relx=1, x=-k, y=0, width=k, height=EDGE)),
                            ("ne", "top_right_corner", dict(relx=1, x=-EDGE, y=0, width=EDGE, height=k)),
                            ("sw", "bottom_left_corner", dict(x=0, rely=1, y=-EDGE, width=k, height=EDGE)),
                            ("sw", "bottom_left_corner", dict(x=0, rely=1, y=-k, width=EDGE, height=k)),
                            ("se", "bottom_right_corner", dict(relx=1, x=-k, rely=1, y=-EDGE, width=k, height=EDGE)),
                            ("se", "bottom_right_corner", dict(relx=1, x=-EDGE, rely=1, y=-k, width=EDGE, height=k)))
                            if self.resize_axes != "x" or e[0] in ("e", "w")):
            h = tk.Frame(self, bg=self.P["leather"] if self.parch else BORDER_OFF, cursor=cur)
            h.place(**kw)
            self.resizer(h, sd)

    def resizer(self, widget, side):
        widget.bind("<ButtonPress-1>", lambda e: self._size.update(
            x0=e.x_root, y0=e.y_root, g=(self.winfo_x(), self.winfo_y(), self.winfo_width(), self.winfo_height()),
            sd=side))
        widget.bind("<B1-Motion>", self._resize)
        widget.bind("<ButtonRelease-1>", self._resized)

    def _resize(self, e):
        if "g" not in self._size:
            return
        x, y, ww, hh = self._size["g"]
        mw, mh = self.min_size
        dx, dy, sd = e.x_root - self._size["x0"], e.y_root - self._size["y0"], self._size["sd"]
        if "e" in sd:
            ww = max(mw, ww + dx)
        if self.resize_axes == "x":
            sd = "".join(c for c in sd if c in "ew")
        if "s" in sd:
            hh = max(mh, hh + dy)
        if "w" in sd:
            nw = max(mw, ww - dx)
            x, ww = x + ww - nw, nw
        if "n" in sd:
            nh = max(mh, hh - dy)
            y, hh = y + hh - nh, nh
        st = self.resize_step                         # r218 owner, jitter: the text reflows only at each step
        if st and ("e" in sd or "w" in sd):
            g0 = self._size["g"][2]
            nw = max(mw, g0 + round((ww - g0) / st) * st)
            if "w" in sd:
                x += ww - nw
            ww = nw
        # 3.4.1 (owner: resizing the card lagged): a fast drag sends many motions per frame - only the newest size is
        # applied, once Tk is idle, so the window lays out once per frame instead of once per motion
        if self.outline_resize:                       # r214 owner: an outline follows the drag; the window
            self._outline_to(int(x), int(y), int(ww), int(hh))   # takes the size once, when the drag ends
            self._size["final"] = f"{ww}x{hh}+{x}+{y}"
            return
        first = "next" not in self._size
        self._size["next"] = f"{ww}x{hh}+{x}+{y}"
        if first:
            gap = RESIZE_MODES.get(self.resize_mode, (0, False))[0]
            if gap:                                   # at most one step per gap ms, the newest size
                self.after(gap, self._resize_apply)
            else:
                self.after_idle(self._resize_apply)

    def _outline_to(self, x, y, w, h):
        """A see-through box the size the window will be, drawn over it while a resize drag goes on."""
        o = self._rs_box
        try:
            if o is None or not o.winfo_exists():
                o = self._rs_box = tk.Toplevel(self, bg=self.P.get("accent") or OUTLINE)
                o.overrideredirect(True)
                try:
                    o.attributes("-topmost", True)
                    o.attributes("-alpha", 0.25)
                except tk.TclError:
                    pass
            o.geometry(f"{w}x{h}+{x}+{y}")
            if o.state() == "withdrawn":
                o.deiconify()
            o.lift()
        except tk.TclError:
            pass

    def _resize_apply(self):
        geo = self._size.pop("next", None)
        if geo and self.place_rules:                  # (r114: never resized past the monitor's edge)
            import re
            m = re.match(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)", geo)
            if m:
                from . import ovplace
                w, h, x, y = (int(v) for v in m.groups())
                l, t, r, b = ovplace.monitor(self, x + w // 2, y + h // 2)
                if x < l:
                    w, x = w - (l - x), l
                if y < t:
                    h, y = h - (t - y), t
                w, h = max(self.min_size[0], min(w, r - x)), max(self.min_size[1], min(h, b - y))
                geo = f"{w}x{h}+{x}+{y}"
        if geo:
            from .core import speed
            began = time.perf_counter()
            freeze = RESIZE_MODES.get(self.resize_mode, (0, False))[1] and sys.platform == "win32"
            hwnd = None
            try:
                if freeze:                                # r217 owner: Windows draws nothing while the window
                    import ctypes                         # changes size and lays out, then all of it in one pass
                    u = ctypes.windll.user32
                    hwnd = u.GetParent(self.winfo_id()) or self.winfo_id()
                    u.SendMessageW(hwnd, WM_SETREDRAW, 0, 0)
                self.geometry(geo)
                if self.resize_sync:                      # the new size, its layout and its drawing in one pass,
                    self.update_idletasks()               # before the next mouse move: no stale or half parts
            except tk.TclError:
                pass
            except Exception:
                buglog.caught()
            finally:
                if hwnd:
                    try:
                        u.SendMessageW(hwnd, WM_SETREDRAW, 1, 0)
                        u.RedrawWindow(hwnd, None, None, RDW_ALL_NOW)
                    except Exception:
                        buglog.caught()
                speed.step(self._size.setdefault("times", []), began)

    def _resized(self, _e=None):
        final = self._size.pop("final", None)
        if final:
            self._size["next"] = final
        o = self._rs_box
        if o is not None:
            try:
                o.withdraw()
            except tk.TclError:
                pass
        self._resize_apply()                          # (the last size of the drag, before it is reported)
        from .core import speed
        speed.resized(self._size.get("times") or [], self.resize_mode)
        self._size.clear()
        self.report()


class LinesWindow(tk.Toplevel):
    """Round 18 (owner bug: a black box beside the campaign line over the XP bar, still there with the color key set
    and read back): the overlay's lines (Campaign, NOW) in their own small borderless window, centered over
    the bar and as wide as the lines - so nothing round them needs a see-through color. It goes where the bar goes
    (moved, dragged, locked, a new Layout or spot), shows and hides with it (the game in front or not), keeps its
    opacity, click-through and capture setting, and stays over it (topmost, never takes the keyboard).
    GGG ToS: a window of the app's own - nothing is read from the screen or sent to the game."""

    def __init__(self, main, bg, inset, height):
        super().__init__(main, bg=bg, highlightthickness=0, bd=0)
        self.main, self.inset, self.h = main, int(inset), int(height)
        self.overrideredirect(True)
        self._styled = False
        try:
            key = main.attributes("-transparentcolor")      # (a boxless Style's bar: the same as its bar - never
            if key and bg == key:                            # a color key of the lines' own)
                self.attributes("-transparentcolor", key)
        except tk.TclError:
            pass
        self.withdraw()
        self.match()
        main.companions.append(self)

    def match(self):
        """Its opacity and topmost as the bar's."""
        try:
            self.attributes("-topmost", True)
            self.attributes("-alpha", float(self.main.attributes("-alpha")))
        except (tk.TclError, ValueError):
            pass

    def where(self):
        """(w, h, x, y): centered over the bar, its ends clear by inset px."""
        m = self.main
        w = max(1, m.winfo_width() - 2 * self.inset)
        return w, self.h, m.winfo_x() + self.inset, m.winfo_y() - self.h

    def follow(self):
        """Over the bar while the bar shows; hidden with it."""
        m = self.main
        try:
            shown = m.state() != "withdrawn" and m.winfo_width() > 1
        except tk.TclError:
            shown = False
        if not shown:
            if self.state() != "withdrawn":
                self.withdraw()
            return
        w, h, x, y = self.where()
        geo = f"{w}x{h}+{x}+{y}"
        if self.geometry() != geo:
            self.geometry(geo)
        if self.state() == "withdrawn":
            self.deiconify()
            self.match()
            self.lift()
            if sys.platform == "win32" and not self._styled:
                self.after_idle(self._win_style)

    def _win_style(self, tries=0):
        """No-activate (a click never takes the keyboard from the game), its opacity with it (layered.keep)."""
        try:
            import ctypes
            u = ctypes.windll.user32
            hwnd = u.GetParent(self.winfo_id())
            if not hwnd and tries < 20:
                self.after(50, lambda: self.winfo_exists() and self._win_style(tries + 1))
                return
            hwnd = hwnd or self.winfo_id()
            u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x08000000)       # WS_EX_NOACTIVATE
            from . import layered
            layered.keep(self)
            self._styled = True
        except Exception:
            buglog.caught()

    def destroy(self):
        try:
            self.main.companions.remove(self)
        except (ValueError, AttributeError):
            pass
        super().destroy()


class OverlayFrame(tk.Frame):
    """2.118.0: a title-less, locked OverlayWindow as a plain Frame - the same frame, inner line, rules, skin texture
    and corner marks (skin_inner, canvas_body) - so Settings can draw the real overlay bar into it as a preview.
    Nothing in it moves, locks or closes."""
    bar = None
    has_bar = False
    locked = True
    click_through = False

    def __init__(self, parent, P):
        super().__init__(parent, bg=P["leather"], highlightthickness=1, highlightbackground=P["edge"])
        self.P, self.parch = P, True
        self.inner = skin_inner(self, P, True, P["border"], P["bg"])
        self.body = tk.Frame(self.inner, bg=P["bg"])
        self.body.pack(fill="both", expand=True)

    canvas_body = OverlayWindow.canvas_body

    def draggable(self, widget):
        return None

    def _toggle_lock(self):
        return None

    def bar_note(self, text):
        return False

    def show(self):
        return None

    def hide(self):
        return None
