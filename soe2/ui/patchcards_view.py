"""Game Search Compare's Changes view, owner's mockups D and C, 13 Dec 2026: new and removed entries as chips,
changed numbers as cards three across. One canvas, drawn from soe2/core/patchcards.py data; a click on a card or a
chip opens that entry in the Side by side view.

    view = PatchNotesView(parent, bg, on_open=lambda name, group: ...)
    view.set_data(cards, new, gone, groups=(changed group, removed group))"""
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from ..core import changemark, patchcards
from ..style import C

CHIPS_SHOWN = 30
PAD, GAP = 16, 10

# New player text, waiting on the owner's OK: r202 lists every string here.
HEAD_NEW = changemark.say("added", "New uniques and gems")
HEAD_GONE = changemark.say("removed", "Removed uniques and gems")
HEAD_CHANGED = changemark.say("changed", "Changed numbers")
NOTE_CHANGED = "Wording-only changes hidden"
EMPTY = "No changes between these patches."
NOTHING_MATCHED = "Nothing matched. Try fewer words."
WAY_WORD = {"higher": "▲ higher", "lower": "▼ lower", "": ""}


class PatchNotesView(tk.Frame):
    def __init__(self, parent, bg, on_open=None):
        super().__init__(parent, bg=bg)
        self.bg, self.on_open = bg, on_open
        self.sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas_yview)
        self.sb.pack(side="right", fill="y")
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=1, highlightbackground=bg,
                                highlightcolor=C["accent"], bd=0, yscrollcommand=self.sb.set, takefocus=1)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.fonts = {
            "head": tkfont.Font(family="Segoe UI", size=11, weight="bold"),
            "note": tkfont.Font(family="Segoe UI", size=9),
            "chip": tkfont.Font(family="Segoe UI", size=9),
            "name": tkfont.Font(family="Segoe UI", size=10, weight="bold"),
            "kind": tkfont.Font(family="Segoe UI", size=8),
            "line": tkfont.Font(family="Segoe UI", size=10),
            "num": tkfont.Font(family="Segoe UI", size=10, weight="bold"),
        }
        self.cards, self.new, self.gone, self.groups, self.searched = [], [], [], (None, None), False
        self.opened_more = set()
        self.hits, self.width, self.total = [], 0, 0
        self.canvas.bind("<Configure>", self._configure)
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<Motion>", self._motion)
        for key, step in (("<Up>", -1), ("<Down>", 1), ("<Prior>", -10), ("<Next>", 10)):
            self.canvas.bind(key, lambda _e, s=step: self._scroll(s))
        self._hooked = None
        self.bind("<Map>", lambda _e: self._hook(), add="+")

    # ---------------------------------------------------------------- data
    def set_data(self, cards, new, gone, groups=(None, None), searched=False):
        """Draw again only when something changed; the scroll stays where it is."""
        key = ([c["n"] for c in cards], list(new), list(gone), tuple(groups), bool(searched))
        if key == getattr(self, "_key", None):
            return
        self._key = key
        self.cards, self.new, self.gone, self.groups, self.searched = cards, list(new), list(gone), groups, searched
        self._draw()

    # ---------------------------------------------------------------- scrolling
    def canvas_yview(self, *a):
        self.canvas.yview(*a)

    def _scroll(self, units):
        if self.total > self.canvas.winfo_height():
            self.canvas.yview_scroll(units * 3, "units")

    def _hook(self):
        top = self.winfo_toplevel()
        if self._hooked is top:
            return
        self._hooked = top
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            top.bind(ev, self._wheel, add="+")

    def _over_me(self, e):
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except (tk.TclError, KeyError):
            return False
        while w is not None:
            if w is self:
                return True
            w = w.master
        return False

    def _wheel(self, e):
        if not self.winfo_exists() or not self.winfo_ismapped() or not self._over_me(e):
            return
        down = e.num == 5 if getattr(e, "num", None) in (4, 5) else e.delta < 0
        self._scroll(1 if down else -1)

    def _configure(self, e):
        if abs(e.width - self.width) > 2:
            self.width = e.width
            self._draw()

    # ---------------------------------------------------------------- clicks
    def _hit(self, e):
        x, y = self.canvas.canvasx(e.x), self.canvas.canvasy(e.y)
        return next((h for h in self.hits if h[0] <= x <= h[2] and h[1] <= y <= h[3]), None)

    def _motion(self, e):
        self.canvas.config(cursor="hand2" if self._hit(e) else "")

    def _click(self, e):
        self.canvas.focus_set()
        h = self._hit(e)
        if not h:
            return
        what, value = h[4], h[5]
        if what == "more":
            self.opened_more.add(value)
            self._draw()
        elif self.on_open is not None:
            self.on_open(*value)

    # ---------------------------------------------------------------- drawing
    def _draw(self):
        cv = self.canvas
        cv.delete("all")
        self.hits = []
        w = max(self.width or cv.winfo_width(), 200)
        y = 8
        if not (self.cards or self.new or self.gone):
            cv.create_text(w // 2, 40, text=NOTHING_MATCHED if self.searched else EMPTY, fill=C["muted"],
                           font=self.fonts["line"])
            self._done(80)
            return
        changed_group, removed_group = self.groups
        if self.new:
            y = self._heading(y, w, HEAD_NEW, len(self.new), C[changemark.MARK["added"][1]])
            y = self._chips(y, w, "new", self.new, changed_group)
        if self.gone:
            y = self._heading(y, w, HEAD_GONE, len(self.gone), C[changemark.MARK["removed"][1]])
            y = self._chips(y, w, "gone", self.gone, removed_group)
        if self.cards:
            y = self._heading(y, w, HEAD_CHANGED, len(self.cards), C[changemark.MARK["changed"][1]], NOTE_CHANGED)
            y = self._grid(y, w)
        self._done(y + PAD)

    def _done(self, height):
        self.total = height
        self.canvas.config(scrollregion=(0, 0, max(self.width, 1), height))

    def _heading(self, y, w, text, count, color, note=""):
        y += 10
        f = self.fonts["head"]
        self.canvas.create_text(PAD, y, text=text.upper(), anchor="nw", fill=color, font=f)
        self.canvas.create_text(PAD + f.measure(text.upper()) + 10, y, text=f"{count:,}", anchor="nw",
                                fill=C["accent"], font=f)
        if note:
            self.canvas.create_text(w - PAD, y + 2, text=note, anchor="ne", fill=C["muted"], font=self.fonts["note"])
        return y + f.metrics("linespace") + 8

    def _chips(self, y, w, kind, names, group):
        f = self.fonts["chip"]                      # r202 owner: struck-through gray was hard to read
        h = f.metrics("linespace") + 6
        shown = names if kind in self.opened_more else names[:CHIPS_SHOWN]
        items = [(n, "open") for n in shown]
        if len(shown) < len(names):
            items.append((f"+ {len(names) - len(shown)} more", "more"))
        x = PAD
        for text, what in items:
            font = self.fonts["chip"] if what == "more" else f
            cw = font.measure(text) + 16
            if x + cw > w - PAD and x > PAD:
                x, y = PAD, y + h + 6
            self.canvas.create_rectangle(x, y, x + cw, y + h, outline=C["accent"] if what == "more" else C["line"],
                                         fill=C["panel"])
            fg = C["accent"] if what == "more" else (C["steel"] if kind == "gone" else C["text"])
            self.canvas.create_text(x + 8, y + 3, text=text, anchor="nw", fill=fg, font=font)
            self.hits.append((x, y, x + cw, y + h, what, kind if what == "more" else (text, group)))
            x += cw + 6
        return y + h + 10

    def _columns(self, w):
        inner = w - 2 * PAD
        return 3 if inner >= 720 else 2 if inner >= 440 else 1

    def _grid(self, y, w):
        cols = self._columns(w)
        cw = (w - 2 * PAD - GAP * (cols - 1)) // cols
        for start in range(0, len(self.cards), cols):
            row = self.cards[start:start + cols]
            heights = [self._card(c, PAD + i * (cw + GAP), y, cw, draw=False) for i, c in enumerate(row)]
            tall = max(heights)
            for i, c in enumerate(row):
                x = PAD + i * (cw + GAP)
                self.canvas.create_rectangle(x, y, x + cw, y + tall, outline=C["line"], fill=C["bg"])
                self._card(c, x, y, cw, draw=True)
                self.hits.append((x, y, x + cw, y + tall, "open", (c["n"], c["row"].get("g"))))
            y += tall + GAP
        return y

    def _card(self, c, x, y, cw, draw):
        """One card at x, y, cw wide -> its height. draw=False only measures."""
        f, cv = self.fonts, self.canvas
        top = y
        y += 8
        way = WAY_WORD.get(c["way"], "")
        nw = cw - 24 - (f["kind"].measure(way) + 8 if way else 0)
        if draw and way:
            cv.create_text(x + cw - 12, y + 2, text=way, anchor="ne", font=f["kind"],
                           fill=C["green"] if c["way"] == "higher" else C["red"])
        y = self._runs([(c["n"].upper(), "name", C["accent"])], x + 12, y, nw, draw)
        if draw:
            cv.create_text(x + 12, y, text=c["c"], anchor="nw", fill=C["muted"], font=f["kind"])
        y += f["kind"].metrics("linespace") + 4
        before, num, after = patchcards.split_line(c["line"], c["now"])
        runs = [(before, "line", C["text"]), (num, "num", C["accent"]), (after, "line", C["text"]),
                ("  was ", "line", C["muted"]), (c["was"], "num", C["steel"])]
        y = self._runs(runs, x + 12, y, cw - 24, draw)
        if c["lines"] > 1:
            more = f"+ {c['lines'] - 1} more"
            if draw:
                cv.create_text(x + 12, y + 2, text=more, anchor="nw", fill=C["muted"], font=f["kind"])
            y += f["kind"].metrics("linespace") + 2
        return y + 8 - top

    def _runs(self, runs, x0, y, width, draw):
        """Word-wrap runs of (text, font key, color) into width -> the y under the last line."""
        fonts = self.fonts
        x, line_h = x0, max(fonts[k].metrics("linespace") for _t, k, _c in runs)
        for text, key, color in runs:
            font = fonts[key]
            for i, word in enumerate(str(text).split(" ")):
                piece = (" " if i else "") + word
                if not piece:
                    continue
                pw = font.measure(piece)
                if x + pw > x0 + width and x > x0:
                    x, y = x0, y + line_h
                    piece, pw = word, font.measure(word)
                if draw:
                    self.canvas.create_text(x, y, text=piece, anchor="nw", fill=color, font=font)
                x += pw
        return y + line_h
