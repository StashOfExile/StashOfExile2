"""r188 owner, items 16 and 19: copy an item into The Forge. Make an Item and Craft Cost Tracker each have one.

PasteBox: a small box the player pastes an item's text into with Ctrl+V, and a status line beside its title. It
never reads the clipboard: the paste is the player's own key press into the box (GGG policy, TOS.md).

capturing(app) and take(app, text): while a Forge page with a paste box is the page shown, the copy key's one read
(app.clip_read_once) goes to that page, as New strat takes tablets. Attributes only: the key watcher's thread asks
capturing too, through clip_wanted."""
import tkinter as tk

from .. import buglog
from .. import cleanguard
from ..style import C, S_, XS, BODY, SMALL

PAGES = ("makeitem", "craftcost")                 # the module keys whose view has take_copy(text)

TITLE = "Copy an item in"
EMPTY = "Ctrl+C in the game, or paste here."
READING = "… Reading"


class PasteBox:
    """A titled paste box. on_text(text) -> (True or False, the status line to show)."""

    def __init__(self, parent, on_text, bg=None):
        bg = bg or parent["bg"]
        self.on_text, self._job = on_text, None
        self.frame = tk.Frame(parent, bg=bg)
        head = tk.Frame(self.frame, bg=bg)
        head.pack(fill="x")
        tk.Label(head, text=TITLE, bg=bg, fg=C["muted"], font=("Segoe UI", SMALL), anchor="w").pack(side="left")
        self.status = tk.Label(head, text=EMPTY, bg=bg, fg=C["muted"], font=("Segoe UI", SMALL), anchor="w")
        self.status.pack(side="left", padx=(S_, 0))
        self.box = tk.Text(self.frame, height=2, bg=C["odd"], fg=C["text"], insertbackground=C["text"],
                           relief="flat", highlightthickness=1, highlightbackground=C["line"],
                           highlightcolor=C["accent"], font=("Segoe UI", BODY), wrap="none", undo=False)
        cleanguard.free(self.box)                  # the game's own text, pasted
        self.box.pack(fill="x", pady=(XS, 0))
        self.box.bind("<<Paste>>", lambda e: self._soon(60), add="+")
        self.box.bind("<KeyRelease>", lambda e: self._soon(400), add="+")

    def pack(self, **kw):
        self.frame.pack(**kw)
        return self

    def grid(self, **kw):
        self.frame.grid(**kw)
        return self

    def _soon(self, ms):
        if self._job:
            self.frame.after_cancel(self._job)
        self._job = self.frame.after(ms, self._read)

    def _read(self):
        self._job = None
        text = self.box.get("1.0", "end").strip()
        if not text:
            self.say(EMPTY, "muted")
            return
        self.feed(text)
        self.box.delete("1.0", "end")

    def feed(self, text):
        """The item's text, pasted here or copied in game -> the page. -> True when the page took it."""
        self.say(READING, "muted")
        try:
            self.frame.update_idletasks()
            ok, line = self.on_text(text)
        except Exception:
            buglog.caught()
            ok, line = False, "✕ Couldn't read that item."
        self.say(line, "good" if ok else "red")
        return ok

    def say(self, text, role="muted"):
        self.status.configure(text=text, fg=C.get(role) or C["muted"])

    def status_text(self):
        return str(self.status.cget("text"))


def _view(app, key):
    mod = ((getattr(getattr(app, "shell", None), "modules", None) or {}).get(key))
    return getattr(mod, "view", None)


def capturing(app):
    """The Forge page shown now that takes a copied item, or None. Attributes only: any thread may ask."""
    sh = getattr(app, "shell", None)
    key = getattr(sh, "active", None)
    if key not in PAGES:
        return None
    w = (getattr(sh, "windows", None) or {}).get(key)
    if w is None or getattr(w, "state_", "closed") != "open":
        return None
    v = _view(app, key)
    return v if hasattr(v, "take_copy") else None


def take(app, text):
    """(the window thread) The copy key's one read -> the Forge page shown. -> where it went, or None."""
    v = capturing(app)
    if v is None:
        return None
    try:
        return v.take_copy(text)
    except Exception:
        buglog.caught()
        return None
