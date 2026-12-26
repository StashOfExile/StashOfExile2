"""The desktop (2.0 beta 7): every module and utility in its own window inside the app, a dock down the left, the
Toolkit menu, and a taskbar. The shell knows nothing about what the windows hold: modules (soe2/modules) build their
own content into the window they are given.

  Desktop  - the area the windows live in, with the wallpaper (a dark gradient, or an image you pick in Settings)
  Dock     - the orb (opens the Toolkit menu), one button per module, one per utility (with an on/off dot), Settings
  Taskbar  - a button per open window (click: bring to front / restore), league, searches, utility dots, clock
  Window   - title bar (drag), minimize to the taskbar, maximize, close (hides it; utilities keep running), resize corner

Window positions, sizes and which ones are open are saved in settings.json ("shell")."""
import contextlib
import os
import re
import sys
import time
import tkinter as tk

from . import buglog
from .style import C, bind_own_configure
from . import cleanguard as _cleanguard
from .ui import fieldmark


TITLE_ON = ("#34508a", "#1a2a4c")
UTIL_TITLE = ("#3a3020", "#1e1810")
DOCK_W = 96
KINDS = (("module", "MODULES"), ("tool", "TOOLS"), ("utility", "UTILITIES"))
# tile colors per kind: fill, fill under the mouse, edge, gloss line
TILE = {"module": ("#22396a", "#2e4c88", "#5b77ad", "#3f5f9e"), "tool": ("#173836", "#21504c", "#3f9a90", "#2c5c58"),
        "utility": ("#2a2416", "#3a3220", "#a8741a", "#4a3c22")}
EDGE = 5                        # the resize border around every window
BORDER_ON, BORDER_OFF = "#2c4372", "#1c2840"
TASK_H = 40
MIN_W, MIN_H = 320, 200
PAGES = True                    # 2.62.0: one tool at a time, filling the main area (a sidebar picks it) - no
                                # floating windows
# Pages are drawn inside the app window - never their own OS window (so they can't be left behind on another
# monitor). With PAGES on, a DeskWindow is a frame placed in the main area; the old real-window code below (owner,
# topmost, ghosts, monitor checks) is only for the floating-window desktop (PAGES off) and does nothing for pages.
EMBED = PAGES
# 2.131.0 (plan: Settings as a window over the app): these open over the page you're on - it stays under a dim
# layer; Esc, × or a click on the dim layer closes them and you're back where you were
OVER = ("settings",)
PC_TABS = {"favorites": "Favorites", "insights": "Market Insights"}
OLD_TABS = {"mapprofit": "Map Profit", "playtime": "Play Time"}   # A54: their pages are My Stats tabs
DRAG_POLL_MS = 60                # 3.4.1: while a resize drag holds the mouse, how often its release is checked


def monitor_of(win):
    """2.98.2: (left, top, right, bottom) of the work area of the monitor a window is on (Windows), else None."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                        ("dwFlags", wintypes.DWORD)]
        user32 = ctypes.windll.user32
        user32.MonitorFromWindow.restype = ctypes.c_void_p
        hwnd = int(win.wm_frame(), 16) if win.wm_frame() else win.winfo_id()
        hmon = user32.MonitorFromWindow(ctypes.c_void_p(hwnd), 2)        # MONITOR_DEFAULTTONEAREST
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if not user32.GetMonitorInfoW(ctypes.c_void_p(hmon), ctypes.byref(mi)):
            return None
        w = mi.rcWork
        return w.left, w.top, w.right, w.bottom
    except Exception:
        return None


def is_beta(mod):
    """Tagged BETA: its switch is in the Beta group of Settings › Features (the Labs switch is gone, 2.131.0)."""
    return bool(getattr(mod, "beta", False))


CLOCK = {"format": "auto"}       # 2.0 beta 21: "auto" (like Windows), "12" or "24" (Settings > Appearance)


def windows_24h():
    """Does Windows show the time as 24-hour? (Control Panel > Region; read once.)"""
    if "win24" not in CLOCK:
        CLOCK["win24"] = False                      # 12-hour unless Windows is set to 24-hour (2.1.0)
        if sys.platform == "win32":
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as k:
                    CLOCK["win24"] = str(winreg.QueryValueEx(k, "iTime")[0]) == "1"
            except Exception:
                buglog.caught()
    return CLOCK["win24"]


def clock_text(now=None):
    """The taskbar clock, like Windows': time on top, date under it. Your PC's own clock and time zone."""
    t = time.localtime(now)
    fmt = CLOCK.get("format", "auto")
    h24 = windows_24h() if fmt == "auto" else fmt == "24"
    clock = time.strftime("%H:%M", t) if h24 else time.strftime("%I:%M %p", t).lstrip("0")
    return f"{clock}\n{time.strftime('%a %b', t)} {t.tm_mday}"


def _blend(a, b, t):
    ra, rb = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ra, rb))


class GradientBar(tk.Canvas):
    """A canvas painted top-to-bottom from one color to another (title bars, taskbar)."""

    def __init__(self, parent, height, colours, kind=None, **kw):
        super().__init__(parent, height=height, highlightthickness=0, bd=0, bg=colours[1], **kw)
        self.colours = colours
        self.kind = kind                        # 2.60.0: "title" / "title_off" = the theme pack's own bar
        if kind:
            from . import themes as _th
            _th.self_painted(self)
        self.bind("<Configure>", lambda e: self.paint())

    def paint(self, colours=None):
        if colours:
            self.colours = colours
        if self.kind:
            from . import themes as _th
            _th.paint_bar(self, self.kind)
            return
        self.delete("grad")
        h = max(1, self.winfo_height())
        w = self.winfo_width()
        steps = min(h, 24)
        for i in range(steps):
            y0, y1 = int(i * h / steps), int((i + 1) * h / steps)
            self.create_rectangle(0, y0, w, y1, outline="", fill=_blend(self.colours[0], self.colours[1], i / max(1, steps - 1)),
                                  tags="grad")
        self.tag_lower("grad")


class PageBar(GradientBar):
    """UI overhaul: a page's header in place of its title bar - where it lives (Trade › Price Checks), its name in
    the theme's heading font and one line about it. Child-tool buttons sit on its right, as on the title bar."""

    H = 96
    RICH_PT = 12                     # a page's rich intro line: the heading font at this size (Mod Lab)
    RICH_BIG_PT = 17                 # its lead line, before a "\n" piece: Mod Lab mockup B, 22 px over 15 px

    def __init__(self, parent, win, kind="title"):
        self.win = win
        super().__init__(parent, self.H, ("#000000", "#000000"), kind=kind)

    def drawer_look(self):
        try:
            look = getattr(self.win.shell.app, "drawer_look_on", None)
            return bool(look and look())
        except Exception:
            return False

    def height_now(self):
        """The page header: 96 px; in the Drawer the mockup's (mockups.html .eyebrow / .ptitle / .blurb): 108 px with
        the group over the name, 98 without. A rich intro line is taller, and grows a line at a time as it wraps."""
        if not self.drawer_look():
            base = self.H
        else:
            try:
                base = 108 if self.win.shell.where(self.win.key) else 98
            except Exception:
                base = 108
        lines = self._rich_layout()[1]
        if not lines:
            return base
        tall = sum(self._rich_fonts(line[0][3])[2] for line in lines)
        return base + 8 + tall - self._rich_fonts()[2]

    def family(self):
        """3.3.0 owner, Drawer option 2: this page, its parent and its siblings - [(key, title)]. One page alone: []."""
        try:
            return self.win.shell.family(self.win.key)
        except Exception:
            return []

    def rich_pt(self, big=False):
        return self.RICH_BIG_PT if big else self.RICH_PT

    def _rich_fonts(self, big=False):
        """(plain font, key word font, line height) of a rich intro line; big: the lead line before the break."""
        from . import themes as _th
        import tkinter.font as tkf
        fam = _th.head_font(_th.ST.theme) if _th.ST.theme is not None else "Segoe UI"
        cache = self.__dict__.setdefault("_rich_fs", {})
        got = cache.get(big)
        if got is None or got[0] != fam:                # kept: Tk drops a font once nothing holds it, and the
            size = self.rich_pt(big)                    # text falls back to the default
            plain = tkf.Font(root=self, family=fam, size=size)
            bold = tkf.Font(root=self, family=fam, size=size, weight="bold")
            cache[big] = got = (fam, plain, bold, plain.metrics("linespace") + 2)
        self._rich_f = got
        return got[1:]

    def _rich_layout(self):
        """The page's blurb_rich, laid out at this width: (module, [[(x, word, key word), ...], ...]), word by word so
        a key word keeps its look when the line wraps. Nothing for a page without one."""
        try:
            mod = self.win.shell.modules.get(self.win.key)
        except Exception:
            return None, []
        rich = getattr(mod, "blurb_rich", None)
        if not rich:
            return mod, []
        big = "\n" in [t for t, _k in rich]            # a lead line, bigger, before the break
        plain, bold, _lh = self._rich_fonts(big)
        avail = max(200, max(self.winfo_width(), 2) - 48 - (24 if getattr(mod, "blurb_tip", None) else 0))
        lines, line, x = [], [], 0
        for text, key in rich:
            if text == "\n":
                if line:
                    lines.append(line)
                line, x, big = [], 0, False
                plain, bold, _lh = self._rich_fonts(big)
                continue
            f = bold if key else plain
            lead = text[:len(text) - len(text.lstrip())]
            if lead and line:                           # a space before a key word, or after one
                x += f.measure(lead)
            for piece in re.findall(r"\S+\s*", text) or [text]:
                wd = f.measure(piece.rstrip())
                if line and x + wd > avail:
                    lines.append(line)
                    line, x = [], 0
                line.append((x, piece, key, big))
                x += f.measure(piece)
        if line:
            lines.append(line)
        return mod, lines

    def paint(self, colours=None):
        from . import themes as _th
        t = _th.ST.theme
        if t is None:
            return super().paint(colours)
        self.delete("grad")
        self.delete("pg")
        h = self.height_now()
        small = self.drawer_look()
        if int(float(str(self.cget("height")))) != h:          # (the Drawer's tighter header)
            self.configure(height=h)
            try:
                self.win._by = h // 2
                self.win._bar_resized()
            except Exception:
                pass
        w = max(self.winfo_width(), 2)
        with _th.raw():
            bg, line = t.c("surface"), t.c("border")
            eyebrow, title, mut = t.c("accent_2"), t.c("text_strong"), t.c("text_muted")
            self.configure(bg=bg)
            self.create_rectangle(0, 0, w, h, fill=bg, outline="", tags="grad")
            self.create_line(24, h - 1, w - 24, h - 1, fill=line, tags="pg")
            where = self.win.shell.where(self.win.key)
            if small:
                y_where, y_name, y_blurb, f_name = (24, 56, 86, 22) if where else (0, 44, 76, 22)
            else:
                y_where, y_name, y_blurb, f_name = (20, 46, 74, 20)
            if where:
                wt = "bold"
                self.create_text(24, y_where, text=where.upper(), anchor="w", font=("Segoe UI", 8, wt), fill=eyebrow,
                                 tags="pg")
            mod = self.win.shell.modules.get(self.win.key)
            name = getattr(mod, "title", "") or self.win.title          # its own name: the path is above it
            self.create_text(24, y_name, text=name, anchor="w", font=(_th.head_font(t), f_name), fill=title,
                             tags="pg")
            mod = self.win.shell.modules.get(self.win.key)
            blurb = getattr(mod, "blurb", "") if mod is not None else ""
            _rmod, rich = self._rich_layout()
            if rich:                                                # Mod Lab: bigger, key words bold and in the accent
                key_col = t.c("accent")
                top = y_blurb + 4 - self._rich_fonts()[2] / 2       # the first line's top, as a one-size intro sets it
                for line in rich:
                    big = line[0][3]
                    plain, bold, lh = self._rich_fonts(big)
                    fam, pt = self._rich_f[0], self.rich_pt(big)    # drawn by family, as the title is
                    y = top + lh / 2
                    for x, piece, key, _big in line:
                        self.create_text(24 + x, y, text=piece, anchor="w",
                                         font=(fam, pt, "bold") if key else (fam, pt),
                                         fill=key_col if key else t.c("text_strong" if big else "text"),
                                         tags=("pg", "pgrich"))
                    top += lh
                if getattr(mod, "blurb_tip", None) is not None:
                    last = rich[-1]
                    plain, bold, lh = self._rich_fonts(last[-1][3])
                    end = 24 + last[-1][0] + (bold if last[-1][2] else plain).measure(last[-1][1].rstrip())
                    self.create_text(end + 8, top - lh / 2, text="ⓘ", anchor="w", font=("Segoe UI", 10), fill=mut,
                                     tags=("pg", "pgtip"))
                    self._blurb_tip_bind(mod)
                blurb = ""
            if blurb:                                               # (a long line wraps at Drawer width)
                bid = self.create_text(24, y_blurb, text=blurb, anchor="w", font=("Segoe UI", 9), fill=mut, tags="pg",
                                       width=max(200, w - 48 - (24 if getattr(mod, "blurb_tip", None) else 0)))
                if getattr(mod, "blurb_tip", None) is not None:     # Bulk Pricing: ⓘ after the line - more on hover,
                    bb = self.bbox(bid) or (0, 0, 24, 0)            # a click opens where it's set
                    self.create_text(bb[2] + 8, y_blurb, text="ⓘ", anchor="w", font=("Segoe UI", 9), fill=mut,
                                     tags=("pg", "pgtip"))
                    self._blurb_tip_bind(mod)
            self._report_links(mod, w, y_name, t)
        self.tag_lower("grad")

    def redraw(self):
        self.paint()

    def _report_links(self, mod, w, y, t):
        """3.3.0 owner: a Codex page's header has Report a Problem; an admin also gets Reports with how many wait.
        Words, never an icon alone."""
        page = getattr(mod, "report_page", None)
        app = getattr(self.win.shell, "app", None)
        if not page or app is None or not hasattr(app, "dr_report_page"):
            return
        link, hot = t.c("accent_2"), t.c("accent")
        x = w - 24
        try:
            n = app.dr_count() if app.dr_is_admin() else None
        except Exception:
            n = None
        if n is not None:
            rid = self.create_text(x, y, text=f"● Reports: {n} to review" if n else "Reports", anchor="e",
                                   font=("Segoe UI", 9, "bold" if n else "normal"), fill=hot if n else link,
                                   tags=("pg", "pgreports"))
            x = (self.bbox(rid) or (x, 0, x, 0))[0] - 18
            if not getattr(self, "_reports_bound", False):
                self.tag_bind("pgreports", "<Button-1>", lambda e: app.dr_reports(), add="+")
                self._reports_bound = True
        self.create_text(x, y, text="⚑ Report a Problem", anchor="e", font=("Segoe UI", 9), fill=link,
                         tags=("pg", "pgreport"))
        if not getattr(self, "_report_bound", False):
            self.tag_bind("pgreport", "<Button-1>", lambda e: app.dr_report_page(page), add="+")
            for tag in ("pgreport", "pgreports"):
                self.tag_bind(tag, "<Enter>", lambda e: self.configure(cursor="hand2"), add="+")
                self.tag_bind(tag, "<Leave>", lambda e: self.configure(cursor=""), add="+")
            self._report_bound = True

    def _blurb_tip_bind(self, mod):
        """The ⓘ's hover (its words asked for each time: they follow the settings) and its click - bound once."""
        if getattr(self, "_blurb_tip", None) is not None:
            return
        from .style import TagTip

        class _Tip(TagTip):
            @property
            def text(self):
                try:
                    return mod.blurb_tip()
                except Exception:
                    return ""

            @text.setter
            def text(self, _v):
                pass
        self._blurb_tip = _Tip(self, "pgtip", "")
        self.tag_bind("pgtip", "<Enter>", lambda e: self.configure(cursor="question_arrow"), add="+")
        self.tag_bind("pgtip", "<Leave>", lambda e: self.configure(cursor=""), add="+")
        click = getattr(mod, "blurb_click", None)
        if click is not None:
            self.tag_bind("pgtip", "<Button-1>", lambda e: click(), add="+")


