"""A row of filter chips: a lit chip is the picked value, with a ✓ and its word, so a pick never shows by color alone.
Map Library's Kind, Your rank and Show filters use it; a chip's text changes in place, nothing is drawn again.

    row = ChipRow(parent, bg)
    row.label("Kind")
    row.add("all", "All", on=True, fn=pick, tip=None, count=182)"""
import tkinter as tk

from ..style import C, Tooltip


class ChipRow(tk.Frame):
    def __init__(self, parent, bg=None):
        super().__init__(parent, bg=bg or C["panel"])
        self.chips = {}

    def label(self, text):
        """A muted heading before a group of chips."""
        lab = tk.Label(self, text=text.upper(), bg=self["bg"], fg=C["muted"], font=("Segoe UI", 9, "bold"))
        lab.pack(side="left", padx=(12 if self.chips else 0, 6))
        return lab

    def add(self, key, text, on=False, fn=None, tip=None, count=None):
        w = tk.Label(self, bg=self["bg"], font=("Segoe UI", 9), padx=8, pady=2, cursor="hand2",
                     highlightthickness=1)
        w.pack(side="left", padx=(0, 8))
        w.chip_text, w.chip_count = text, count
        if fn is not None:
            w.bind("<Button-1>", lambda _e, k=key: fn(k))
        if tip:
            Tooltip(w, tip)
        self.chips[key] = w
        self.set(key, on)
        return w

    def set(self, key, on, count=None):
        """Light or unlight one chip, and its count when given, in place."""
        w = self.chips[key]
        if count is not None:
            w.chip_count = count
        n = f"  {w.chip_count}" if w.chip_count is not None else ""
        w.chip_on = bool(on)
        w.configure(text=("✓ " if on else "") + w.chip_text + n, bg=C["sel"] if on else C["panel2"],
                    fg=C["text"], highlightbackground=C["accent"] if on else C["line"])

    def on(self, key):
        return bool(getattr(self.chips.get(key), "chip_on", False))
