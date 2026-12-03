"""The game's monitor, one answer for the whole app (3.4.1 owner: the app window, What's new, every overlay and the
Drawer all ask here).

Why one place: the app's windows live in the UI thread's DPI awareness (drawer.pin_ui_dpi). A background thread
starts DPI-unaware and turns per-monitor aware after the first screen read, so the same game window or monitor read
there comes back in other pixels. On monitors with different scaling, windows placed from such a read landed on the
wrong monitor or left a gap. Every read here runs in the app window's own awareness (drawer.root_dpi with the app
window's handle, set once at start-up: set_ui_window), whatever thread asks.

layout_text() writes what Windows says about each monitor (real pixels and the app's pixels) to monitors.txt in the
data folder at start-up, so a layout problem can be checked against the real monitors. Read-only."""
import json
import sys

from . import buglog

UI_HWND = [0]
_CACHE = {}                                   # (kept for older tests; nothing is cached)


def set_ui_window(win):
    """Start-up: the app window whose pixels every read is in."""
    try:
        from .style import window_hwnd
        UI_HWND[0] = window_hwnd(win) or 0
    except Exception:
        UI_HWND[0] = 0


def ui_dpi():
    """A context: the calling thread reads in the app window's DPI awareness (a no-op elsewhere)."""
    from .drawer import root_dpi
    return root_dpi(UI_HWND[0])


def game_rect():
    """(left, top, width, height) of the game window in the app's pixels, or None."""
    from .alerts_page import game_rect as _gr
    return _gr()


