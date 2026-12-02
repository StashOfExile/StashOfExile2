"""3.4.1 owner (r114): where an overlay window sits, the same for every overlay.

- Locking and unlocking never change a window's size or place (overlaywin keeps the same edge either way).
- Dragged close to a screen edge or another overlay, a window snaps to it. A window on a screen edge stays on that
  edge when its content grows or shrinks: the edge is kept in settings.json, per window title.
- No overlay is ever dragged, opened or resized partly off its monitor.

GGG ToS: the app's own windows only; nothing is read from the game or sent to it."""
import tkinter as tk
import weakref

from . import buglog
from .config import SETTINGS, save_json

SNAP = 14                                   # pixels: closer than this to an edge, the window snaps to it
_WINS = weakref.WeakSet()                   # the open overlay windows, for snapping to each other


def register(win):
    _WINS.add(win)


def monitor(win, x, y):
    """(left, top, right, bottom) of the whole monitor that holds (x, y), in the pixels Tk places win in."""
    from .style import monitor_rect, window_hwnd
    try:
        from .drawer import root_dpi
        with root_dpi(window_hwnd(win)):
            return monitor_rect(win, x, y, full=True)
    except Exception:
        buglog.caught()
        return 0, 0, win.winfo_screenwidth(), win.winfo_screenheight()


def clamp(x, y, w, h, box):
    """(x, y) moved so a w x h window lies inside box; a window bigger than the box keeps its top left in it."""
    l, t, r, b = box
    x = max(l, min(int(x), r - int(w)))
    y = max(t, min(int(y), b - int(h)))
    return x, y


def _others(win):
    out = []
    for o in list(_WINS):
        if o is win:
            continue
        try:
            if o.winfo_exists() and o.winfo_ismapped():
                out.append((o.winfo_x(), o.winfo_y(), o.winfo_x() + o.winfo_width(), o.winfo_y() + o.winfo_height()))
        except tk.TclError:
            continue
    return out


def _near(v, targets):
    """The target within SNAP of v, nearest first, or None."""
    best = None
    for t in targets:
        d = abs(v - t)
        if d < SNAP and (best is None or d < abs(v - best)):
            best = t
    return best


def snap(x, y, w, h, box, others=()):
    """-> (x, y, edges): a w x h window at (x, y) snapped to the monitor box and to the other windows' edges, kept
    on the monitor. edges = (horizontal, vertical): "l" / "r" / "", "t" / "b" / "" for the monitor edges it ends on."""
    l, t, r, b = box
    lefts, rights, tops, bottoms = [l], [r], [t], [b]
    for ol, ot, orr, ob in others:
        if y < ob + SNAP and ot < y + h + SNAP:          # side by side: my left on its right, my right on its left
            lefts += [orr, ol]
            rights += [ol, orr]
        if x < orr + SNAP and ol < x + w + SNAP:         # one above the other
            tops += [ob, ot]
            bottoms += [ot, ob]
    nl, nr = _near(x, lefts), _near(x + w, rights)
    if nl is not None and (nr is None or abs(x - nl) <= abs(x + w - nr)):
        x = nl
    elif nr is not None:
        x = nr - w
    nt, nb = _near(y, tops), _near(y + h, bottoms)
    if nt is not None and (nb is None or abs(y - nt) <= abs(y + h - nb)):
        y = nt
    elif nb is not None:
        y = nb - h
    x, y = clamp(x, y, w, h, box)
    hx = "l" if x == l else "r" if x + w == r else ""
    vy = "t" if y == t else "b" if y + h == b else ""
    return x, y, (hx, vy)


def _store():
    return SETTINGS.setdefault("overlay_edges", {})


def edges_of(title):
    e = _store().get(str(title)) or ["", ""]
    return (e[0] if e[0] in ("l", "r") else "", e[1] if e[1] in ("t", "b") else "")


def keep_edges(title, edges):
    """Remember the monitor edges a window was left on (only saved when they change)."""
    cur = edges_of(title)
    edges = tuple(edges)
    if cur == edges:
        return
    if any(edges):
        _store()[str(title)] = list(edges)
    else:
        _store().pop(str(title), None)
    try:
        save_json("settings.json", SETTINGS)
    except Exception:
        buglog.caught()


def settle(x, y, w, h, box, edges):
    """Where a w x h window goes when its size changes: still on the monitor edges in `edges`, still on the monitor."""
    l, t, r, b = box
    hx, vy = edges
    if hx == "r":
        x = r - w
    elif hx == "l":
        x = l
    if vy == "b":
        y = b - h
    elif vy == "t":
        y = t
    return clamp(x, y, w, h, box)
