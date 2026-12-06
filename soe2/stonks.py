"""Wealth milestones (3.4.1 owner): the first time your stash passes 1,000, 5,000 and 10,000 divines, a one-time
"STONKS!!!" card. A click anywhere or Esc closes it, it never comes back for that milestone, and it makes no sound.

Passing several together (a first count of 12,000 div) shows the highest and marks every one passed as seen."""
import tkinter as tk

from .config import SETTINGS, save_json

MILESTONES = (1000, 5000, 10000)
KEY = "stonks_seen"


def due(total, seen=None):
    """-> the highest milestone passed that hasn't shown yet, or None."""
    seen = set(SETTINGS.get(KEY) or []) if seen is None else set(seen)
    try:
        t = float(total)
    except (TypeError, ValueError):
        return None
    passed = [m for m in MILESTONES if t >= m and m not in seen]
    return max(passed) if passed else None


def mark(total):
    """Every milestone passed is seen (saved)."""
    seen = set(SETTINGS.get(KEY) or [])
    seen |= {m for m in MILESTONES if float(total) >= m}
    SETTINGS[KEY] = sorted(seen)
    save_json("settings.json", SETTINGS)


def show(root, milestone, over=None, colors=None):
    """The card, in the middle of over (the app window) or the screen -> the Toplevel. Click or Esc closes it."""
    c = dict({"bg": "#101014", "text": "#FFFFFF", "up": "#3FCF6E", "muted": "#A0A0A8", "line": "#3FCF6E"},
             **(colors or {}))
    W, H = 560, 340
    w = tk.Toplevel(root, bg=c["line"], padx=2, pady=2)
    w.overrideredirect(True)
    try:
        w.attributes("-topmost", True)
    except tk.TclError:
        pass
    cv = tk.Canvas(w, width=W, height=H, bg=c["bg"], highlightthickness=0, cursor="hand2")
    cv.pack()
    pts = [(40, 250), (120, 210), (170, 235), (250, 160), (300, 185), (400, 90), (470, 60)]   # the chart going up
    cv.create_line(*[v for p in pts for v in p], fill=c["up"], width=10, capstyle="round", joinstyle="round")
    cv.create_polygon(470, 30, 505, 50, 478, 82, fill=c["up"], outline="")                    # its arrow head
    cv.create_text(W // 2 + 3, 128 + 3, text="STONKS!!!", font=("Impact", 64), fill="#000000")
    cv.create_text(W // 2, 128, text="STONKS!!!", font=("Impact", 64), fill=c["text"])
    cv.create_text(W // 2, 222, text=f"Your stash passed {milestone:,} div", font=("Segoe UI", 16, "bold"),
                   fill=c["text"])
    w.update_idletasks()
    if over is not None:
        try:
            ox, oy, ow, oh = over.winfo_rootx(), over.winfo_rooty(), over.winfo_width(), over.winfo_height()
        except tk.TclError:
            over = None
    if over is None:
        ox, oy, ow, oh = 0, 0, w.winfo_screenwidth(), w.winfo_screenheight()
    w.geometry(f"+{ox + (ow - W) // 2}+{oy + (oh - H) // 2}")

    def close(_e=None):
        try:
            w.destroy()
        except tk.TclError:
            pass
    for target in (w, cv):
        target.bind("<Button-1>", close)
    w.bind("<Escape>", close)
    try:
        w.focus_force()
    except tk.TclError:
        pass
    return w
