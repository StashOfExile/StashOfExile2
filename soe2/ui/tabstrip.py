"""The one row of tabs: boxed words on a raised strip, the open one filled and bold with the accent under it. The
Drawer's page tabs use it as they are; a page with browser-style tabs also gets a × in each tab and a + at the end.

    strip = TabStrip(parent, items=lambda: [(key, title), ...], current=lambda: key, on_pick=lambda key: ...,
                     on_close=lambda key: ..., on_add=lambda: ..., add_tip="New search tab", last_closable=lambda: ...)

Drawn on one canvas and drawn again only for a hover, a pick or a new list: no widget per tab."""
import tkinter as tk

from .. import buglog


class TabStrip(tk.Canvas):
    H = 40
    CLOSE = "×"
    ADD = "+"

    def __init__(self, parent, items=None, current=None, on_pick=None, on_close=None, on_add=None, add_tip="",
                 last_closable=None):
        from .. import themes as TH
        super().__init__(parent, height=self.H, highlightthickness=0, bd=0)
        self._items, self._current, self.on_pick = items, current, on_pick
        self.on_close, self.on_add, self.add_tip = on_close, on_add, add_tip
        self.last_closable = last_closable              # -> True when the only tab has something to clear
        self.hover, self.hits, self.tip = None, [], None
        if on_add is not None and add_tip:
            from ..style import Tooltip
            self.tip = Tooltip(self, "")
        TH.self_painted(self)
        TH.subscribe(lambda t: self.paint(), owner=self)
        from ..style import fit                          # 3.4.1: drawn once the size settles
        fit(self, self.paint, min_delta=1, delay=40, both=True, draw_first=True)
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: self._set_hover(None))
        self.bind("<Button-1>", self._click)

    # ---- what the strip shows: a subclass may give these instead of the callbacks
    def tab_list(self):
        return list(self._items()) if self._items else []

    def tab_now(self):
        return self._current() if self._current else None

    def tab_open(self, key):
        if self.on_pick:
            self.on_pick(key)

    def closable(self):
        if self.on_close is None:
            return False
        return len(self.tab_list()) > 1 or bool(self.last_closable and self.last_closable())

    # ---- the mouse
    def _at(self, x):
        return next((act for x0, x1, act in self.hits if x0 <= x < x1), None)

    def _motion(self, e):
        self._set_hover(self._at(e.x))

    def _set_hover(self, act):
        if act == self.hover:
            return
        self.hover = act
        self.configure(cursor="hand2" if act else "")
        if self.tip is not None:
            if act == ("add", None):
                x0 = next((a for a, _b, h in self.hits if h == act), 0)
                self.tip.text = self.add_tip
                self.tip.at = (self.winfo_rootx() + x0, self.winfo_rooty() + self.H + 4)
                self.tip._enter()
            else:
                self.tip.text = ""
                self.tip._leave()
        self.paint()

    def _click(self, e):
        act = self._at(e.x)
        if not act:
            return
        kind, key = act
        try:
            if kind == "pick":
                self.tab_open(key)
            elif kind == "close" and self.on_close:
                self.on_close(key)
            elif kind == "add" and self.on_add:
                self.on_add()
        except Exception:
            buglog.caught()
        self.paint()

    # ---- drawing
    def _box(self, t, x, x1, on, over):
        face = t.c("surface_high", t.c("hover")) if on else t.c("hover") if over else ""
        return self.create_rectangle(x, 4, x1, self.H - 1, fill=face, outline=t.c("border"))

    def paint(self):
        from .. import themes as TH
        t = TH.ST.theme
        if t is None:
            return
        self.delete("all")
        self.hits = []
        w = max(self.winfo_width(), 2)
        cur = self.tab_now()
        close = self.closable()
        with TH.raw():
            # r185 owner, 9 Dec: the tab row sits on its own raised strip with a line under it; each tab is a box, the
            # open one filled, bold and underlined in the accent
            bg = t.c("surface_raised", t.c("surface"))
            self.configure(bg=bg)
            self.create_line(0, self.H - 1, w, self.H - 1, fill=t.c("border"))
            x = 16
            for item in self.tab_list():
                key, title = item if isinstance(item, tuple) else (item, item)
                on = key == cur
                over = self.hover in (("pick", key), ("close", key))
                tid = self.create_text(x + 16, self.H // 2, text=title, anchor="w",
                                       font=("Segoe UI", 10, "bold" if on else "normal"),
                                       fill=t.c("text_strong") if on else t.c("text"))
                bb = self.bbox(tid) or (x, 0, x + 60, self.H)
                x1 = bb[2] + 16
                if close:
                    cx = x1 - 4
                    self.create_text(cx, self.H // 2, text=self.CLOSE, anchor="w", font=("Segoe UI", 11),
                                     fill=t.c("text") if self.hover == ("close", key) else t.c("text_muted"))
                    x1 = cx + 22
                    self.hits.append((cx - 4, x1, ("close", key)))
                self.tag_lower(self._box(t, x, x1, on, over))
                if on:
                    self.create_rectangle(x, self.H - 4, x1, self.H - 1, fill=t.c("accent"), outline="")
                self.hits.append((x, x1, ("pick", key)))          # after its ×, so the × is found first
                x = x1 + 4
            if self.on_add is not None:
                over = self.hover == ("add", None)
                x1 = x + 34
                self.tag_lower(self._box(t, x, x1, False, over))
                self.create_text((x + x1) // 2, self.H // 2, text=self.ADD, font=("Segoe UI", 12, "bold"),
                                 fill=t.c("text") if over else t.c("text_muted"))
                self.hits.append((x, x1, ("add", None)))