def monitor(win=None, full=False, game=None):
    """(left, top, right, bottom) of the game's monitor in the app's pixels - its work area, or the whole screen
    (full). No game: the monitor the app window is on, else the main one. game: a rect already read."""
    from .style import monitor_rect
    g = game or game_rect()
    if g:
        pt = (g[0] + g[2] // 2, g[1] + g[3] // 2)
    else:
        pt = (1, 1)
        try:
            if win is not None and win.winfo_ismapped():
                pt = (win.winfo_rootx() + win.winfo_width() // 2, win.winfo_rooty() + win.winfo_height() // 2)
        except Exception:
            pass
    ref = win
    if ref is None:
        try:
            import tkinter as tk
            ref = tk._default_root
        except Exception:
            ref = None
    try:
        val = monitor_rect(ref, pt[0], pt[1], full=full)
    except Exception:                                    # (no window yet, not Windows): the game's own box
        val = (g[0], g[1], g[0] + g[2], g[1] + g[3]) if g else (0, 0, 1920, 1080)
    return val


def center(win, w, h, full=False):
    """(x, y) that puts a w x h window in the middle of the game's monitor (shrunk to fit it)."""
    left, top, right, bottom = monitor(win, full)
    w, h = min(w, right - left), min(h, bottom - top)
    return left + (right - left - w) // 2, top + (bottom - top - h) // 2


def contain(win, x, y, w, h, full=True):
    """(x, y) moved just enough to keep a w x h window on the game's monitor."""
    left, top, right, bottom = monitor(win, full)
    return max(left, min(int(x), right - w)), max(top, min(int(y), bottom - h))


def layout(win=None):
    """{"monitors": [...], "game": ...}: each monitor's rect and work area in real pixels and in the app's pixels,
    its scaling, and the game window both ways. Windows only; elsewhere None."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32")

    class MI(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                    ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]
    proc = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
    u.EnumDisplayMonitors.argtypes = [ctypes.c_void_p, ctypes.c_void_p, proc, ctypes.c_void_p]
    u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MI)]

    def read():
        out = []

        def each(h, _dc, _r, _l):
            mi = MI()
            mi.cbSize = ctypes.sizeof(MI)
            if u.GetMonitorInfoW(h, ctypes.byref(mi)):
                dpi = ctypes.c_uint(96)
                try:
                    ctypes.windll.shcore.GetDpiForMonitor(ctypes.c_void_p(h), 0, ctypes.byref(dpi),
                                                          ctypes.byref(ctypes.c_uint()))
                except Exception:
                    pass
                r, w = mi.rcMonitor, mi.rcWork
                out.append({"device": mi.szDevice, "main": bool(mi.dwFlags & 1),
                            "rect": [r.left, r.top, r.right, r.bottom], "work": [w.left, w.top, w.right, w.bottom],
                            "scale": round(dpi.value * 100 / 96)})
            return 1
        cb = proc(each)
        u.EnumDisplayMonitors(None, None, cb, None)
        return out
    from .drawer import _user32
    put = getattr(_user32(), "SetThreadDpiAwarenessContext", None)
    real, game_real = [], None
    if put is not None:
        old = put(ctypes.c_void_p(-4)) or put(ctypes.c_void_p(-3))      # per-monitor v2, else v1: real pixels
        try:
            real = read()
            from .alerts_page import game_rect as _gr
            game_real = _gr(raw=True)
        finally:
            if old:
                put(old)
    with ui_dpi():
        app = read()
    return {"monitors_real": real, "monitors_app": app, "game_real": game_real, "game_app": game_rect(),
            "game_monitor_app": list(monitor(win, True)), "ui_window": bool(UI_HWND[0])}


def write_layout(path, win=None):
    """monitors.txt (start-up, once): layout() as JSON. Never raises."""
    try:
        d = layout(win)
        if d is None:
            return False
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1)
        return True
    except Exception:
        buglog.caught()
        return False


# ---------------------------------------------------------------- 3.4.1 owner (Finish Lines 3-4): the placement log
LOG_FILE = "window_place_log.txt"
LOG_MAX = 400_000                                    # bytes kept (the oldest half goes when it is full)


def _monitors_text():
    try:
        d = layout()
        if not d:
            return "monitors: (not Windows)"
        return "monitors: " + "; ".join(f"{m['device'].split('.')[-1]}{' main' if m['main'] else ''} "
                                        f"{m['rect']} work {m['work']} {m['scale']}%" for m in d["monitors_app"])
    except Exception:
        return "monitors: (unread)"


def log_place(what, win=None, chosen=None, note=""):
    """One line a placement: what was placed, the game's rect and monitor, every monitor, the position chosen, and
    (0.4 s later) the position Windows gave it. Local file only; reads no picture."""
    try:
        import time as _t
        from .config import P
        g = game_rect()
        line = (f"{_t.strftime('%Y-%m-%d %H:%M:%S')}  {what}: chosen {chosen}  game {g}  game monitor "
                f"{monitor(win, True, game=g) if g else None}  {_monitors_text()}" + (f"  {note}" if note else ""))

        def write(text):
            p = P(LOG_FILE)
            try:
                import os
                if os.path.exists(p) and os.path.getsize(p) > LOG_MAX:
                    with open(p, encoding="utf-8", errors="replace") as f:
                        keep = f.read()[-LOG_MAX // 2:]
                    with open(p, "w", encoding="utf-8") as f:
                        f.write(keep)
            except OSError:
                pass
            with open(p, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        if win is None:
            write(line)
            return

        def after():
            try:
                got = (win.winfo_x(), win.winfo_y(), win.winfo_width(), win.winfo_height(), win.wm_state())
            except Exception:
                got = "(gone)"
            write(line + f"  Windows gave {got}")
        win.after(400, after)
    except Exception:
        buglog.caught()


_LAST = {"mon": None}


def watch_game(app):
    """(The Drawer's tick, about once a second) the game moved to another monitor: the Full app window and every
    overlay move to the same spot on it, and it is logged. Reads the game window's rect only - no picture."""
    try:
        g = game_rect()
        if not g:
            return False
        mon = tuple(monitor(app.root, True, game=g))
        last, _LAST["mon"] = _LAST["mon"], mon
        if last is None or last == mon:
            return False
        log_place("the game moved monitor", None, mon, f"from {last}")
        from . import ovplace
        for w in list(ovplace._WINS):
            try:
                if w.winfo_exists() and w.winfo_ismapped() and ovplace.to_game_monitor(w):
                    log_place(f"overlay {getattr(w, '_title', '?')} followed the game", w, w.geometry())
            except Exception:
                buglog.caught()
        try:
            if app.drawer_eff() == "full" and app.root.winfo_ismapped() and app.root.state() == "normal":
                from .style import monitor_rect
                x, y, w, h = app.root.winfo_x(), app.root.winfo_y(), app.root.winfo_width(), app.root.winfo_height()
                own = monitor_rect(app.root, x + w // 2, y + h // 2, full=True)
                if tuple(own) != mon:
                    nx = mon[0] + max(0, min(x - own[0], mon[2] - mon[0] - w))
                    ny = mon[1] + max(0, min(y - own[1], mon[3] - mon[1] - h))
                    app.root.geometry(f"+{nx}+{ny}")
                    log_place("app window followed the game", app.root, (nx, ny, w, h))
        except Exception:
            buglog.caught()
        return True
    except Exception:
        buglog.caught()
        return False
