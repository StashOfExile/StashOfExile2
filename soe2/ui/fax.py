"""One click, once."""
import tkinter as tk

from ..config import SETTINGS, save_json

KEY = "fax_sent"
WORDS = "bruh wtf are you trying to fax 😂"
STAY_MS = 4000


def gone():
    return bool(SETTINGS.get(KEY))


def send(root, over=None):
    """-> the card. A click, Esc or 4 seconds closes it."""
    SETTINGS[KEY] = True
    save_json("settings.json", SETTINGS)
    W, H = 520, 200
    w = tk.Toplevel(root, bg="#3FCF6E", padx=2, pady=2)
    w.withdraw()
    w.overrideredirect(True)
    try:
        w.attributes("-topmost", True)
    except tk.TclError:
        pass
    cv = tk.Canvas(w, width=W, height=H, bg="#101014", highlightthickness=0, cursor="hand2")
    cv.pack()
    cv.create_text(W // 2 + 2, H // 2 + 2, text=WORDS, font=("Impact", 28), fill="#000000")
    cv.create_text(W // 2, H // 2, text=WORDS, font=("Impact", 28), fill="#FFFFFF")
    w.update_idletasks()
    try:
        ox, oy, ow, oh = over.winfo_rootx(), over.winfo_rooty(), over.winfo_width(), over.winfo_height()
    except (AttributeError, tk.TclError):
        ox, oy, ow, oh = 0, 0, w.winfo_screenwidth(), w.winfo_screenheight()
    w.geometry(f"+{ox + (ow - W) // 2}+{oy + (oh - H) // 2}")
    w.deiconify()

    def close(_e=None):
        try:
            w.destroy()
        except tk.TclError:
            pass
    for target in (w, cv):
        target.bind("<Button-1>", close)
    w.bind("<Escape>", close)
    w.after(STAY_MS, close)
    try:
        w.focus_force()
    except tk.TclError:
        pass
    return w
