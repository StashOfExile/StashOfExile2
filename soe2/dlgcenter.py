"""3.4.1 (n20261202i): Windows' own message boxes and file boxes open centered on the app, like the app's own popups.

Windows places a native box itself: a message box near the screen's middle, a file box at the owner's top left. A
CBT hook on this thread sees the box the moment it activates and moves it over the window it belongs to, then
removes itself. It only moves the app's own boxes; nothing else is read or touched. Not Windows: nothing to do (Tk
draws those boxes and centers them)."""
import sys

from . import buglog

HCBT_ACTIVATE = 5
WH_CBT = 5
SWP_NOSIZE, SWP_NOZORDER, SWP_NOACTIVATE = 0x0001, 0x0004, 0x0010


def centered(box, over, work=None):
    """(x, y) that puts box (l, t, r, b) in the middle of over (l, t, r, b), kept inside work (l, t, r, b)."""
    bw, bh = box[2] - box[0], box[3] - box[1]
    x = over[0] + ((over[2] - over[0]) - bw) // 2
    y = over[1] + ((over[3] - over[1]) - bh) // 2
    if work is not None:
        x = max(work[0], min(x, work[2] - bw))
        y = max(work[1], min(y, work[3] - bh))
    return int(x), int(y)


def _owner_rect(parent):
    """The parent's window on screen, (l, t, r, b), or None."""
    try:
        import ctypes
        from ctypes import wintypes
        top = parent.winfo_toplevel()
        hwnd = int(top.wm_frame(), 16)
        r = wintypes.RECT()
        if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r)):
            return r.left, r.top, r.right, r.bottom
    except Exception:
        buglog.caught()
    return None


def _work_rect(rect):
    """The work area of the monitor under rect's middle, (l, t, r, b), or None."""
    try:
        import ctypes
        from ctypes import wintypes

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                        ("dwFlags", wintypes.DWORD)]
        pt = wintypes.POINT((rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2)
        # B-12: ctypes.windll.user32 is shared, and style and gamemon set GetMonitorInfoW up for their own struct, so
        # this one was refused with an ArgumentError. Its own handle, set up for its own struct.
        u = ctypes.WinDLL("user32")
        u.MonitorFromPoint.restype = ctypes.c_void_p
        u.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
        mon = u.MonitorFromPoint(pt, 2)                             # (MONITOR_DEFAULTTONEAREST)
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if u.GetMonitorInfoW(mon, ctypes.byref(mi)):
            w = mi.rcWork
            return w.left, w.top, w.right, w.bottom
    except Exception:
        buglog.caught()
    return None


def call_centered(fn, owner, *a, **kw):
    """fn(*a, **kw), a native box, opened centered over owner, a Tk widget (Windows only)."""
    if sys.platform != "win32" or owner is None:
        return fn(*a, **kw)
    over = _owner_rect(owner)
    if over is None:
        return fn(*a, **kw)
    try:
        import ctypes
        from ctypes import wintypes
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user32.CallNextHookEx.argtypes = (wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.SetWindowsHookExW.restype = wintypes.HHOOK
        state = {"hook": None}

        def proc(code, wparam, lparam):
            if code == HCBT_ACTIVATE and state["hook"]:
                try:
                    r = wintypes.RECT()
                    user32.GetWindowRect(wintypes.HWND(wparam), ctypes.byref(r))
                    box = (r.left, r.top, r.right, r.bottom)
                    x, y = centered(box, over, _work_rect(over))
                    user32.SetWindowPos(wintypes.HWND(wparam), None, x, y, 0, 0,
                                        SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
                except Exception:
                    pass
                user32.UnhookWindowsHookEx(state["hook"])   # (one box: the first one that activates)
                state["hook"] = None
                return 0
            return user32.CallNextHookEx(None, code, wparam, lparam)

        cb = HOOKPROC(proc)
        state["hook"] = user32.SetWindowsHookExW(WH_CBT, cb, None, kernel32.GetCurrentThreadId())
    except Exception:
        buglog.caught()
        return fn(*a, **kw)
    try:
        return fn(*a, **kw)
    finally:
        if state["hook"]:
            user32.UnhookWindowsHookEx(state["hook"])       # (no box activated: nothing moved)
        cb = None                                           # (kept alive until here: the hook calls it)
