"""A drag grip under a section: drag it up or down to make the section shorter or taller.

While you drag, only a thin line follows the pointer; the section changes once, when you let go, so nothing redraws
during the drag. A double-click resets the section's height. Pages: Wealth."""
import tkinter as tk

from ..style import C

H = 9                                               # as style.VSplitter's grip, the app's other drag bar


class Grip(tk.Frame):
    """The same look as style.VSplitter's grip, owner r211: a full-width line with dots that lights up under the
    mouse, the double-arrow cursor, and an orange guide while you drag."""

    def __init__(self, parent, on_drop, on_reset=None, bg_key="panel"):
        """on_drop(dy): the pointer moved dy px from where the drag began. on_reset(): a double-click."""
        super().__init__(parent, height=H, bg=C[bg_key], cursor="sb_v_double_arrow")
        self.pack_propagate(False)
        self._bar = tk.Frame(self, bg=C["gold_dim"], height=1)
        self._bar.place(relx=0, rely=0.5, relwidth=1, anchor="w")
        self._dots = tk.Label(self, text="⋯⋯", bg=C[bg_key], fg=C["muted"], font=("Segoe UI", 9),
                              cursor="sb_v_double_arrow", bd=0, padx=4, pady=0)
        self._dots.place(relx=0.5, rely=0.5, anchor="center")
        self._mark = self._dots
        self.on_drop, self.on_reset, self._y0, self._line = on_drop, on_reset, None, None
        for w in (self, self._bar, self._dots):
            w.bind("<Enter>", lambda e: self._lit(True), add="+")
            w.bind("<Leave>", lambda e: self._lit(self._y0 is not None), add="+")
            w.bind("<ButtonPress-1>", self._start)
            w.bind("<B1-Motion>", self._move)
            w.bind("<ButtonRelease-1>", self._end)
            w.bind("<Double-Button-1>", self._reset)
        from ..style import Tooltip
        Tooltip(self._dots, "Drag to make the top part taller or shorter")

    def _lit(self, on):
        try:
            self._bar.config(bg=C["orange"] if on else C["gold_dim"])
            self._dots.config(fg=C["orange"] if on else C["muted"])
        except tk.TclError:
            pass

    def _start(self, e):
        self._y0 = e.y_root
        # r210: a line placed inside the window left a trail on Windows; a small window of its own leaves none
        self._line = tk.Toplevel(self, bg=C["orange"])
        self._line.withdraw()
        self._line.overrideredirect(True)
        try:
            self._line.attributes("-topmost", True)
        except tk.TclError:
            pass
        self._place(e.y_root)
        self._line.deiconify()

    def _place(self, y_root):
        self._line.geometry(f"{max(1, self.winfo_width())}x2+{self.winfo_rootx()}+{int(y_root)}")

    def _move(self, e):
        if self._line is not None:
            self._place(e.y_root)

    def _end(self, e):
        self._lit(False)
        if self._line is not None:
            self._line.destroy()
            self._line = None
        if self._y0 is None:
            return
        dy, self._y0 = e.y_root - self._y0, None
        if dy:
            self.on_drop(dy)

    def _reset(self, _e):
        if self.on_reset is not None:
            self.on_reset()


def screen_key(widget):
    """Saved sizes go by screen size: "2560x1440"."""
    return f"{widget.winfo_screenwidth()}x{widget.winfo_screenheight()}"
