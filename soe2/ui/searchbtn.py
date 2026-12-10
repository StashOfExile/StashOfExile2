"""Paints every Search button from online/searchgate.py: gray and "Searching…" while its search runs, and the wait
line under it while the trade site makes it wait. The window's poll calls paint(); a widget is changed only when
its text or state differs, so nothing flickers, and the countdown moves once a second."""

import tkinter as tk

from .. import buglog
from ..online import searchgate


class SearchButtons:
    def __init__(self, busy_fn, state_fn):
        self.busy_fn = busy_fn                       # rid -> bool: Engine.busy
        self.state_fn = state_fn                     # () -> net.LIMITER.state()
        self.items = []

    def add(self, btn, rec_fn, word_fn, line=None, busy_word=True, busy_fn=None):
        """btn: a ttk Button. rec_fn() -> the record it searches, or None to leave the button alone.
        word_fn(rec) -> its usual text. line: a Label for the wait line, with line._pack the pack options to show it.
        busy_fn(rec) -> bool replaces the engine's answer, for a search that isn't an engine job."""
        self.items = [it for it in self.items if it["btn"] is not btn]
        self.items.append({"btn": btn, "rec": rec_fn, "word": word_fn, "line": line, "busy_word": busy_word,
                           "busy": busy_fn})

    def busy(self, item, rec):
        f = item["busy"]
        return bool(f(rec) if f is not None else self.busy_fn(rec["id"]))

    def paint(self):
        if not self.items:
            return
        st = self.state_fn()
        keep = []
        for it in self.items:
            try:
                if not it["btn"].winfo_exists():
                    continue
                keep.append(it)
                rec = it["rec"]()
                if rec is None:
                    self._line(it["line"], "")
                    it["off"] = False                # (nothing to search: the page owns the button's look)
                    continue
                text, on, line = searchgate.look(self.busy(it, rec), st, it["word"](rec), it["busy_word"])
                self._button(it, text, on)
                self._line(it["line"], line)
            except tk.TclError:
                continue
            except Exception:
                buglog.caught()
        self.items = keep

    @staticmethod
    def _button(it, text, on):
        """Only what this rule owns changes: Searching… in and back out, and the gray it set itself. The page's own
        words, Broaden Search or filters changed, and a gray the page set for its own reason stay as they are."""
        btn = it["btn"]
        cur = str(btn.cget("text"))
        if cur != text and searchgate.SEARCHING in (cur, text):
            btn.config(text=text)
        if not on:
            it["off"] = True
            if str(btn.cget("state")) != "disabled":
                btn.config(state="disabled")
        elif on and it.get("off"):
            it["off"] = False
            if str(btn.cget("state")) != "normal":
                btn.config(state="normal")

    @staticmethod
    def _line(lab, text):
        if lab is None or not lab.winfo_exists():
            return
        if str(lab.cget("text")) != text:
            lab.config(text=text)
        shown = bool(lab.winfo_manager())
        if text and not shown:
            lab.pack(**getattr(lab, "_pack", {}))
        elif not text and shown:
            lab.pack_forget()
