"""An outside link, one look everywhere: the name of where it goes, then ↗, in the accent color; a click opens the
player's browser. Never a button. No link: the page hides the label."""
import tkinter as tk
import webbrowser

from .. import buglog
from ..style import C

MARK = " ↗"


def open_url(url):
    """Open url in the player's browser. -> True when it opened. Pages that draw a link on a canvas call this."""
    if not url:
        return False
    try:
        webbrowser.open(url)
        return True
    except Exception:
        buglog.caught()
        return False


class OutLink(tk.Label):
    def __init__(self, master, text, url="", bg=None, **kw):
        super().__init__(master, text=text + MARK, bg=bg or C["panel"], fg=C["accent"], cursor="hand2",
                         takefocus=1, **kw)
        self.url = url
        self.bind("<Button-1>", self.open)
        self.bind("<Return>", self.open)

    def set_url(self, url):
        self.url = url or ""

    def open(self, _e=None):
        return open_url(self.url)
