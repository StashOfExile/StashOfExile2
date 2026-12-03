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
import time

from . import buglog

UI_HWND = [0]
_CACHE = {"at": 0.0, "key": None, "val": None}
CACHE_S = 0.5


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
    key = (bool(full), tuple(game) if game else None)
    now = time.monotonic()
    if _CACHE["key"] == key and now - _CACHE["at"] < CACHE_S and _CACHE["val"]:
        return _CACHE["val"]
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
    except Exception:                                    # (no window yet, not Windows)
        val = (0, 0, 1920, 1080)
    _CACHE.update(at=now, key=key, val=val)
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