def win_rect(widget, outer=False):
    """2.135.0: a widget's real place on screen from Windows (left, top, right, bottom), or None elsewhere / on error.
    outer: the top-level window's frame (a page window), else the widget's own window (the main area)."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.GetParent.restype = ctypes.c_void_p
        u.GetParent.argtypes = [ctypes.c_void_p]
        u.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.RECT)]
        h = widget.winfo_id()
        if outer:
            h = u.GetParent(h) or h
        r = wintypes.RECT()
        if not u.GetWindowRect(h, ctypes.byref(r)):
            return None
        return r.left, r.top, r.right, r.bottom
    except Exception:
        return None


class DeskWindow(tk.Frame if EMBED else tk.Toplevel):
    """One window on the desktop. body is where the module draws.

    Rule: pages are drawn inside the app window - never their own OS window. With EMBED (PAGES) this is a frame placed
    in the main area (shell.desk); withdraw / deiconify / state / geometry / attributes keep working on it, so callers
    don't need to know. The notes below are about the floating-window desktop (PAGES off).

    2.0 beta 13: a real (borderless) window of its own, owned by the app's window, instead of a frame drawn inside it.
    Tk can't stack overlapping frames reliably on Windows (windows smeared when moved and didn't come to the front);
    real windows are moved, stacked and repainted by Windows itself. Positions are still kept relative to the desktop
    area, and the windows move with the app's window."""

    def __init__(self, shell, key, title, icon, utility=False):
        self._shown = False                    # (EMBED: placed in the main area right now)
        if EMBED:                              # a frame inside the app window: nothing for Windows to lose
            super().__init__(shell.desk, bg=BORDER_OFF, highlightthickness=1, highlightbackground="#5b77ad",
                             highlightcolor="#5b77ad")
        else:
            super().__init__(shell.root, bg=BORDER_OFF, highlightthickness=1, highlightbackground="#5b77ad")
            self.withdraw()
            self.overrideredirect(True)
        # 2.10.2: not transient() on Windows - with it, Tk threw away and rebuilt this window's real (Win32) window
        # every time the app was maximized, restored or snapped, and the new one had no owner: it fell behind the
        # app (windows "vanished") and the keyboard was lost. own_by_app() sets the owner instead (diag_log.txt).
        if sys.platform != "win32" and not EMBED:
            try:
                self.transient(shell.root)
            except tk.TclError:
                pass
        self._hwnd_seen = None
        self._ghosts = set()                   # 2.89.0: real windows Tk replaced (see hide_ghosts)
        self.shell, self.key, self.title, self.icon, self.utility = shell, key, title, icon, utility
        self.inner = tk.Frame(self, bg=C["panel"])
        self.inner.pack(fill="both", expand=True, padx=0 if PAGES else EDGE, pady=0 if PAGES else EDGE)
        self.state_ = "closed"                 # closed / open / minimized
        self.maxed = False
        self.geo = None                        # [x, y, w, h] on the desktop (kept while closed / minimized / maximized)
        self._g = None                         # where it is now
        self._move_job = None
        self.bar = PageBar(self.inner, self)                                 # UI overhaul: a page header
        if not (PAGES and key == "dashboard"):                             # (Dashboard draws its own greeting)
            self.bar.pack(fill="x")
        self._by = self.bar.H // 2 if PAGES else 15                        # where its buttons sit
        self.accent = tk.Frame(self.inner, height=2, bg=C["accent"])
        from . import themes as _th
        with _th.raw():
            self.lbl = self.bar.create_text(10, 15, text="" if PAGES else f"{icon}  {title}", anchor="w",
                                            fill=_th.bar_text("title"), font=(_th.head_font(), 10, "bold"))
        self.btns = []
        over = PAGES and key in OVER
        for txt, cmd, bg in (((("×", self.close, "#7a2a20"),) if over else ()) if PAGES else
                             (("×", self.close, "#7a2a20"), ("□", self.toggle_max, "#22345a"),
                              ("_", self.minimise, "#22345a"))):
            with _th.raw():                    # r191 owner: on a light theme the × went dark on the dark red
                b = _th.self_painted(tk.Label(self.bar, text=txt, bg=bg, fg="#cfe0ff", font=("Segoe UI", 9, "bold"),
                                              width=2, highlightthickness=1, highlightbackground="#5b77ad",
                                              cursor="hand2"))
            b.bind("<Button-1>", lambda e, c=cmd: c())
            if over:
                from .style import Tooltip
                Tooltip(b, f"Close {title} (Esc)")
            self.btns.append(self.bar.create_window(0, self._by, window=b, anchor="e"))
        self.bar.bind("<Configure>", self._bar_resized, add="+")
        self.body = tk.Frame(self.inner, bg=C["panel"])
        self.body.pack(fill="both", expand=True)
        self.grip = tk.Label(self.inner, text="◢", bg=C["panel"], fg=C["steel"], font=("Segoe UI", 9),
                             cursor="bottom_right_corner")
        self._resize_bind(self.grip, "se")
        # resize from any edge or corner, like a normal window
        c = 14
        self.handles = {}
        for side, cur, kw in (
                ("n", "sb_v_double_arrow", dict(x=0, y=0, relwidth=1, height=EDGE)),
                ("s", "sb_v_double_arrow", dict(x=0, rely=1, y=-EDGE, relwidth=1, height=EDGE)),
                ("w", "sb_h_double_arrow", dict(x=0, y=0, width=EDGE, relheight=1)),
                ("e", "sb_h_double_arrow", dict(relx=1, x=-EDGE, y=0, width=EDGE, relheight=1)),
                ("nw", "top_left_corner", dict(x=0, y=0, width=c, height=EDGE)),
                ("ne", "top_right_corner", dict(relx=1, x=-c, y=0, width=c, height=EDGE)),
                ("sw", "bottom_left_corner", dict(x=0, rely=1, y=-c, width=EDGE, height=c)),
                ("se", "bottom_right_corner", dict(relx=1, x=-EDGE, rely=1, y=-c, width=EDGE, height=c))):
            h = tk.Frame(self, bg=BORDER_OFF, cursor=cur)
            self._resize_bind(h, side)
            self.handles[side] = h
        for side, kw in (("nw", dict(x=0, y=0, width=EDGE, height=c)), ("ne", dict(relx=1, x=-EDGE, y=0, width=EDGE, height=c)),
                         ("sw", dict(x=0, rely=1, y=-EDGE, width=c, height=EDGE)),
                         ("se", dict(relx=1, x=-c, rely=1, y=-EDGE, width=c, height=EDGE))):
            h = tk.Frame(self, bg=BORDER_OFF, cursor=self.handles[side].cget("cursor"))      # the other arm of each corner
            self._resize_bind(h, side)
            self.handles[side + "2"] = h
        if not EMBED:                       # (EMBED: Shell._any_click brings the page forward)
            self.bind("<ButtonPress-1>", self._clicked, add="+")
        self._d = {}
        if over:                            # (EMBED: a frame only sees its own keys - Esc is caught app-wide)
            (shell.root if EMBED else self).bind("<Escape>", self._esc, add="+")

    def _esc(self, _e=None):
        """Esc closes Settings (OVER) - and only that: "break" keeps the app's own Esc (minimize) from running too."""
        if self.state_ != "open":
            return None
        self.close()
        return "break"

    # ---- title bar
    def add_child(self, text, cmd):
        """2.33.0: a child tool's button in this (parent) window's title bar, left of the window buttons."""
        off, on, ink, edge = C["panel2"], C["key"], C["text"], C["line"]    # UI overhaul: a quiet button in the page header
        b = tk.Label(self.bar, text=text, bg=off, fg=ink, font=("Segoe UI", 9, "bold"), padx=12, pady=4,
                     highlightthickness=1, highlightbackground=edge, cursor="hand2")
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.config(bg=on))
        b.bind("<Leave>", lambda e: b.config(bg=off))
        self.child_btns = getattr(self, "child_btns", []) + [(b, self.bar.create_window(0, self._by, window=b, anchor="e"))]
        self._bar_resized()
        return b

    def _bar_resized(self, _e=None):
        w = self.bar.winfo_width()
        edge = 24 if PAGES else 6
        for n, item in enumerate(self.btns):
            self.bar.coords(item, w - edge - n * 30, self._by)
        x = w - edge - len(self.btns) * 30 - (0 if PAGES and not self.btns else 8)
        for b, item in getattr(self, "child_btns", []):
            if not b.winfo_ismapped() and getattr(b, "_off", False):
                continue
            self.bar.coords(item, x, self._by)
            x -= b.winfo_reqwidth() + 6

    def set_active(self, on):
        from . import themes as _th
        self._on = on
        self.bar.kind = "title" if on else "title_off"
        self.bar.paint()
        with _th.raw():
            self.bar.itemconfigure(self.lbl, fill=_th.bar_text(self.bar.kind), font=(_th.head_font(), 10, "bold"))
        self.accent.config(bg=C["accent"] if on else "#2b3d5f")
        border = BORDER_ON if on else BORDER_OFF
        self.config(bg=border)
        for h in self.handles.values():
            h.config(bg=border)

    # ---- moving (the window itself follows the mouse: Windows moves it, nothing to repaint)
    def _press(self, e):
        self.shell.focus(self.key)
        g = self.current_geo()
        self._d = {"x": e.x_root - g[0], "y": e.y_root - g[1], "g": g, "to": None}

    def _drag(self, e):
        if self.maxed or "x" not in self._d:
            return
        dw, dh = self.shell.desk.winfo_width(), self.shell.desk.winfo_height()
        g = self._d["g"]
        # 2.0 beta 13: real windows aren't cut off at the desktop's edge, so they stay on it (never over the dock
        # or the taskbar)
        x = min(max(e.x_root - self._d["x"], 0), max(0, dw - g[2]))
        y = min(max(e.y_root - self._d["y"], 0), max(0, dh - g[3]))
        self._d["to"] = [x, y, g[2], g[3]]
        self._move_soon()

    def _move_soon(self):
        """Mouse moves come faster than the screen updates: move at most once per frame, to the newest spot."""
        if self._move_job is None:
            self._move_job = self.after(12, self._move_now)

    def _move_now(self):
        self._move_job = None
        to = self._d.get("to") if self._d else None
        if to and not self.maxed:
            self.place_at(*to)

    def _drop(self, _e=None):
        if self._move_job is not None:
            self.after_cancel(self._move_job)
            self._move_job = None
        to = self._d.get("to") if self._d else None
        if to and not self.maxed:
            self.place_at(*to)
        self._d = {}
        self.shell.save_layout()

    # ---- resizing (any edge / corner, and the ◢ grip)
    def _clicked(self, e):
        self.shell.click_focus(self.key)
        self.take_keyboard(e.widget)

    TYPING = ("Entry", "TEntry", "Text", "Spinbox", "TSpinbox", "TCombobox", "Listbox", "Treeview")

    def take_keyboard(self, widget=None):
        """2.0 beta 17: a borderless window doesn't always get the keyboard when you click it (Windows), so typing
        went nowhere. Clicking a window now hands it the keyboard: to the box you clicked if it takes typing.
        EMBED: a page is part of the app's own window, so Windows already sends it the keys - only the box."""
        if EMBED:
            try:
                if widget is not None and not isinstance(widget, str) and widget.winfo_class() in self.TYPING:
                    widget.focus_set()
            except tk.TclError:
                pass
            return
        try:
            f = self.focus_get()
        except (tk.TclError, KeyError):
            f = None
        try:
            # 2.10.0: Tk's own idea of the focus can be stale - Tk still says the box has it while Windows sends the
            # keys to another window, and typing stops until the window is reopened. So only skip when Windows
            # agrees this window is the one in front.
            if f is not None and f.winfo_toplevel() is self and (widget is None or f is widget) and self.has_os_focus():
                return                                            # it already has it
            if isinstance(widget, str):                   # 2.74.4: the click redrew it (gone - only its name is left)
                return
            if widget is not None and widget.winfo_class() in self.TYPING:
                widget.focus_force()
            elif f is None or f.winfo_toplevel() is not self:
                self.focus_force()
        except tk.TclError:
            pass

    def hwnd(self):
        """The real (Win32) window Windows knows this one by, or None (EMBED: a page has none of its own)."""
        if sys.platform != "win32" or EMBED:
            return None
        try:
            import ctypes
            u = ctypes.windll.user32
            u.GetParent.restype = ctypes.c_void_p
            u.GetParent.argtypes = [ctypes.c_void_p]
            return u.GetParent(self.winfo_id()) or self.winfo_id()
        except Exception:
            return None

    def check_owner(self):
        """2.10.2: if Tk rebuilt this window's real window, give it its owner back and bring it forward again (and
        the keyboard, if a box in it had it). -> True when it had changed. (EMBED: never - no window of its own.)"""
        if EMBED:
            return False
        h = self.hwnd()
        if h is None or h == self._hwnd_seen:
            return False
        first = self._hwnd_seen is None
        self.note_hwnd(h)
        if first:
            return False
        self.own_by_app()
        self.follow_on_top()
        self.lift()
        try:
            f = self.focus_get()
            if f is not None and f.winfo_toplevel() is self:
                f.focus_force()
        except (tk.TclError, KeyError):
            pass
        return True

    def has_os_focus(self):
        """Is this window the one Windows sends the keys to? (Other systems: trust Tk.)"""
        if sys.platform != "win32":
            return True
        try:
            import ctypes
            u = ctypes.windll.user32
            u.GetParent.restype = ctypes.c_void_p
            u.GetParent.argtypes = [ctypes.c_void_p]
            u.GetForegroundWindow.restype = ctypes.c_void_p
            top = self.winfo_toplevel()                       # (EMBED: the app's window)
            me = u.GetParent(top.winfo_id()) or top.winfo_id()
            return u.GetForegroundWindow() == me
        except Exception:
            return True

    def _resize_bind(self, widget, side):
        widget.bind("<ButtonPress-1>", lambda e: self._resize_press(e, side))
        widget.bind("<B1-Motion>", self._resize_drag)
        widget.bind("<ButtonRelease-1>", lambda e: self._drop())

    def _resize_press(self, e, side):
        self.shell.focus(self.key)
        self._d = {"side": side, "x0": e.x_root, "y0": e.y_root, "g": self.current_geo(), "to": None}

    def _resize_drag(self, e):
        d = self._d
        if self.maxed or "side" not in d or not d.get("g"):
            return
        x, y, w, h = d["g"]
        dw, dh = self.shell.desk.winfo_width(), self.shell.desk.winfo_height()
        dx, dy, side = e.x_root - d["x0"], e.y_root - d["y0"], d["side"]
        if "e" in side:
            w = max(MIN_W, min(w + dx, dw - x))
        if "s" in side:
            h = max(MIN_H, min(h + dy, dh - y))
        if "w" in side:
            nw = max(MIN_W, min(w - dx, x + w))
            x, w = x + w - nw, nw
        if "n" in side:
            nh = max(MIN_H, h - dy)
            ny = y + h - nh
            if ny < 0:                                   # never above the top of the desktop
                nh, ny = nh + ny, 0
            y, h = ny, nh
        d["to"] = [x, y, w, h]
        self._move_soon()

    # (older names, kept for tests and callers)

    # ---- show / hide
    def place_at(self, x, y, w, h):
        """Put it at x, y (desktop coordinates), w x h."""
        x, y, w, h = int(x), int(y), int(w), int(h)
        self._g = [x, y, w, h]
        if EMBED:
            if self._shown:
                self._place_now()
            return
        ox, oy = self.shell.desk_origin()
        self.geometry(f"{w}x{h}+{ox + x}+{oy + y}")

    # ---- EMBED: a frame in the main area that answers like a window
    def _place_now(self):
        """A page fills the main area (and follows it by itself); Settings (OVER) sits where page_fill put it."""
        if self.key in OVER and self._g and not EMBED:
            x, y, w, h = self._g
            tk.Place.place_configure(self, in_=self.shell.desk, x=x, y=y, width=w, height=h, relwidth=0, relheight=0)
        else:                                            # 3.0.6: the area's size now, not "follow it" (relwidth) -
            dw, dh = self.shell.desk_size()              # see Shell._pages_fit_soon
            tk.Place.place_configure(self, in_=self.shell.desk, x=0, y=0, width=dw, height=dh, relwidth=0, relheight=0)

    def deiconify(self):
        if not EMBED:
            return super().deiconify()
        self._shown = True
        self._place_now()

    def state(self, *_a):
        if not EMBED:
            return super().state(*_a)
        return "normal" if self._shown else "withdrawn"

    def geometry(self, *a):
        if not EMBED:
            return super().geometry(*a)
        g = self._g or [0, 0, 1, 1]
        return f"{g[2]}x{g[3]}+{g[0]}+{g[1]}"

    def attributes(self, *a):                 # (always on top etc.: the app's window has them, not a page)
        return super().attributes(*a) if not EMBED else None

    def overrideredirect(self, *a):
        return super().overrideredirect(*a) if not EMBED else None

    def transient(self, *a):
        return super().transient(*a) if not EMBED else None

    def place_configure(self, **kw):          # (the old frame API, for callers that still use it)
        g = list(self._g or self.geo or [0, 0, MIN_W, MIN_H])
        for i, k in enumerate(("x", "y", "width", "height")):
            if k in kw:
                g[i] = kw[k]
        self.place_at(*g)

    def current_geo(self):
        if self.maxed:
            return self.geo
        return list(self._g) if self._g else self.geo

    def note_hwnd(self, h):
        """2.89.0 (feedback): when Tk swaps this window's real window for a new one, the old one can stay on
        screen - topmost, and no longer Tk's, so nothing hides it. Remember it; hide_ghosts() hides it."""
        if h is None:
            return
        if self._hwnd_seen is not None and h != self._hwnd_seen:
            self._ghosts.add(self._hwnd_seen)
        self._hwnd_seen = h
        self._ghosts.discard(h)
        if self._ghosts:
            self.hide_ghosts()

    def hide_ghosts(self, api=None):
        """Hide (and un-topmost) every real window Tk left behind. -> how many were hidden."""
        if not getattr(self, "_ghosts", None):     # (2.117.0: withdraw() runs before __init__ sets it)
            return 0
        if api is None:
            if sys.platform != "win32":
                return 0
            try:
                import ctypes
                u = ctypes.windll.user32
                for f in (u.IsWindow, u.ShowWindow, u.SetWindowPos, u.GetWindowThreadProcessId):
                    f.argtypes = None
                import os

                def ours(h):                  # still a window, and still this app's (a handle can be reused)
                    if not u.IsWindow(ctypes.c_void_p(h)):
                        return False
                    pid = ctypes.c_ulong()
                    u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(pid))
                    return pid.value == os.getpid()
                api = {"exists": ours,
                       "hide": lambda h: (u.SetWindowPos(ctypes.c_void_p(h), ctypes.c_void_p(-2), 0, 0, 0, 0, 0x13),
                                          u.ShowWindow(ctypes.c_void_p(h), 0))}
            except Exception:
                return 0
        live = set()
        try:
            live = {w._hwnd_seen for w in self.shell.windows.values()}
        except Exception:
            buglog.caught()
        n = 0
        for h in list(self._ghosts):
            try:
                if h == self._hwnd_seen or h in live or not api["exists"](h):
                    self._ghosts.discard(h)
                    continue
                api["hide"](h)
                n += 1
            except Exception:
                self._ghosts.discard(h)
        return n

    def withdraw(self):
        if EMBED:
            if getattr(self, "_shown", False):
                self.place_forget()
            self._shown = False
        else:
            super().withdraw()
        if getattr(self, "key", None) in OVER and getattr(self, "shell", None) is not None:
            self.shell.dim_hide()
        try:
            self.hide_ghosts()            # 2.89.0: a left-behind copy goes too
        except Exception:
            buglog.caught()

    def _show(self):
        self.deiconify()
        if EMBED:
            self.lift()
            return
        self.note_hwnd(self.hwnd())
        self.own_by_app()
        self.follow_on_top()
        self.lift()

    def own_by_app(self):
        """2.7.2: make the app's window this window's OWNER in Windows itself. Windows always keeps an owned window
        above its owner - whatever is clicked, whatever is "on top". Tk's transient() doesn't do this for borderless
        windows on Windows, so the app's window could come up over them and hide them. Set again every time the window
        shows, in case Tk rebuilt it. -> True when it was (already) set.
        (Also used on other pop-ups - features_page. EMBED: a page is inside the app's window - nothing to do.)"""
        if EMBED and isinstance(self, DeskWindow):
            return True
        if sys.platform != "win32":
            return False
        try:
            import ctypes
            u = ctypes.windll.user32
            u.GetParent.restype = ctypes.c_void_p
            u.GetParent.argtypes = [ctypes.c_void_p]
            u.GetWindow.restype = ctypes.c_void_p
            u.GetWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            setp = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
            setp.restype = ctypes.c_void_p
            setp.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
            me = u.GetParent(self.winfo_id()) or self.winfo_id()
            app = u.GetParent(self.shell.root.winfo_id()) or self.shell.root.winfo_id()
            if not me or not app:
                return False
            if u.GetWindow(me, 4) != app:                  # GW_OWNER
                setp(me, -8, app)                           # GWLP_HWNDPARENT: the owner of a top-level window
            return u.GetWindow(me, 4) == app
        except Exception:
            return False

    def follow_on_top(self):
        """Always on top (Settings): the app's own windows have to be "topmost" too. On Windows a topmost main window
        otherwise sits ABOVE the windows it owns, and they vanish behind it (2.7.1). (EMBED: not for a page.)"""
        if EMBED and isinstance(self, DeskWindow):
            return
        try:
            from .config import SETTINGS
            self.attributes("-topmost", bool(SETTINGS.get("on_top", False)))
        except tk.TclError:
            pass

    def page_fill(self):
        """2.62.0: a page covers the whole main area (2.131.0: Settings sits over it, inset, on a dim layer)."""
        dw, dh = max(MIN_W, self.shell.desk.winfo_width()), max(MIN_H, self.shell.desk.winfo_height())
        if self.key in OVER and EMBED:                   # (round 7 feedback: inset Settings looked like a small window
            self.place_at(0, 0, dw, dh)                   # on a blank dim - inside the app it fills the area like a page)
            return
        if self.key in OVER:
            w, h = max(MIN_W, min(dw - 64, 1240)), max(MIN_H, dh - 48)
            self.place_at((dw - w) // 2, 24, w, h)
            self.shell.dim_show(lift=self.state_ != "open")      # (opening: the dim layer goes on top, then this)
            return
        self.place_at(0, 0, dw, dh)

    def open(self):
        if self.state_ == "open":
            return
        if PAGES:
            self.page_fill()
            self._show()
            self.state_ = "open"
            return
        if self.maxed:
            self.place_at(0, 0, self.shell.desk.winfo_width(), self.shell.desk.winfo_height())
        else:
            self.place_at(*self.shell.fit(self.geo or self.shell.default_geo(self)))
        self._show()
        self.state_ = "open"

    def reposition(self):
        """The app's window moved or changed size: follow it."""
        if self.state_ != "open":
            return
        self.page_fill()

    def minimise(self):
        if PAGES:                                      # 2.62.0: there is nothing under a page - minimize the app
            app = self.shell.app
            if getattr(app, "drawer_eff", lambda: "full")() == "drawer":
                return app.drawer_put_away("minimise")  # drawer build: the Drawer is put away
            try:
                self.shell.root.iconify()
            except tk.TclError:
                pass
            return
        self.geo = self.current_geo()
        self.withdraw()
        self.state_ = "minimised"
        self.shell.after_change(self.key)

    def close(self):
        self.geo = self.current_geo()
        self.withdraw()
        self.state_ = "closed"
        self.shell.after_change(self.key)

    def toggle_max(self):
        if PAGES:
            return
        if self.maxed:
            self.maxed = False
            self.place_at(*(self.geo or self.shell.default_geo(self)))
        else:
            self.geo = self.current_geo()
            self.maxed = True
            self.place_at(0, 0, self.shell.desk.winfo_width(), self.shell.desk.winfo_height())
        self.shell.focus(self.key)
        self.shell.save_layout()


class Shell:
    """Builds the desktop around the app. modules: list of objects with key, title, icon, kind ('module', 'utility',
    'core'), and optionally status() -> True / False / None (running dot for utilities)."""

    def __init__(self, app, root, settings, save):
        self.app, self.root, self.S, self.save = app, root, settings, save
        self.cfg = self.S.setdefault("shell", {})
        self.cfg.setdefault("windows", {})
        self.cfg.setdefault("desktop_icons", False)
        self.cfg.setdefault("launcher", "both" if self.cfg.get("desktop_icons") else "dock")     # 2.0 beta 21
        self.windows, self.modules, self.active = {}, {}, None
        self.tabs = {}                                   # 2.64.0: module key -> its tab bar (listed in the sidebar)
        self.taskbtns = {}
        # ---- layout: taskbar at the bottom, status strip above it, dock on the left, desktop fills the rest
        self.task = GradientBar(root, TASK_H, ("#1c2a47", "#0b1222"))   # 2.62.0: never packed - the sidebar and the status bar replace it
        self.task_inner = tk.Frame(self.task, bg="#111b30")
        self.task.create_window(DOCK_W + 6, TASK_H // 2, window=self.task_inner, anchor="w", tags="inner")
        self.task_right = tk.Frame(self.task, bg="#111b30")
        self.task_right_id = self.task.create_window(0, TASK_H // 2, window=self.task_right, anchor="e")
        self.task.bind("<Configure>", lambda e: self.task.coords(self.task_right_id, e.width - 8, TASK_H // 2), add="+")
        # 2.49.0: Toolkit sits at the left end of the taskbar - where a Start button would be - and opens
        # the Toolkit menu; Settings moved to the top of the dock (a cog). With the dock hidden, Settings shows here too.
        t = self.task
        t.create_rectangle(8, 6, DOCK_W - 8, TASK_H - 6, fill="#3a2a12", outline=C["accent"], tags=("tkbtn", "tkbox"))
        t.create_text(DOCK_W // 2, TASK_H // 2, text="◆  Toolkit", fill="#ffd9a8", font=("Segoe UI", 9, "bold"),
                      tags=("tkbtn", "tktxt"))
        t.tag_bind("tkbtn", "<Button-1>", lambda e: self.toggle_menu())
        t.tag_bind("tkbtn", "<Enter>", lambda e: (t.config(cursor="hand2"), self._paint_tkbtn(True)))
        t.tag_bind("tkbtn", "<Leave>", lambda e: (t.config(cursor=""), self._paint_tkbtn(False)))
        self._paint_tkbtn(False)
        x0 = DOCK_W
        t.create_rectangle(x0, 6, x0 + DOCK_W - 16, TASK_H - 6, fill="#1c2a47", outline="#3d5582",
                           tags=("settings", "setbox"), state="hidden")
        t.create_text(x0 + (DOCK_W - 16) // 2, TASK_H // 2, text="Settings", fill="#cfdaf0",
                      font=("Segoe UI", 9, "bold"), tags=("settings", "settxt"), state="hidden")
        t.tag_bind("settings", "<Button-1>", lambda e: self.open("settings"))
        t.tag_bind("settings", "<Enter>", lambda e: (t.config(cursor="hand2"), t.itemconfigure("setbox", fill="#2c4c8a",
                                                                                              outline=C["accent"])))
        t.tag_bind("settings", "<Leave>", lambda e: (t.config(cursor=""), t.itemconfigure("setbox", fill="#1c2a47",
                                                                                          outline="#3d5582")))
        self.strip = tk.Frame(root, bg=C["bg"])
        self.strip.pack(side="bottom", fill="x")
        if PAGES:                                   # 2.62.0: the status bar: messages, rates, limits | league ... clock
            tk.Frame(root, bg=C["line"], height=1).pack(side="bottom", fill="x")
            self.task_right = tk.Frame(self.strip, bg=C["bg"])
            self.task_right.pack(side="right", padx=(8, 8))
        self.dock = tk.Canvas(root, bg="#0e1522", width=DOCK_W, highlightthickness=0, bd=0)
        self.dock_sep = tk.Frame(root, bg="#3d5582", width=1)
        if hasattr(app, "drawer_strip_build"):      # drawer build: the Drawer strip, across the top, before the sidebar
            app.drawer_strip_build(root)
        from .sidebar import Sidebar
        self.sidebar = Sidebar(self, root)
        self.sidebar.pack(side="left", fill="y")
        self.desk = tk.Canvas(root, bg=C["bg"], highlightthickness=0, bd=0)
        self.desk.pack(side="left", fill="both", expand=True)
        self._wall_img, self._wall_job, self._wall_size = None, None, None
        self.desk.bind("<Configure>", self._desk_resized)
        bind_own_configure(self.root, lambda e: e.widget is self.root and self._follow_soon())
        self.icons = []
        self.orb = self.task                    # 2.49.0: the Toolkit button is on the taskbar canvas (tag "tkbtn")
        if self.sidebar is not None:            # 2.62.0: ... and in the sidebar now
            self.orb = self.sidebar
        self.dock_btns, self.dots, self._dock_hover = {}, {}, None
        self.dock.bind("<Configure>", lambda e: self.draw_dock())
        self.menu = None
        self.clock = None
        self.root.bind_all("<ButtonPress-1>", self._any_click, add="+")
        # 2.10.0: typing that suddenly lands on a bare window (not the box you were typing in) goes back to that box
        self._typing = (None, 0.0)
        self.root.bind_all("<KeyPress>", self._note_typing, add="+")
        from . import themes as _th
        _th.subscribe(self.relook)
        self.root.bind_all("<FocusIn>", self._note_typing, add="+")
        for cls in ("Tk", "Toplevel"):
            self.root.bind_class(cls, "<KeyPress>", self._stray_key, add="+")
        self.root.after(1000, self._tick)
        bind_own_configure(self.root, self._compact_now)
        for seq in ("<Control-k>", "<Control-K>"):                # UI overhaul: Go to anything
            self.root.bind_all(seq, lambda e: (self.goto(), "break")[1], add="+")

    def goto(self):
        """UI overhaul: the Go to anything box (Ctrl+K)."""
        from .goto import GoTo
        if getattr(self, "_goto", None) is None:
            self._goto = GoTo(self.app)
        self._goto.show()

    def where(self, key):
        """UI overhaul: where a page lives - its sidebar group, then the pages above it ("Trade › Price Checks")."""
        from .sidebar import group_of
        chain, k = [], self.modules.get(key)
        k = getattr(k, "parent", None)
        while k and k in self.modules and k not in chain:
            chain.insert(0, k)
            k = getattr(self.modules[k], "parent", None)
        top = chain[0] if chain else key
        group = group_of(top)                  # nav phase 1: "" for Dashboard / Overlay / Settings (not "Tools")
        parts = ([group] if group else []) + [self.modules[c].title for c in chain]
        return " › ".join(parts)

    # ---- 2.10.0: keys that lost their way
    def _paint_tkbtn(self, hover):
        """2.60.0: the Toolkit button follows the theme's accent."""
        from . import themes as _th
        a, bg = C["accent"], C["bg"]
        with _th.raw():
            self.task.itemconfigure("tkbox", fill=_th.mix(a, bg, .62 if hover else .76), outline=a)
            self.task.itemconfigure("tktxt", fill=_th.mix(a, "#ffffff", .55) if not _th.ST.theme.light else _th.mix(a, "#000000", .45))

    def relook(self, _theme=None):
        """2.60.0: after a live theme swap - bars, dock, wallpaper and taskbar draw themselves again."""
        for w in self.windows.values():
            try:
                w.set_active(getattr(w, "_on", False))
            except tk.TclError:
                pass
        for fn in (self.task.paint, lambda: self._paint_tkbtn(False), self.paint_wallpaper, self.draw_dock,
                   self.refresh_taskbar):
            try:
                fn()
            except Exception:
                buglog.caught()
        if self.cfg.get("desktop_icons"):
            try:
                self.draw_icons()
            except Exception:
                buglog.caught()

    def _note_typing(self, e):
        w = e.widget
        try:
            if isinstance(w, tk.Misc) and w.winfo_class() in DeskWindow.TYPING:
                self._typing = (w, time.time())
        except (tk.TclError, AttributeError):
            pass

    def _stray_key(self, e):
        """A key reached a window itself instead of a box in it. Right after you were typing in a box, that's the
        keyboard getting lost (Windows and Tk disagreeing about who has it): hand it back and pass the key on."""
        w, when = self._typing
        if w is None or e.widget is w or time.time() - when > 4 or not e.keysym:
            return None
        try:
            if not w.winfo_exists() or not w.winfo_viewable():
                return None
            top = w.winfo_toplevel()
            if isinstance(top, DeskWindow) and top.state_ != "open":
                return None
            top.focus_force()
            w.focus_force()
            self._typing = (w, time.time())
            w.event_generate("<KeyPress>", keysym=e.keysym, state=e.state, when="tail")
        except tk.TclError:
            return None
        return "break"

    # ---- the wallpaper
    def _desk_resized(self, e):
        self._follow_soon()

    # ---- the windows are real windows (2.0 beta 13): keep them on the desktop area when the app moves / resizes
    # ---- 2.131.0: the dim layer under Settings
    def dim_show(self, lift=True):
        """Cover the page you're on (the main area) with a dim layer; a click on it closes what's over it.
        2.131.5 (issue #234, Linux / Hyprland: "Settings opens as a black page"): no window alpha under XWayland, so
        the layer came out solid black over Settings - on a Wayland desktop there's no layer (Settings has its ✕)."""
        if EMBED:
            return self._dim_embedded(lift)
        if sys.platform.startswith("linux") and os.environ.get("WAYLAND_DISPLAY"):
            return None
        d = getattr(self, "dim", None)
        if d is None:
            d = self.dim = tk.Toplevel(self.root, bg="#000000")
            d.withdraw()
            d.overrideredirect(True)
            if sys.platform != "win32":
                try:
                    d.transient(self.root)
                except tk.TclError:
                    pass
            try:
                d.attributes("-alpha", 0.55)
            except tk.TclError:
                pass
            d.shell = self
            d.bind("<Button-1>", lambda e: self.dim_click())
            d.bind("<Escape>", lambda e: self.dim_click())
        try:
            ox, oy = self.desk_origin()
            d.geometry(f"{max(1, self.desk.winfo_width())}x{max(1, self.desk.winfo_height())}+{ox}+{oy}")
            if lift or d.state() == "withdrawn":
                d.deiconify()
                DeskWindow.own_by_app(d)
                DeskWindow.follow_on_top(d)
                d.lift()
        except tk.TclError:
            pass
        return d

    def _dim_embedded(self, lift=True):
        """EMBED: the dim layer is a frame in the main area too (under Settings, over the page). A frame can't be
        see-through, so it's the theme's background, darkened; Settings covers most of it anyway."""
        from . import themes as _th
        d = getattr(self, "dim", None)
        if d is None:
            d = self.dim = tk.Frame(self.desk, bd=0, highlightthickness=0, cursor="hand2")
            d.bind("<Button-1>", lambda e: self.dim_click())
            self._dim_shown = False
        try:
            with _th.raw():
                d.configure(bg=_th.mix(C["bg"], "#000000", .55))
            if lift or not self._dim_shown:
                d.place(in_=self.desk, x=0, y=0, relwidth=1, relheight=1)
                d.lift()
                self._dim_shown = True
        except tk.TclError:
            pass
        return d

    def dim_hide(self):
        d = getattr(self, "dim", None)
        if d is not None:
            try:
                if EMBED:
                    d.place_forget()
                    self._dim_shown = False
                else:
                    d.withdraw()
            except tk.TclError:
                pass

    def dim_on(self):
        d = getattr(self, "dim", None)
        if EMBED:
            return d is not None and bool(getattr(self, "_dim_shown", False))
        try:
            return d is not None and d.state() != "withdrawn"
        except tk.TclError:
            return False

    def dim_click(self):
        for k in OVER:
            if self.is_open(k):
                self.windows[k].close()

    def desk_origin(self):
        """Where the app's main area starts on screen. 2.135.0 (feedback: moved the app while a price check ran and the
        Price Checks window stayed where it was): on Windows asked of Windows itself - Tk's own numbers can lag behind
        a move (Windows runs its own loop while you drag), so a page placed then landed where the app used to be."""
        r = win_rect(self.desk)
        if r:
            return r[0], r[1]
        try:
            return self.desk.winfo_rootx(), self.desk.winfo_rooty()
        except tk.TclError:
            return 0, 0

    def misplaced(self, w, rect=None):
        """2.135.0: an open window that isn't where the app put it (it was placed while the app moved, or Windows left
        it behind) -> True. rect: its real (left, top, right, bottom) - asked of Windows when not given.
        (EMBED: a page is drawn inside the app's window - it can't be anywhere else.)"""
        if EMBED:
            return False
        g = getattr(w, "_g", None)                   # (where it was last placed - a page, maxed or not)
        if not g:
            return False
        rect = rect if rect is not None else win_rect(w, outer=True)
        if not rect:
            return False
        ox, oy = self.desk_origin()
        return abs(rect[0] - (ox + int(g[0]))) > 3 or abs(rect[1] - (oy + int(g[1]))) > 3

    def _follow_soon(self, _e=None):
        if getattr(self, "_follow_job", None) is None:
            self._follow_job = self.root.after(15, self._follow)
        # 2.10.1: while you drag the app's edge (or Windows snaps it), Windows runs its own loop and the positions Tk
        # reports can be stale, so the windows were put in the wrong place and seemed to vanish. Once it has been
        # still for 0.4 s, every window is placed again from scratch.
        if getattr(self, "_settle_job", None) is not None:
            self.root.after_cancel(self._settle_job)
        self._settle_job = self.root.after(400, self._settle)

    def _settle(self):
        # 2.117.1: not update_idletasks - that runs layout jobs until none are left, and a page that keeps laying
        # itself out again (Ashen Rite on Windows) never let it return: the app stopped responding. after_idle runs
        # once the layout jobs already waiting are done, and the window stays responsive whatever the page does.
        self._settle_job = None
        try:
            self.root.after_idle(self._settle_now)
        except tk.TclError:
            return

    def _settle_now(self):
        self._last_place = None
        self._follow()
        try:
            self.heal()
        except Exception:
            buglog.caught()

    def desk_size(self):
        return max(MIN_W, self.desk.winfo_width()), max(MIN_H, self.desk.winfo_height())

    def _pages_fit_soon(self, _e=None):
        """3.0.6 (dragging the Drawer lagged everywhere but Dashboard - find what Dashboard does
        right): Dashboard is one drawing whose size follows the window immediately and whose contents are drawn again
        40 ms after the size stops changing (dashboard_page.later). Every page now does the same: the main area
        follows the window immediately (cheap), and the open pages - hundreds of parts each, every one a window of its
        own on Windows - are laid out once, 40 ms after the size stops changing, not on every step of a drag."""
        job = getattr(self, "_fit_job", None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except tk.TclError:
                pass
        if self._drag_held():
            # 3.4.1 owner (Measure resizing: "page fixed" is 3-6x faster than "normal"): on Windows one step of a
            # drag takes longer than 40 ms, so the wait above ran out between steps and every step laid the page out.
            # While a mouse button is down (the Drawer's or the window's edge being dragged) the open pages keep their
            # size; they are laid out once, when it is let go.
            self._fit_job = self.root.after(DRAG_POLL_MS, self._drag_poll)
            return
        self._fit_job = self.root.after(40, self._pages_fit)

    def _drag_held(self):
        f = getattr(self.app, "_drawer_mouse_down", None)
        try:
            return bool(f and f())
        except Exception:
            return False

    def _drag_poll(self):
        self._fit_job = None
        if self._drag_held():
            self._fit_job = self.root.after(DRAG_POLL_MS, self._drag_poll)
            return
        self._pages_fit()

    def _pages_fit(self):
        self._fit_job = None
        if getattr(self, "_fit_hold", False):            # (a page held at its size on purpose)
            return
        # 3.4.1: Settings fills the area over the page you were on - that page is laid out when it shows again
        # (after_change, focus), not under Settings on every size change
        over = any(k in OVER and w.state_ == "open" and getattr(w, "_shown", False) for k, w in self.windows.items())
        for k, w in list(self.windows.items()):
            if over and EMBED and k not in OVER:
                w._fit_stale = w.state_ == "open"
                continue
            w._fit_stale = False
            try:
                w.reposition()
            except Exception:
                buglog.caught()

    def _fit_stale_soon(self):
        if any(getattr(w, "_fit_stale", False) for w in self.windows.values()):
            self._pages_fit_soon()

    def _follow(self):
        self._follow_job = None
        org = self.desk_origin()
        size = (self.desk.winfo_width(), self.desk.winfo_height())
        if (org, size) == getattr(self, "_last_place", None):
            return
        self._last_place = (org, size)
        if EMBED:
            self._pages_fit_soon()                       # (3.0.6: like Dashboard - once the size settles)
        else:
            for w in self.windows.values():
                w.reposition()
        try:
            self.check_owners()
            self.monitor_check()
        except Exception:
            buglog.caught()
        if self.menu is not None:
            self._place_menu()
        self.app_follow()

    def monitor_check(self):
        """2.129.3 (feedback: moved the app to another screen and the Wealth page stayed on the first one): when the
        app lands on another monitor, every page window is shown again in its place - Windows may rebuild a window
        that crosses to a screen of another scaling and leave the old one painted where it was - and any copy left
        behind is hidden. -> True when the monitor changed. (EMBED: pages move with the app's window - nothing to do.)"""
        if EMBED:
            return False
        from .style import monitor_rect
        try:
            cx = self.root.winfo_rootx() + self.root.winfo_width() // 2
            cy = self.root.winfo_rooty() + self.root.winfo_height() // 2
        except tk.TclError:
            return False
        mon = monitor_rect(self.root, cx, cy, full=True)
        last, self._monitor = getattr(self, "_monitor", None), mon
        if last is None or mon == last:
            return False
        buglog.record("debug", "app moved to another monitor", "page windows shown again in place")
        for w in self.windows.values():
            try:
                w.check_owner()
                if w.state_ == "open" and not getattr(self, "_all_hidden", False):
                    w.withdraw()                     # (and hide_ghosts)
                    w.reposition()
                    w.deiconify()
                else:
                    w.withdraw()                     # (UI overhaul: a closed page left on the old screen goes too)
                    w.hide_ghosts()
            except tk.TclError:
                pass
        self.restack()
        return True

    def _stray_hide(self, w):
        """UI overhaul (feedback: Farming Strategies stayed on the other monitor after the app moved): every 2 s, a page
        that isn't open but whose window is still on screen is hidden again, with any copy Windows left behind. Pages
        only ever show inside the app. (EMBED: a closed page is simply not placed - see heal.)"""
        if EMBED:
            return
        try:
            shown = w.state() != "withdrawn" and w.winfo_ismapped()
            if not shown and sys.platform == "win32":
                import ctypes
                u = ctypes.windll.user32
                u.GetParent.restype = ctypes.c_void_p
                u.GetParent.argtypes = [ctypes.c_void_p]
                u.IsWindowVisible.argtypes = [ctypes.c_void_p]
                shown = bool(u.IsWindowVisible(u.GetParent(w.winfo_id()) or w.winfo_id()))
            if shown:
                buglog.debug("page window", f"{w.key} was still showing while closed - hidden")
                w.withdraw()
            w.hide_ghosts()
        except Exception:
            buglog.caught()

    def app_follow(self):
        """Pop-ups of the app that sit on the desktop (the what's new card) follow too."""
        fn = getattr(self.app, "whatsnew_follow", None)
        if fn:
            fn()

    def hide_all(self):
        """The app went to the tray / was minimized: its windows go with it."""
        self._all_hidden = True
        if EMBED:                                 # (pages are inside the app's window: they go with it)
            self.close_menu()
            return
        for w in self.windows.values():
            if w.state_ == "open":
                w.withdraw()
        if self.menu is not None:
            self.close_menu()

    def show_all(self):
        """Back from the tray: the windows that were open come back (2.0 beta 17: only after hide_all - showing the
        app's window for any other reason never pops windows up)."""
        if not getattr(self, "_all_hidden", False):
            return
        self._all_hidden = False
        if EMBED:
            self.restack()
            self.app_follow()
            return
        for w in self.windows.values():
            if w.state_ == "open":
                w.reposition()
                w.deiconify()
        self.restack()
        self.app_follow()

    def check_owners(self):
        """2.10.2: any open window whose real window Tk rebuilt gets its owner back (then the stacking order)."""
        if EMBED:
            return False
        changed = False
        for w in self.windows.values():
            if w.state_ == "open":
                changed = w.check_owner() or changed
        if changed:
            self.restack()
        return changed

    def heal(self):
        """2.10.1, every 2 s: a window that is open in the app but hidden by the system (it vanished when the app was
        resized) is shown again, in its place. Not while the app itself is minimized or in the tray.
        EMBED: only the bookkeeping - an open page is placed, a closed one isn't (no OS window to go astray)."""
        if EMBED:
            for w in self.windows.values():
                try:
                    if w.state_ == "open" and w.state() == "withdrawn":
                        w.deiconify()
                        self.restack()
                    elif w.state_ != "open" and w.state() != "withdrawn":
                        buglog.debug("page", f"{w.key} was still placed while closed - hidden")
                        w.withdraw()
                except tk.TclError:
                    pass
            return
        try:
            if getattr(self, "_all_hidden", False) or self.root.state() not in ("normal", "zoomed"):
                return
        except tk.TclError:
            return
        self.check_owners()
        for w in self.windows.values():
            if w.state_ != "open":
                self._stray_hide(w)                          # UI overhaul: a closed page still showing - hide it
                continue
            gone = w.state() == "withdrawn" or not w.winfo_ismapped()
            if not gone:                                     # shown, but off the app's desktop area
                try:
                    ox, oy = self.desk_origin()
                    x, y = w.winfo_rootx() - ox, w.winfo_rooty() - oy
                    dw, dh = self.desk.winfo_width(), self.desk.winfo_height()
                    if dw > 200 and dh > 150 and (x > dw - 40 or y > dh - 20 or x + w.winfo_width() < 40 or y < -20):
                        gone = True
                except tk.TclError:
                    pass
            if not gone and sys.platform == "win32":
                try:
                    import ctypes
                    u = ctypes.windll.user32
                    u.GetParent.restype = ctypes.c_void_p
                    u.GetParent.argtypes = [ctypes.c_void_p]
                    u.IsWindowVisible.argtypes = [ctypes.c_void_p]
                    gone = not u.IsWindowVisible(u.GetParent(w.winfo_id()) or w.winfo_id())
                except Exception:
                    gone = False
            if gone:
                w.reposition()
                w.deiconify()
                w.own_by_app()
                w.follow_on_top()
                w.lift()
            elif self.misplaced(w):                          # 2.135.0: shown, but not where the app put it
                buglog.debug("page window", f"{w.key} put back in place")
                w.reposition()

    def restack(self):
        """Put the open windows back above the app's window, in their stacking order (2.7.1: also after Always on top
        is switched, so they never end up behind the app's own window)."""
        if EMBED:
            self._stack()
            if self.menu is not None:
                try:
                    self.menu.lift()
                except tk.TclError:
                    pass
            keep = getattr(self.app, "keep_on_top", None)
            if keep:
                keep()
            return
        for k in getattr(self, "zorder", []) + [k for k in self.windows if k not in getattr(self, "zorder", [])]:
            w = self.windows.get(k)
            if w is not None and w.state_ == "open":
                if k in OVER and not getattr(self, "_all_hidden", False):
                    self.dim_show()                     # 2.131.0: the dim layer right under Settings
                try:                                    # 2.10.0: an open window that went missing comes back
                    if not getattr(self, "_all_hidden", False) and w.state() == "withdrawn":
                        w.reposition()
                        w.deiconify()
                except tk.TclError:
                    pass
                w.own_by_app()
                w.follow_on_top()
                w.lift()
        if self.menu is not None:
            try:
                self.menu.lift()
            except tk.TclError:
                pass
        keep = getattr(self.app, "keep_on_top", None)
        if keep:
            keep()

    def _stack(self):
        """EMBED: the stacking order inside the main area - the open page, then (if Settings is open) the dim
        layer, then Settings."""
        order = getattr(self, "zorder", [])
        keys = [k for k in order if k in self.windows] + [k for k in self.windows if k not in order]
        over = []
        for k in keys:
            w = self.windows[k]
            if w.state_ != "open":
                continue
            if k in OVER:
                over.append(w)
                continue
            try:
                w.lift()
            except tk.TclError:
                pass
        if over:
            self.dim_show(lift=True)
            for w in over:
                try:
                    w.lift()
                except tk.TclError:
                    pass

    def paint_wallpaper(self):
        self._wall_job = None
        if PAGES:                       # 3.0.6 (owner: an old gradient circle background was still used,
            self.desk.delete("wall")    # and can go): pages cover the area - a plain color
            self._wall_img = None       # under them, nothing to draw again on each resize
            try:
                self.desk.configure(bg=C["bg"])
            except tk.TclError:
                pass
            return
        w, h = max(2, self.desk.winfo_width()), max(2, self.desk.winfo_height())
        if self._wall_size == (w, h, self.cfg.get("wallpaper")):
            return
        self._wall_size = (w, h, self.cfg.get("wallpaper"))
        img = None
        try:
            from PIL import Image, ImageTk
            path = self.cfg.get("wallpaper")
            if path:
                try:
                    src = Image.open(path).convert("RGB")
                    s = max(w / src.width, h / src.height)            # cover the desktop, centered
                    src = src.resize((max(1, int(src.width * s)), max(1, int(src.height * s))), Image.LANCZOS)
                    l, t = (src.width - w) // 2, (src.height - h) // 2
                    img = src.crop((l, t, l + w, t + h))
                except Exception:
                    img = None
            if img is None:                                           # the default: dark, warm glow off-center
                small = Image.new("RGB", (64, 40))
                px = small.load()
                for y in range(40):
                    for x in range(64):
                        d = (((x - 41) / 64) ** 2 + ((y - 14) / 40) ** 2) ** 0.5
                        t = min(1.0, d / 0.75)
                        a = (58, 42, 26) if t < 0.47 else (26, 20, 16)
                        b = (26, 20, 16) if t < 0.47 else (10, 12, 18)
                        k = t / 0.47 if t < 0.47 else (t - 0.47) / 0.53
                        px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))
                img = small.resize((w, h), Image.BICUBIC)
            self._wall_img = ImageTk.PhotoImage(img)
            self.desk.delete("wall")
            self.desk.create_image(0, 0, image=self._wall_img, anchor="nw", tags="wall")
            self.desk.tag_lower("wall")
            if self.cfg.get("desktop_icons"):
                self.draw_icons()
        except Exception:
            self.desk.configure(bg="#0f0f14")

    def set_wallpaper(self, path):
        self.cfg["wallpaper"] = path or None
        self._wall_size = None
        self.save()
        self.paint_wallpaper()

    def advanced_on(self):
        """2.74.0: Settings › Advanced › Show Under the hood (Under the hood, the Mod book) - off by default."""
        return bool(self.S.get("show_advanced"))

    def admin_on(self):
        """2.88.0: a community board admin (tools only they need; 2.114.0: none now - the Listing order lab is gone)."""
        try:
            from . import board as B
            return bool((B.signed_in() or {}).get("admin"))
        except Exception:
            return False

    def visible(self, mod):
        if getattr(mod, "advanced", False) and not self.advanced_on():
            return False
        if getattr(mod, "admin_only", False) and not self.admin_on():
            return False
        shown = getattr(mod, "shown", None)                 # 2.132.6: a page that comes with its switch (Map Profit)
        if callable(shown):
            try:
                if not shown():
                    return False
            except Exception:
                return False
        from . import features as FEAT                      # 2.131.0: Settings › General › Features
        return FEAT.module_on(getattr(mod, "key", ""))

    def listed(self, mod):
        """On the dock, the Toolkit menu and the desktop (hidden ones open from inside other windows; child tools
        (2.33.0) live under their parent - its title bar and indented in the Toolkit menu)."""
        return self.visible(mod) and not getattr(mod, "hidden", False) and not getattr(mod, "parent", None)

    # ---- 2.64.0: a page's own tabs live in the sidebar, under the page (↳), not along its top
    def register_tabs(self, key, bar, home=None):
        """bar: a SegBar or a SegBook whose tabs switch the page's content. Its row is hidden; the sidebar lists the
        tabs under the module and picks them. home (2.65.0): a tab that is the page itself - not listed; a click on
        the page's own row opens it (Regex: Build a search, with ↳ Favorites under it)."""
        self.tabs[key] = bar
        self.tab_homes = getattr(self, "tab_homes", {})
        if home:
            self.tab_homes[key] = home
        top = getattr(bar, "top", None)                 # SegBook: its button row
        if top is not None:
            top.pack_forget()
            bar.bind("<<NotebookTabChanged>>", lambda e: self._tabs_changed(), add="+")
        else:
            bar.pack_forget()
            orig = bar.command
            bar.command = lambda v, f=orig: (f(v) if f else None, self._tabs_changed())
            real_pick = bar.pick

            def pick(opt, notify=True, _p=real_pick):
                _p(opt, notify)
                self._tabs_changed()
            bar.pick = pick

    def _tabs_changed(self):
        self.new_where()
        sb = getattr(self, "sidebar", None)
        if sb is not None:
            sb.redraw()
        if hasattr(self.app, "drawer_tabs"):            # drawer build: the Drawer's tab row follows
            try:
                self.app.drawer_tabs()
            except Exception:
                buglog.caught()

    def set_open_item(self, key, title, under=None):
        """3.3.0 owner: a thing open on one of a page's tabs (a strat, on All Strats) shows as its own row, nested
        under that tab; the tab's row goes back to its list. None: nothing open."""
        items = self.__dict__.setdefault("open_items", {})
        if items.get(key) != (title, under):
            items[key] = (title, under) if title else None
            self._tabs_changed()

    def open_item(self, key):
        return (self.__dict__.get("open_items", {}).get(key) or (None, None))[0]

    def open_under(self, key):
        """The tab the open item sits under (else the page's home tab)."""
        return (self.__dict__.get("open_items", {}).get(key) or (None, None))[1] or \
            getattr(self, "tab_homes", {}).get(key)

    def tab_titles(self, key):
        """The tabs listed under a page (not its home tab); an open item right after the tab it's under."""
        bar = self.tabs.get(key)
        if bar is None:
            return []
        home = getattr(self, "tab_homes", {}).get(key)
        out = [t for t in (bar.titles if hasattr(bar, "titles") else bar.btns) if t != home]
        item = self.open_item(key)
        if item:
            under = self.open_under(key)
            out.insert(out.index(under) + 1 if under in out else 0, item)
        return out

    def tab_home(self, key):
        return getattr(self, "tab_homes", {}).get(key)

    def tab_current(self, key):
        bar = self.tabs.get(key)
        if bar is None:
            return None
        cur = (bar.titles[bar.cur] if bar.cur is not None else None) if hasattr(bar, "titles") else bar.value
        if self.open_item(key) and cur == self.open_under(key):
            return self.open_item(key)
        return cur

    def open_tab(self, key, title):
        """Open the module's page on one of its tabs."""
        with self._side_hold():
            self._open_tab(key, title)

    def _side_hold(self):
        side = getattr(self, "sidebar", None)
        return side.hold() if side is not None else contextlib.nullcontext()

    def _open_tab(self, key, title):
        if title and title == self.open_item(key):            # the open item's own row: show it, keep it open
            self._keep_open_item = True
            try:
                self.open(key)
            finally:
                self._keep_open_item = False
            title = self.open_under(key)
        else:
            self.open(key)
        bar = self.tabs.get(key)
        if bar is None:
            return
        if hasattr(bar, "titles"):
            if title in bar.titles:
                bar.select(bar.titles.index(title))
        elif title in bar.btns:
            bar.pick(title)
        self._tabs_changed()

    def family(self, key):
        """3.3.0 owner: a page, its parent and its siblings - [(key, title)], the parent first under its own row's name.
        The Drawer shows them as the page's tabs, drawer_page.DrawerTabs. One page alone: []."""
        try:
            mod = self.modules.get(key)
            top = getattr(mod, "parent", None) or key
            kids = self.children(top)
            if not kids:
                return []
            own = getattr(self.modules[top], "own_row", None) or self.modules[top].title
            return [(top, own)] + [(c.key, c.title) for c in kids]
        except (KeyError, AttributeError):
            return []

    def children(self, key):
        """2.33.0: the child tools of a module (visible ones, in order)."""
        return [m for m in self.modules.values() if getattr(m, "parent", None) == key and self.visible(m)
                and not getattr(m, "hidden", False)]

    def link_children(self):
        """2.33.0: once every module is registered - each child tool gets a button in its parent's title bar, and
        its window is titled "Parent › Child"."""
        for mod in self.modules.values():
            par = getattr(mod, "parent", None)
            if not par or par not in self.windows:
                continue
            pw, cw = self.windows[par], self.windows[mod.key]
            ptitle = self.modules[par].title
            cw.title = f"{ptitle} › {mod.title}"
            if PAGES:                     # 2.120.0 (UX pass 2): the sidebar lists the children under their parent -
                continue                  # the same buttons in the page's title bar were a second way to the same place
            b = pw.add_child(f"{mod.icon} {mod.title}", lambda k=mod.key: self.open(k))
            b._mod = mod
        self.paint_children()

    def paint_children(self):
        """Child tools show only while their page is shown."""
        for w in self.windows.values():
            for b, item in getattr(w, "child_btns", []):
                on = self.visible(b._mod) if hasattr(b, "_mod") else True
                w.bar.itemconfigure(item, state="normal" if on else "hidden")
                b._off = not on
            w._bar_resized()

    def set_advanced(self, on):
        """2.74.0: Under the hood and the Mod book shown or not (they keep working either way)."""
        self.S["show_advanced"] = bool(on)
        self.save()
        if not on:
            for k, m in self.modules.items():
                if getattr(m, "advanced", False) and self.windows[k].state_ != "closed":
                    self.windows[k].close()
        self.draw_dock()
        self.make_task_dots()
        if self.cfg.get("desktop_icons"):
            self.draw_icons()
        self.refresh_taskbar()
        self.paint_children()

    def features_changed(self):
        """2.131.0: a feature was turned on or off - its pages leave (or come back to) the menu."""
        self.save()
        for k, m in self.modules.items():
            if not self.visible(m) and self.windows[k].state_ != "closed":
                self.windows[k].close()
        self.draw_dock()
        self.make_task_dots()
        if self.cfg.get("desktop_icons"):
            self.draw_icons()
        self.refresh_taskbar()
        self.paint_children()

    # ---- modules
    def register(self, mod):
        """Give a module its window and its dock button. -> the window's body (where the module draws)."""
        self.modules[mod.key] = mod
        title = mod.title + ("  (BETA)" if is_beta(mod) else "")
        win = DeskWindow(self, mod.key, title, mod.icon, utility=mod.kind == "utility")
        win.title = mod.title
        self.windows[mod.key] = win
        saved = self.cfg["windows"].get(mod.key) or {}
        win.geo = saved.get("geo")
        win.maxed = bool(saved.get("max"))
        if mod.kind in TILE:
            self.dock_btns[mod.key] = None              # drawn by draw_dock
            if mod.kind == "utility":
                self.dots[mod.key] = None
        return win.body

    # ---- the dock: the orb, then desktop-style icons (tile + name) for every module and utility, Settings at the bottom
    def draw_dock(self):
        if self.sidebar is not None:                # 2.62.0: the sidebar is the launcher
            self.sidebar.redraw()
            return
        d = self.dock
        d.delete("all")
        H = max(200, d.winfo_height())
        cx = DOCK_W // 2
        # 2.49.0: Settings at the top of the dock - a cog (the Toolkit menu is on the taskbar, like a Start button)
        t = 44
        self._round_rect(d, cx - t // 2 + 1, 10, cx + t // 2 + 1, 10 + t + 2, 10, fill="#05080e", outline="",
                         tags=("settings",))
        self._orb_tile = self._round_rect(d, cx - t // 2, 8, cx + t // 2, 8 + t, 10, fill="#1c2a47", outline="#3d5582",
                                          width=1, tags=("settings",))
        from . import gearicon                          # (UI overhaul: drawn - the ⚙ glyph looked like a flower)
        gearicon.draw(d, cx, 8 + t // 2, 26, "#cfdaf0", tags=("settings",))
        d.create_text(cx, 8 + t + 11, text="Settings", fill="#cfdaf0", font=("Segoe UI", 8, "bold"), tags=("settings",))
        d.create_line(10, 8 + t + 24, DOCK_W - 10, 8 + t + 24, fill="#26365a")
        d.tag_bind("settings", "<Button-1>", lambda e: self.open("settings"))
        d.tag_bind("settings", "<Enter>", lambda e: (d.config(cursor="hand2"),
                                                     d.itemconfigure(self._orb_tile, fill="#2c4c8a", outline=C["accent"])))
        d.tag_bind("settings", "<Leave>", lambda e: (d.config(cursor=""),
                                                     d.itemconfigure(self._orb_tile, fill="#1c2a47", outline="#3d5582")))
        for k in list(self.dock_btns):
            self.dock_btns[k] = None
        for k in list(self.dots):
            self.dots[k] = None
        groups = [(k, [m for m in self.modules.values() if m.kind == k and self.listed(m)]) for k, _l in KINDS]
        n = sum(len(g) for _, g in groups)
        top, bottom = 84, 10                                     # 2.0 beta 15: Settings moved to the taskbar
        avail = H - top - bottom - 22 * len(groups)
        per = avail / max(1, n)
        labels = per >= 50
        tile = int(max(22, min(48, per - (24 if labels else 6))))
        step = tile + (24 if labels else 6)
        y = top
        for kind, mods in groups:
            if not mods:
                continue
            d.create_text(cx, y + 9, text=dict(KINDS)[kind], fill=C["steel"],
                          font=("Segoe UI", 9, "bold"))
            y += 22
            for m in mods:
                self._dock_item(m, cx, y, tile, labels)
                y += step
        self.paint_dock()
        self.refresh_dots()

    def app_icon(self, factor):
        """The app's .ico picture, made smaller (kept, or Tk forgets it)."""
        cache = self.__dict__.setdefault("_icons", {})
        if factor not in cache:
            try:
                cache[factor] = self.app.icon_img.subsample(factor, factor)
            except Exception:
                cache[factor] = None
        return cache[factor]

    @staticmethod
    def _round_rect(c, x0, y0, x1, y1, r, **kw):
        from . import themes as _th                 # rule 24: smooth corners (soft.py), one item as before
        return _th.round_rect(c, x0, y0, x1, y1, r, **kw)

    def _dock_item(self, m, cx, y, tile, labels):
        d = self.dock
        tag = "dk_" + m.key
        util = m.kind == "utility"
        fill, _hover, edge, gloss = TILE.get(m.kind, TILE["module"])
        x0, x1 = cx - tile // 2, cx + tile // 2
        self._round_rect(d, x0 + 1, y + 2, x1 + 1, y + tile + 2, 9, fill="#05080e", outline="", tags=(tag,))   # shadow
        t = self._round_rect(d, x0, y, x1, y + tile, 9, fill=fill, outline=edge, width=1, tags=(tag, tag + "_tile"))
        d.create_line(x0 + 7, y + 2, x1 - 7, y + 2, fill=gloss, tags=(tag,))          # gloss
        d.create_text(cx, y + tile // 2, text=m.icon, font=("Segoe UI Emoji", max(11, int(tile * 0.42))),
                      fill="#ffffff", tags=(tag,))
        if labels:
            d.create_text(cx, y + tile + 11, text=m.short or m.title if len(m.title) > 13 else m.title,
                          fill="#eef3ff", font=("Segoe UI", 9), width=DOCK_W - 6, tags=(tag, tag + "_lbl"))
        self.dock_btns[m.key] = t
        if is_beta(m):                                   # Labs or beta (2.38.0): a small BETA tag
            d.create_rectangle(x0 - 2, y + tile - 11, x0 + 22, y + tile - 1, fill=C["accent"], outline="", tags=(tag,))
            d.create_text(x0 + 10, y + tile - 6, text="BETA", fill="#1a1206", font=("Segoe UI", 6, "bold"), tags=(tag,))
        if util:
            self.dots[m.key] = d.create_oval(x1 - 9, y + 3, x1 - 2, y + 10, fill="#3b4a66", outline="#0e1522",
                                             tags=(tag,))
        d.tag_bind(tag, "<Button-1>", lambda e, k=m.key: self.open(k))
        d.tag_bind(tag, "<Enter>", lambda e, mm=m: self._dock_enter(mm))
        d.tag_bind(tag, "<Leave>", lambda e, mm=m: self._dock_leave(mm))

    def _dock_enter(self, m):
        self._dock_hover = m.key
        self.dock.config(cursor="hand2")
        self.paint_dock()
        if getattr(m, "blurb", ""):
            self.app._say(f"{m.title}: {m.blurb}", 4)

    def _dock_leave(self, m):
        if self._dock_hover == m.key:
            self._dock_hover = None
        self.dock.config(cursor="")
        self.paint_dock()

    def paint_dock(self):
        """Tile colors: lighter under the mouse, an orange edge while its window is open."""
        if self.sidebar is not None:
            self.sidebar.redraw()
            return
        d = self.dock
        for k, t in self.dock_btns.items():
            if t is None:
                continue
            fill, hover, edge, _g = TILE.get(self.modules[k].kind, TILE["module"])
            w = self.windows.get(k)
            opened = w is not None and w.state_ != "closed"
            d.itemconfigure(t, fill=hover if self._dock_hover == k else fill, outline=C["accent"] if opened else edge,
                            width=2 if opened else 1)
            d.itemconfigure("dk_" + k + "_lbl", fill="#ffffff" if opened else "#cfdaf0")

    def finish(self):
        """After every module is registered: open the windows that were open last time (Price checks the first time)."""
        try:
            self.root.update_idletasks()                          # so the desktop has its real size for new windows
        except Exception:
            buglog.caught()
        saved = self.cfg["windows"]
        opened = [k for k, v in saved.items() if v.get("open") and k in self.windows and self.visible(self.modules[k])]
        if not opened:
            opened = ["pricecheck"] if "pricecheck" in self.windows else list(self.windows)[:1]
        order = sorted(opened, key=lambda k: saved.get(k, {}).get("z", 0))
        if PAGES:                                   # 2.62.0: the page you were on last time
            page = "dashboard" if "dashboard" in self.windows else self.cfg.get("page")   # UI overhaul: start home
            order = [page if page in self.windows and self.visible(self.modules[page]) else order[-1]]
        for k in order:
            self.open(k, save=False)
        for k, v in saved.items():
            if v.get("min") and k in opened:
                self.windows[k].state_ = "minimised"
        self.refresh_taskbar()
        self.draw_dock()
        if self.cfg.get("desktop_icons"):
            self.root.after(300, self.draw_icons)

    def fit(self, g):
        """Keep a saved window on the desktop (the screen or the app window may be smaller than last time)."""
        x, y, w, h = [int(v) for v in g]
        dw, dh = self.desk.winfo_width(), self.desk.winfo_height()
        if dw < 200 or dh < 150:
            return [x, y, w, h]
        w, h = max(MIN_W, min(w, dw)), max(MIN_H, min(h, dh))
        x = min(max(x, 0), max(0, dw - w))                     # on the desktop, never over the dock / taskbar
        y = min(max(y, 0), dh - 40)
        if y + h > dh:                                            # keep the bottom (and its resize edge) reachable
            y = max(0, dh - h)
            h = min(h, dh - y)
        return [x, y, w, h]

    def default_geo(self, win):
        dw, dh = max(800, self.desk.winfo_width()), max(500, self.desk.winfo_height())
        n = list(self.windows).index(win.key)
        if win.key in ("checks", "pricecheck"):
            return [16, 12, dw - 40, dh - 30]
        w, h = (min(1000, dw - 60), min(640, dh - 40)) if win.utility is False else (min(700, dw - 80), min(740, dh - 30))
        return [30 + 26 * (n % 6), 20 + 22 * (n % 6), w, h]

    # ---- open / focus
    def open(self, key, save=True):
        with self._side_hold():
            self._open(key, save)

    @staticmethod
    def _note_tool(name):
        from .online import usagestats_send as USS        # Usage Statistics, if its switch is on
        USS.note("tools", name)

    def _open(self, key, save=True):
        if key == "chat":                          # 2.27.0: Chat commands is a tab in Settings now
            self.app.open_settings_tab("Chat commands")
            return
        if key == "notes" and hasattr(self.app, "notes_open"):   # 2.44.0: on the overlay; 2.114.0: the note itself
            self.app.notes_open()
            self._note_tool("Notes")
            return
        if key == "calc" and hasattr(self.app, "calc_ov_toggle"):  # 2.74.0: the calculator is over the game now
            self.app.calc_ov_toggle(True)
            self._note_tool("Calculator")
            return
        if key in PC_TABS and "pricecheck" in self.windows:       # 3.3.0: Favorites is a Price Checks tab, Market Insights
            self.open_tab("pricecheck", PC_TABS[key])             # too since 25 Dec 2026 (owner)
            return
        if key == "ratemods" and hasattr(self.app, "rm_open"):    # owner, 25 Dec 2026: Mod Lab is in Settings now
            self.app.rm_open()
            return
        if key in OLD_TABS and "stats" in self.windows:    # A54: Map Profit, Play Time and the Boss Ledger are Stats
            self.open_tab("stats", OLD_TABS[key])           # tabs now (an old saved page, link or button)
            return
        if key == "ovset" and "tracker" in self.windows:   # nav phase 2: that page is gone - the Overlay page's tabs
            self.app.ovh_open("Helpers")                   # (an old saved page or link)
            return
        win = self.windows.get(key)
        if not win:
            return
        if getattr(self.modules[key], "advanced", False) and not self.advanced_on():
            self.app._say(f"{self.modules[key].title} is an advanced tool: Settings › Advanced › Show Under the Hood.", 8)
            return
        if getattr(self.modules[key], "admin_only", False) and not self.admin_on():
            self.app._say(f"{self.modules[key].title} is for community board admins.", 8)
            return
        if not self.visible(self.modules[key]):            # 2.131.0: its feature is off
            self.app._say(f"{self.modules[key].title} is off: turn it on in Settings › Features.", 8)
            return
        if PAGES and key not in OVER:                       # 2.62.0: one page at a time (2.131.0: Settings
            for k, w in self.windows.items():               # opens over it)
                if k != key and w.state_ != "closed":
                    w.geo = w.current_geo()
                    w.withdraw()
                    w.state_ = "closed"
        self.app._pc_open_later = False           # A157: the page asked for now, not Price Checks once the app has the keyboard
        win.open()
        self.focus(key)
        self._opened_at = time.time()             # a click that opened this window mustn't bring its own window back on top
        mod = self.modules.get(key)
        if mod is not None and hasattr(mod, "on_show"):
            try:
                mod.on_show()
            except Exception:
                buglog.caught()
        try:                                      # 2.135.0: opened while the app moved - a look once it's still
            self.root.after(600, self.heal)
        except tk.TclError:
            pass
        if key == "wealth" and hasattr(self.app, "wealth_first_open"):      # 2.3.0: the setup guide, once
            self.app.root.after(400, self.app.wealth_first_open)
        self.close_menu()
        if save:
            self.save_layout()
            from .online import usagestats_send as USS    # Usage Statistics: a page you opened, not one restored
            USS.note("pages", getattr(self.modules.get(key), "title", ""))

    def focus(self, key):
        win = self.windows.get(key)
        if not win or win.state_ != "open":
            return
        self.zorder = [k for k in getattr(self, "zorder", []) if k != key] + [key]
        if getattr(win, "_fit_stale", False):
            self._pages_fit_soon()
        if EMBED:
            self._stack()                                   # (Settings stays over the page under it)
        else:
            win.own_by_app()
            win.follow_on_top()
            win.lift()
        if self.menu is not None:
            self.menu.lift()
        keep = getattr(self.app, "keep_on_top", None)         # e.g. the welcome card on the first start
        if keep:
            keep()
        toasts = getattr(self.app, "toasts", None)            # 2.35.0: toasts stay above every window
        if toasts is not None:
            toasts._lift_soon()
        if self.active != key:
            if self.active in self.windows:
                self.windows[self.active].set_active(False)
            self.active = key
            win.set_active(True)
            self.app.on_focus_module(key)
        self.refresh_taskbar()
        self.new_where()

    def new_where(self):
        """3.0.0: the page and tab you're on now, for the NEW chips (newchip.at: a new feature living here counts as
        opened)."""
        try:
            from . import newchip
            key = self.active
            if key == "settings":
                nb = getattr(self.app, "set_nb", None)
                tab = nb.titles[nb.cur] if nb is not None and nb.cur is not None else None
            else:
                tab = self.tab_current(key) if key else None
            newchip.at(key, tab)
        except Exception:
            buglog.caught()

    def _any_click(self, e):
        """A click anywhere inside a window brings that window to the front."""
        w = e.widget
        if w is not self._typing[0]:
            self._typing = (None, 0.0)          # clicked somewhere else: keys there are meant for there
        try:                                    # 2.10.1: a grab left behind (a closed drop-down) shuts every other
            g = self.root.grab_current()        # window out of clicks and keys; let it go
            if g is not None and not g.winfo_viewable():         # (an open drop-down's own grab is left alone)
                g.grab_release()
        except (tk.TclError, KeyError, AttributeError):
            pass
        if self.menu is not None:                                 # a click outside the Toolkit menu closes it
            try:
                inside, p = False, w
                while p is not None:
                    if p is self.menu or p is self.orb:
                        inside = True
                        break
                    p = p.master
                if not inside:
                    self.close_menu()
            except Exception:
                buglog.caught()
        try:
            while w is not None and not isinstance(w, DeskWindow):
                w = w.master
        except Exception:
            return
        if isinstance(w, DeskWindow) and w.key != self.active:
            self.click_focus(w.key)

    def click_focus(self, key):
        """A click anywhere in a window brings it forward - unless that click just opened another window."""
        if time.time() - getattr(self, "_opened_at", 0) < 0.3:
            return
        self.focus(key)

    def after_change(self, key):
        self._fit_stale_soon()                                    # (a page that was under Settings: its size now)
        if self.active == key:
            self.active = None
            order = getattr(self, "zorder", [])
            nxt = next((k for k in reversed(order) if k in self.windows and self.windows[k].state_ == "open"), None)
            if nxt:                                               # the window that was under it comes forward
                self.focus(nxt)
            elif PAGES:                                           # 2.62.0: the page you were on before comes back
                back = next((k for k in reversed(order) if k != key and k in self.windows
                             and self.visible(self.modules[k])), "pricecheck" if key != "pricecheck" else None)
                if back:
                    self.open(back, save=False)
        self.refresh_taskbar()
        self.save_layout()

    def is_open(self, key):
        w = self.windows.get(key)
        return bool(w and w.state_ == "open")

    def save_layout(self):
        out = {}
        for k, w in self.windows.items():
            out[k] = {"geo": w.current_geo() if w.state_ == "open" else w.geo, "max": w.maxed,
                      "open": w.state_ in ("open", "minimised"), "min": w.state_ == "minimised",
                      "z": (getattr(self, "zorder", []).index(k) + 1 if k in getattr(self, "zorder", []) else 1)
                      if w.state_ == "open" else 0}
        self.cfg["windows"] = out
        page = self.active
        if page in OVER:                                  # 2.131.0: the page under Settings is the one you're on
            page = next((k for k in reversed(getattr(self, "zorder", [])) if k not in OVER and self.is_open(k)), None)
        if page:
            self.cfg["page"] = page
        self.save()

    # ---- taskbar
    def refresh_taskbar(self):
        if self.dock_btns or self.sidebar is not None:
            self.paint_dock()
        if PAGES:
            return
        for b in list(self.taskbtns.values()):
            b.destroy()
        self.taskbtns = {}
        for k, w in self.windows.items():
            if w.state_ == "closed":
                continue
            on = k == self.active and w.state_ == "open"
            b = tk.Label(self.task_inner, text=f"{w.icon} {w.title}", bg="#2c4c8a" if on else "#22345a",
                         fg="#ffffff" if w.state_ == "open" else C["muted"], padx=8, pady=4, cursor="hand2",
                         highlightthickness=1, highlightbackground=C["accent"] if on else "#3d5582", font=("Segoe UI", 9))
            b.pack(side="left", padx=4)
            b.bind("<Button-1>", lambda e, kk=k: self.task_click(kk))
            self.taskbtns[k] = b

    def task_click(self, key):
        w = self.windows[key]
        if w.state_ == "open" and self.active == key:
            w.minimise()
        else:
            self.open(key)

    def add_status(self, widget):
        """Modules / the core can put small status widgets on the right of the taskbar."""
        widget.pack(in_=self.task_right, side="left", padx=4)

    def refresh_dots(self):
        for k, d in self.dots.items():
            mod = self.modules[k]
            st = None
            try:
                st = mod.status() if hasattr(mod, "status") else None
            except Exception:
                st = None
            col = {True: C["green"], False: "#3b4a66", None: "#3b4a66", "warn": C["orange"]}.get(st, "#3b4a66")
            if d is not None:
                self.dock.itemconfigure(d, fill=col)
        if hasattr(self, "task_dots"):
            for k, (lab, mod) in self.task_dots.items():
                try:
                    st = mod.status()
                except Exception:
                    st = None
                lab.config(fg=C["green"] if st is True else C["orange"] if st == "warn" else "#5a6a88")

    def make_task_dots(self):
        old = getattr(self, "_task_dot_frame", None)
        if old is not None:
            for w in old.winfo_children():
                w.destroy()
            f = old
        else:
            f = tk.Frame(self.task_right, bg=self.task_right["bg"])
            self._task_dot_frame = f
        self.task_dots = {}                  # 2.97.3: no "● Overlay" on the taskbar - the sidebar's dot shows it
        if old is not None:
            return
        f.pack(side="left", padx=8)
        # 3.3.0 owner: the clock's background is the bar's own, in every theme
        self.clock = tk.Label(self.task_right, text="", bg=self.task_right["bg"], fg=C["text"],
                              font=("Segoe UI", 9, "bold"),
                              justify="right")
        self.clock.pack(side="left", padx=(8, 2))

    def _tick(self):
        try:
            if self.clock is not None:
                self.clock.config(text=clock_text())
            self.refresh_dots()
            if self.sidebar is not None:                         # (the utilities' running dots)
                self.sidebar.redraw()
                self._compact_now()
        except Exception:
            buglog.caught()
        try:
            self.heal()
        except Exception:
            buglog.caught()
        self.root.after(2000, self._tick)

    def _compact_now(self, e=None):
        """The sidebar's rail or full width for the window's width - 3.0.6 (Price Checks feedback: the listings jumped
        1-2 s after a resize): immediately on a resize, not only on the 2 s tick."""
        if e is not None and e.widget is not self.root:
            return
        if getattr(self, "sidebar", None) is None:
            return
        try:
            look = getattr(self.app, "drawer_look_on", None)       # the Drawer: always the rail
            self.sidebar.set_compact(bool(look and look()) or self.root.winfo_width() < 1100)
        except Exception:
            buglog.caught()

    # ---- the Toolkit menu
    def toggle_menu(self):
        if self.menu is not None:
            self.close_menu()
        else:
            self.open_menu()

    def close_menu(self):
        if self.menu is not None:
            self.menu.destroy()
            self.menu = None
            if self.sidebar is not None:
                self.sidebar.redraw()

    def _place_menu(self):
        if self.menu is not None:
            try:                                    # 2.69.1: tall enough for its lists and both footer rows
                self.menu.update_idletasks()
                need = max(560, self.menu.winfo_reqheight())
            except tk.TclError:
                need = 560
            h = min(need, self.desk.winfo_height() - 10)
            ox, oy = self.menu_origin()
            self.menu.geometry(f"430x{h}+{ox}+{oy}")

    def menu_origin(self):
        """2.98.2 (feedback: on two monitors the Toolkit menu sometimes opened on the main one): the desk's corner -
        read fresh - and kept on the monitor the app is on (never 0, 0 of the main monitor because a position
        wasn't known yet)."""
        try:
            self.root.update_idletasks()
        except tk.TclError:
            pass
        ox, oy = self.desk_origin()
        try:
            rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        except tk.TclError:
            rx, ry = ox, oy
        if (ox, oy) == (0, 0) and (rx, ry) != (0, 0):
            ox, oy = rx, ry
        mon = monitor_of(self.root)
        if mon:
            l, t, r, b = mon
            ox = min(max(ox, l), max(l, r - 430))
            oy = min(max(oy, t), max(t, b - 200))
        return ox, oy

    def open_menu(self):
        P1 = C["panel"]
        m = tk.Toplevel(self.root, bg=P1, highlightthickness=1, highlightbackground="#3d5582")
        m.withdraw()                                  # 2.98.2: shown only once it's in place (not at 0, 0 first)
        m.overrideredirect(True)
        try:
            m.transient(self.root)
        except tk.TclError:
            pass
        self.menu = m
        self._place_menu()
        m.lift()
        head = GradientBar(m, 62, TITLE_ON, kind="title")
        head.pack(fill="x")
        tk.Frame(m, height=2, bg=C["accent"]).pack(fill="x")
        if self.app_icon(2) is not None:
            head.create_image(31, 31, image=self.app_icon(2))
        from . import themes as _th
        with _th.raw():
            tc = _th.bar_text("title")
            head.create_text(62, 22, text="StashOfExile2", anchor="w", fill=tc, font=(_th.head_font(), 15, "bold"))
            head.create_text(62, 44, text=self.app.menu_subtitle(), anchor="w", fill=_th.mix(tc, _th.ST.C["muted"], .45),
                             font=("Segoe UI", 9))
        q = tk.StringVar()
        e = fieldmark.nolinks(
            tk.Entry(m, textvariable=q, bg="#0b1222", fg=C["text"], insertbackground=C["text"], relief="flat",
                     highlightthickness=1, highlightbackground=C["line"], font=("Segoe UI", 10)))
        _cleanguard.free(e)        # 3.3.0: a search
        e.pack(fill="x", padx=8, pady=8, ipady=4)
        e.insert(0, "")
        cols = tk.Frame(m, bg=P1)
        cols.pack(fill="both", expand=True, padx=8)
        lists = {}
        colf = [tk.Frame(cols, bg=P1), tk.Frame(cols, bg=P1)]
        for c in colf:
            c.pack(side="left", fill="both", expand=True, padx=4)
        for kind, label in KINDS:
            c = tk.Frame(colf[1 if kind == "utility" else 0], bg=P1)
            c.pack(fill="x", pady=(0, 8))
            tk.Label(c, text=label, bg=P1, fg=C["steel"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
            lists[kind] = c

        def fill(*_a):
            for c in lists.values():
                for w in c.winfo_children()[1:]:
                    w.destroy()
            words = q.get().strip().lower()
            def hit(mod):
                return not words or words in (mod.title + " " + getattr(mod, "blurb", "")).lower()

            for k, mod in self.modules.items():
                if mod.kind not in lists or not self.listed(mod):
                    continue
                kids = [c for c in self.children(k) if hit(c)]
                if not hit(mod) and not kids:
                    continue
                st = mod.status() if hasattr(mod, "status") else None
                dot = ("● " if mod.kind == "utility" else "")
                row = tk.Label(lists[mod.kind], text=f"{dot}{mod.icon}  {mod.title}" + ("  ·beta" if is_beta(mod) else ""), bg=P1, anchor="w", padx=8, pady=8,
                               fg=C["text"], cursor="hand2", font=("Segoe UI", 10))
                if mod.kind == "utility":
                    row.config(fg=C["green"] if st is True else C["text"])
                row.pack(fill="x")
                row.bind("<Enter>", lambda ev, r=row: r.config(bg=C["sel"]))
                row.bind("<Leave>", lambda ev, r=row: r.config(bg=P1))
                row.bind("<Button-1>", lambda ev, kk=k: self.open(kk))
                for c in kids:                          # 2.33.0: its child tools, indented under it
                    sub = tk.Label(lists[mod.kind], text=f"↳  {c.icon}  {c.title}" + ("  ·beta" if is_beta(c) else ""),
                                   bg=P1, anchor="w", padx=24, pady=4, fg=C["muted"], cursor="hand2", font=("Segoe UI", 9))
                    sub.pack(fill="x")
                    sub.bind("<Enter>", lambda ev, r=sub: r.config(bg=C["sel"], fg=C["text"]))
                    sub.bind("<Leave>", lambda ev, r=sub: r.config(bg=P1, fg=C["muted"]))
                    sub.bind("<Button-1>", lambda ev, kk=c.key: self.open(kk))
                    for g in self.children(c.key):     # 2.74.0: one level deeper (Under the hood › Mod book)
                        s2 = tk.Label(lists[mod.kind], text=f"      ↳  {g.icon}  {g.title}", bg=P1, anchor="w", padx=24,
                                      pady=4, fg=C["muted"], cursor="hand2", font=("Segoe UI", 9))
                        s2.pack(fill="x")
                        s2.bind("<Enter>", lambda ev, r=s2: r.config(bg=C["sel"], fg=C["text"]))
                        s2.bind("<Leave>", lambda ev, r=s2: r.config(bg=P1, fg=C["muted"]))
                        s2.bind("<Button-1>", lambda ev, kk=g.key: self.open(kk))
        q.trace_add("write", fill)
        fill()
        foot = tk.Frame(m, bg=P1, highlightthickness=0)
        foot.pack(fill="x", side="bottom", padx=8, pady=8, before=cols)   # 2.69.1: gets its room before the lists
        # 2.69.1: two rows of even buttons, so none is cut off in a narrow Toolkit
        btns = (("Settings", lambda: self.open("settings")), ("✦ What's new", lambda: self.app.show_whatsnew(True)),
                ("➜ Run setup again", lambda: self.app.features_picker()),
                ("⟳ Check for updates", self.app.check_updates), ("✕ Quit", self.app.on_close))
        self.menu_foot_btns = []
        for i, (text, cmd) in enumerate(btns):
            r, col = divmod(i, 3)
            b = tk.Label(foot, text=text, bg="#0b1222", fg=C["text"], padx=8, pady=4, cursor="hand2",
                         highlightthickness=1, highlightbackground=C["line"])
            b.grid(row=r, column=col if i < 3 else (0 if i == 3 else 2), columnspan=2 if i == 3 else 1,
                   sticky="ew", padx=(0 if col == 0 else 4, 0) if i < 3 else ((0, 0) if i == 3 else (4, 0)),
                   pady=(0, 4) if r == 0 else 0)
            b.bind("<Button-1>", lambda ev, c=cmd: (self.close_menu(), c()))
            self.menu_foot_btns.append(b)
        for col in range(3):
            foot.columnconfigure(col, weight=1, uniform="foot")
        self._place_menu()
        m.deiconify()
        m.lift()
        e.focus_set()
        e.bind("<Escape>", lambda ev: self.close_menu())
        e.bind("<Return>", lambda ev: self._menu_enter(q.get()))

    def _menu_enter(self, words):
        words = words.strip().lower()
        for k, mod in self.modules.items():
            if mod.kind in TILE and (self.listed(mod) or getattr(mod, "parent", None) and self.visible(mod)) \
                    and (not words or words in mod.title.lower()):
                self.open(k)
                return

    # ---- optional desktop icons (Settings)
    LAUNCHERS = (("dock", "Dock on the left"), ("icons", "Icons on the desktop"), ("both", "Both"))

    def set_launcher(self, mode):
        """2.0 beta 21: how you open things - the dock, desktop icons, or both (one of them is always there)."""
        if PAGES:                                   # 2.62.0: the sidebar is always there; no desktop to put icons on
            self.cfg["desktop_icons"] = False
            return
        mode = mode if mode in dict(self.LAUNCHERS) else "dock"
        self.cfg["launcher"] = mode
        self.cfg["desktop_icons"] = mode in ("icons", "both")
        dock = mode in ("dock", "both")
        if dock and not self.dock.winfo_ismapped():
            self.dock.pack(side="left", fill="y", before=self.desk)
            self.dock_sep.pack(side="left", fill="y", before=self.desk)
        elif not dock:
            self.dock.pack_forget()
            self.dock_sep.pack_forget()
        state = "hidden" if dock else "normal"
        self.task.itemconfigure("settings", state=state)          # 2.49.0: Settings joins Toolkit on the taskbar
        self.task.coords("inner", DOCK_W + 6 + (0 if dock else DOCK_W - 10), TASK_H // 2)
        self.save()
        self.draw_icons()

    def draw_icons(self):
        """Optional desktop icons (Settings): the same tiles as the dock, bigger, in columns from the top left."""
        d = self.desk
        d.delete("dicon")
        self.icons = []
        if not self.cfg.get("desktop_icons"):
            return
        H = max(300, d.winfo_height())
        tile, colw, step = 54, 100, 96
        x, y = 14 + colw // 2, 14
        for kind, _label in KINDS:
            for k, mod in self.modules.items():
                if mod.kind != kind or not self.listed(mod):
                    continue
                if y + step > H:
                    x, y = x + colw, 14
                tag = "di_" + k
                fill, hover, edge, gloss = TILE[kind]
                x0, x1 = x - tile // 2, x + tile // 2
                self._round_rect(d, x0 + 2, y + 3, x1 + 2, y + tile + 3, 11, fill="#020305", outline="", tags=("dicon", tag))
                t = self._round_rect(d, x0, y, x1, y + tile, 11, fill=fill, outline=edge, width=1, tags=("dicon", tag))
                d.create_line(x0 + 8, y + 2, x1 - 8, y + 2, fill=gloss, tags=("dicon", tag))
                d.create_text(x, y + tile // 2, text=mod.icon, font=("Segoe UI Emoji", 22), fill="#ffffff", tags=("dicon", tag))
                for dx, col in ((1, "#000000"), (0, "#f2f6ff")):        # label with a shadow, readable on any wallpaper
                    d.create_text(x + dx, y + tile + 13 + dx, text=mod.title, fill=col, font=("Segoe UI", 9),
                                  width=colw - 8, justify="center", tags=("dicon", tag))
                d.tag_bind(tag, "<Button-1>", lambda e, kk=k: self.open(kk))
                d.tag_bind(tag, "<Enter>", lambda e, it=t, hv=hover: (d.config(cursor="hand2"), d.itemconfigure(it, fill=hv)))
                d.tag_bind(tag, "<Leave>", lambda e, it=t, fl=fill: (d.config(cursor=""), d.itemconfigure(it, fill=fl)))
                self.icons.append(tag)
                y += step
        self.desk.tag_lower("wall")
