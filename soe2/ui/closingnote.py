"""The small note while the app closes. Owner, 24 Dec 2026: "it needs an "App is shutting down" type of thing when you
close it. Sometimes players don't notice it still running."

It is a window of its own, beside the app's: the app's windows go immediately, and the note stays until the process
ends, while the last saves run. It never takes the keyboard.

  show(root, text) -> the note, or None where it can't be made
"""
import sys
import tkinter as tk
from .. import buglog

TEXT = "StashOfExile2 is closing…"


def show(root, text=TEXT):
    try:
        from ..style import C, screen_middle
        point = None
        if root.state() == "normal":
            point = root.winfo_rootx() + root.winfo_width() // 2, root.winfo_rooty() + root.winfo_height() // 2
        w = tk.Tk(className="StashOfExile2")
        w.withdraw()
        w.overrideredirect(True)
        w.configure(bg=C["accent"])
        w.title(text)
        tk.Label(w, text=text, bg=C["panel2"], fg=C["text"], font=("Segoe UI", 12, "bold"), padx=24, pady=16).pack(
            padx=2, pady=2)
        w.update_idletasks()
        x, y = screen_middle(w, w.winfo_reqwidth(), w.winfo_reqheight(), point)
        w.geometry(f"+{x}+{y}")
        _quiet(w)
        w.attributes("-topmost", True)
        w.deiconify()
        for one in root.winfo_children():
            if isinstance(one, tk.Toplevel):
                one.withdraw()
        root.withdraw()
        w.update()
        return w
    except Exception:                                  # the app closes with or without its note
        buglog.caught()
        return None


def _quiet(w):
    """Windows: shown without taking the keyboard, and with no taskbar button."""
    if sys.platform != "win32":
        return
    import ctypes
    u = ctypes.windll.user32
    h = u.GetParent(w.winfo_id()) or w.winfo_id()
    u.SetWindowLongW(h, -20, u.GetWindowLongW(h, -20) | 0x08000000 | 0x00000080)
