"""Start session tracking? A small card at the top of the game when you enter a map with the Overlay on and no
session running. Yes starts the session, No, Not now, Never ask again.
GGG ToS: the map comes from Client.txt; the card is the app's own window; nothing is sent to the game."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from ..core import session_ask as SA

QUESTION = "Start session tracking?"
CHOICES = (("yes", "Yes"), ("no", "No"), ("later", "Not now"), ("never", "Never ask again"))


class SessionAsk:
    """Mixed into App."""

    def session_ask_on(self):
        return bool(self.tracker_cfg().get("ask_session", True))

    def _session_running(self):
        s = getattr(self, "tk_session", None)
        return s is not None and s.ended is None

    def session_ask_area(self, kind, before):
        """An area change from Client.txt: a map entered asks; leaving the map takes an unanswered card away."""
        if kind != "map":
            self.session_ask_close()
            return None
        try:
            ask = SA.should_ask(entered_map=before != "map", overlay_on=self.ov_enabled(),
                                ask_on=self.session_ask_on(), running=self._session_running(),
                                said_no=getattr(self, "_sa_said_no", False),
                                card_up=getattr(self, "sa_win", None) is not None)
        except Exception:
            self.log_error("asking to start a session")
            return None
        return self.session_ask_show() if ask else None

    def session_ask_show(self):
        from ..overlaywin import OverlayWindow, pal
        from ..alerts_page import game_rect
        from .. import alertcard
        P = pal()
        bg = P["bg"]
        r = game_rect() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        W = self.ov_px(420)
        x0 = r[0] + (r[2] - W) // 2
        spots = self.maprank_spots() if hasattr(self, "maprank_spots") else [alertcard.taken(self.root)]
        geo = (x0, alertcard.below_all(spots, x0, r[1] + int(r[3] * 0.08), W), W, None)
        w = OverlayWindow(self.root, "Session", "⏱", geo, palette=P, lockable=False, follow_game=True,
                          no_activate=True, on_close=lambda: self.session_answer("later"))
        w.withdraw()
        body = tk.Frame(w.body, bg=bg, padx=self.ov_px(16), pady=self.ov_px(8))
        body.pack(fill="both", expand=True)
        tk.Label(body, text=QUESTION, bg=bg, fg=P["text"], font=(P["font"], self.ov_font(11), "bold"),
                 anchor="w").pack(fill="x")
        row = tk.Frame(body, bg=bg)
        row.pack(fill="x", pady=(8, 0))
        self.sa_btns = {}
        for key, label in CHOICES:
            style = self.ov_btn() if key == "yes" else self.ov_btn("Quiet.TButton")
            b = ttk.Button(row, text=label, style=style, command=lambda k=key: self.session_answer(k))
            b.pack(side="left", padx=(0, 8))
            self.sa_btns[key] = b
        self.sa_win = w
        w.show()
        return w

    def session_answer(self, key):
        what = SA.answer(key)
        self.session_ask_close()
        if what["said_no"]:
            self._sa_said_no = True
        if not what["ask_on"]:
            self.session_ask_set(False)
        if what["start"] and not self._session_running():
            try:
                self.tracker_start()
            except Exception:
                self.log_error("starting a session")

    def session_ask_set(self, on):
        """Settings › Overlay switch and Never ask again: the one setting."""
        self.tracker_cfg()["ask_session"] = bool(on)
        self.tracker_save()
        v = getattr(self, "tk_ask_session", None)
        try:
            if v is not None and bool(v.get()) != bool(on):
                v.set(bool(on))
        except tk.TclError:
            buglog.caught()                                  # the Options page is not built yet

    def session_ask_close(self):
        w, self.sa_win = getattr(self, "sa_win", None), None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                buglog.caught()
