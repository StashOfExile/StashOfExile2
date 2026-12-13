"""The Stopwatch on the Overlay, beside Notes and Calc: a small window with the time, Start or Stop, and Reset.
Its key, Ctrl+Shift+S by default and set in Settings › Keybinds, starts or stops it: one press, one action.
GGG ToS: a window of the app's own; nothing is read from or sent to the game."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from ..core.stopwatch import Stopwatch, fmt

TICK_MS = 100


class StopwatchOverlay:
    """Mixed into App."""

    def sw_cfg(self):
        from ..config import SETTINGS
        c = SETTINGS.setdefault("stopwatch_ov", {})
        c.setdefault("shown", False)
        c.setdefault("x", None)
        c.setdefault("y", None)
        return c

    def sw_save(self):
        from ..config import SETTINGS, save_json
        save_json("settings.json", SETTINGS)

    def sw_watch(self):
        w = getattr(self, "_sw", None)
        if w is None:
            w = self._sw = Stopwatch()
        return w

    def stopwatch_on_bar(self):
        return bool(self.bar_cfg().get("stopwatch", True))

    def sw_shown(self):
        w = getattr(self, "sw_win", None)
        try:
            return w is not None and bool(w.winfo_exists())
        except tk.TclError:
            return False

    def sw_toggle(self, show=None):
        """The Stopwatch on the bar was clicked: show or hide its window. -> shown."""
        show = (not self.sw_shown()) if show is None else bool(show)
        if show and not self.sw_shown():
            self.sw_build()
        elif not show:
            self.sw_close(remember=False)
        self.sw_cfg()["shown"] = show
        self.sw_save()
        self._sw_mark()
        return show

    def sw_key(self):
        """Its key: start when stopped, stop when running. The window shows, so the press is seen."""
        if not self.stopwatch_on_bar():
            return None
        running = self.sw_watch().toggle()
        if not self.sw_shown():
            self.sw_toggle(True)
        self.sw_paint()
        return running

    def sw_start_stop(self):
        self.sw_watch().toggle()
        self.sw_paint()

    def sw_reset(self):
        self.sw_watch().reset()
        self.sw_paint()

    def sw_restore(self):
        if self.sw_cfg()["shown"] and self.stopwatch_on_bar() and self.ov_enabled():
            try:
                self.sw_toggle(True)
            except Exception:
                self.log_error("showing the Stopwatch")

    def sw_close(self, remember=True):
        w, self.sw_win = getattr(self, "sw_win", None), None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass
        if remember:
            self.sw_cfg()["shown"] = False
            self.sw_save()
            self._sw_mark()

    def _sw_mark(self):
        if getattr(self, "mg_win", None) is not None:
            try:
                self.merged_tool_mark("stopwatch")           # (its icon only: no flicker)
            except Exception:
                buglog.caught()

    def _sw_spot(self):
        c = self.sw_cfg()
        if c["x"] is not None and c["y"] is not None:
            return int(c["x"]), int(c["y"])
        from ..alerts_page import game_rect                 # first time: left of the Calculator's first spot
        r = game_rect() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        return r[0] + int(r[2] * 0.56), r[1] + int(r[3] * 0.45)

    def sw_build(self):
        from ..overlaywin import OverlayWindow, pal
        from ..style import MONO
        P = pal()
        bg = P["bg"]

        def moved(x, y, _w, _h):
            self.sw_cfg().update(x=int(x), y=int(y))
            self.sw_save()
        x, y = self._sw_spot()
        w = OverlayWindow(self.root, "Stopwatch", "⏱", (x, y, None, None), palette=P,
                          locked=bool(self.tracker_cfg().get("mlocked")), on_lock=self.overlay_lock,
                          on_close=lambda: self.sw_close(), on_moved=moved, follow_game=True, no_activate=True,
                          resizable=False)
        w.withdraw()
        body = tk.Frame(w.body, bg=bg, padx=self.ov_px(12), pady=self.ov_px(8))
        body.pack(fill="both", expand=True)
        self.sw_time = tk.Label(body, text=fmt(self.sw_watch().elapsed()), bg=bg, fg=P["head"],
                                font=(MONO, self.ov_font(20), "bold"), anchor="center", width=10)
        self.sw_time.pack(fill="x")
        row = tk.Frame(body, bg=bg)
        row.pack(fill="x", pady=(self.ov_px(6), 0))
        self.sw_go = ttk.Button(row, text="Start", style=self.ov_btn(), command=self.sw_start_stop, width=7)
        self.sw_go.pack(side="left", expand=True, fill="x", padx=(0, 4))
        self.sw_zero = ttk.Button(row, text="Reset", style=self.ov_btn("Quiet.TButton"), command=self.sw_reset,
                                  width=7)
        self.sw_zero.pack(side="left", expand=True, fill="x")
        self.sw_win = w
        self.sw_paint()
        w.show()

    def sw_paint(self):
        """The time and the button's word, in place; while it runs, again every tenth of a second."""
        if not self.sw_shown():
            return
        sw = self.sw_watch()
        try:
            self.sw_time.config(text=fmt(sw.elapsed()))
            if self.sw_go.cget("text") != ("Stop" if sw.running else "Start"):
                self.sw_go.config(text="Stop" if sw.running else "Start")
        except tk.TclError:
            return
        job = getattr(self, "_sw_job", None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except (tk.TclError, ValueError):
                buglog.caught()
            self._sw_job = None
        if sw.running:
            self._sw_job = self.root.after(TICK_MS, self._sw_tick)

    def _sw_tick(self):
        self._sw_job = None
        self.sw_paint()
