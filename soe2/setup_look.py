"""Setup's two picture steps: the app's theme, and the Overlay's layout and style. Both show it big before you pick,
and both name the page it lives on.

GGG ToS: it only draws in the app's own window."""
import tkinter as tk

from . import buglog
from .style import C

SCENE = "#241c14"                       # behind the Overlay's preview: a dark, plain ground, no game picture
LAYOUTS = (("panel", "Panel", "Tall and narrow."), ("split", "Split", "Two small halves."),
           ("xpbar", "Bar", "One wide strip."))
NEW = ("bloodsteel", "ledger")
PANEL_H = 436                           # a Panel at 100 %: the taller of the new two
ABOUT = {"bloodsteel": "Dark steel with a thin red line.", "ledger": "Flat and purple. Its Panel is two windows."}
THEME_PLACE, LOOK_PLACE = ("Settings", "Appearance"), ("Overlay", "Quick settings")


def place_strip(parent, what, place, bg, small=False):
    """Where to find this again, as a place in the menu. small: no box, for a short screen's footer."""
    pan = bg if small else C["panel"]
    f = tk.Frame(parent, bg=pan, highlightthickness=0 if small else 1, highlightbackground=C["line"])
    r = tk.Frame(f, bg=pan)
    r.pack(pady=0 if small else 8)
    size = 10 if small else 14
    tk.Label(r, text=what, bg=pan, fg=C["muted"], font=("Segoe UI", 9 if small else 11)).pack(side="left", padx=(0, 8))
    for i, p in enumerate(place):
        if i:
            tk.Label(r, text="›", bg=pan, fg=C["muted"], font=("Segoe UI", size, "bold")).pack(side="left", padx=8)
        tk.Label(r, text=p, bg=pan, fg=C["accent"], font=("Segoe UI", size, "bold")).pack(side="left")
    return f


def clickable(w, fn):
    """The whole card answers: each part of it, and Enter or Space on the card."""
    for c in [w] + list(w.winfo_children()):
        c.bind("<Button-1>", lambda _e: fn())
        c.configure(cursor="hand2")
    w.configure(takefocus=1)
    for k in ("<Return>", "<space>"):
        w.bind(k, lambda _e: fn())


class ThemeStep(tk.Frame):
    """The app in the picked theme, big, over a card for each theme. short: the room in px on a short screen, else 0."""
    COLS = 5

    def __init__(self, parent, current, on_pick, shape, width, short=False):
        from . import themepick, themes as TH
        super().__init__(parent, bg=C["panel2"])
        self.packs, self.current, self.on_pick, self.shape = list(TH.ordered()), current, on_pick, shape
        self.draw = themepick.draw
        self.pw, self.ph = (min(width - 48, 930), max(170, min(330, short - 334)) if short else 330)
        self.cv = TH.self_painted(tk.Canvas(self, width=self.pw, height=self.ph, highlightthickness=0))
        self.cv.pack()
        grid = tk.Frame(self, bg=C["panel2"])
        grid.pack(pady=(4 if short else 12, 0))
        self.cards = {}
        for i, t in enumerate(self.packs):
            c = TH.self_painted(tk.Canvas(grid, width=(width - 48) // self.COLS - 8, height=52 if short else 66, highlightthickness=0))
            c.grid(row=i // self.COLS, column=i % self.COLS, padx=4, pady=1 if short else 4)
            clickable(c, lambda t=t: self.pick(t.id))
            c.bind("<Enter>", lambda _e, t=t: self.show(t.id))
            c.bind("<Leave>", lambda _e: self.show(self.current))
            self.cards[t.id] = c
        self.paint()
        self.show(current)

    def paint(self):
        for t in self.packs:
            c, on = self.cards[t.id], t.id == self.current
            w, h = int(c.cget("width")), int(c.cget("height"))
            c.delete("all")
            c.create_rectangle(1, 1, w - 2, h - 2, fill=t.c("chassis"), outline=C["accent"] if on else t.c("border"),
                               width=3 if on else 1)
            c.create_rectangle(4, 4, w - 5, 20, fill=t.c("surface_raised"), outline="")
            c.create_rectangle(10, 9, 44, 15, fill=t.c("accent"), outline="")
            c.create_rectangle(50, 10, 90, 14, fill=t.c("text_muted"), outline="")
            c.create_text(10, h - 22, text=("✓  " if on else "") + t.name, anchor="w", fill=t.c("text_strong"),
                          font=("Segoe UI", 10, "bold"))

    def show(self, tid):
        t = next((t for t in self.packs if t.id == tid), None)
        if t is not None:
            self.draw(self.cv, t, w=self.pw, h=self.ph, shape=self.shape())

    def pick(self, tid):
        self.current = tid
        self.paint()
        self.show(tid)
        self.on_pick(tid)


def layout_icon(cv, kind, col, line):
    """A small drawing of where the Overlay sits: the screen, and the Overlay's windows lit."""
    cv.create_rectangle(1, 1, 106, 62, fill=C["panel"], outline=line)
    boxes = {"panel": ((8, 8, 34, 48),), "split": ((20, 46, 48, 56), (59, 46, 87, 56)), "xpbar": ((26, 52, 82, 58),)}
    for b in boxes[kind]:
        cv.create_rectangle(*b, fill=col, outline="")


class LookStep(tk.Frame):
    """Layout as three pictures, then the style: names at the left, the real Overlay at the right."""

    def __init__(self, parent, layout, style, on_change, preview, width, short=False):
        from .ovstylepick import ABOUT as OLD
        from .ovlight import STYLES
        super().__init__(parent, bg=C["panel2"])
        self.layout, self.style, self.on_change, self.preview = layout, style, on_change, preview
        self._hover = self._want = self.shown = None
        self.about = dict(OLD, **ABOUT)
        self.names = dict(STYLES, bloodsteel="Bloodsteel", ledger="Ledger")
        self.title("Layout", "All three move anywhere.")
        low_screen = bool(short) and short < 690              # (a 720p screen: the layouts by name, no pictures)
        row = tk.Frame(self, bg=C["panel2"])
        row.pack(fill="x", pady=(0, 2) if short else (4, 12))
        self.lay = {}
        for i, (k, name, what) in enumerate(LAYOUTS):
            row.columnconfigure(i, weight=1, uniform="l")
            f = tk.Frame(row, bg=C["panel2"], highlightthickness=2, padx=8, pady=1 if low_screen else 4 if short else 8)
            f.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0 if i == 2 else 6))
            cv = tk.Canvas(f, width=108, height=64, bg=C["panel2"], highlightthickness=0)
            if not low_screen:
                cv.pack(side="left", padx=(0, 8))
            n = tk.Label(f, text=name, bg=C["panel2"], font=("Segoe UI", 12, "bold"), anchor="w")
            n.pack(anchor="w", pady=(0 if low_screen else 8, 0), side="left" if low_screen else "top")
            tk.Label(f, text=what, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                     wraplength=(width - 60) // 3 - 150).pack(anchor="w", side="left" if low_screen else "top",
                                                              padx=(10 if low_screen else 0, 0))
            clickable(f, lambda k=k: self.pick(layout=k))
            self.lay[k] = (f, cv, n)
        self.title("Style")
        low = tk.Frame(self, bg=C["panel2"])
        low.pack(fill="both", expand=True, pady=(0 if short else 4, 0))
        left = tk.Frame(low, bg=C["panel2"])
        left.pack(side="left", fill="y", padx=(0, 16))
        self.rows = {}
        for k in list(NEW) + [k for k in STYLES if k not in NEW]:
            big = k in NEW and not short
            f = tk.Frame(left, bg=C["panel2"], highlightthickness=2, padx=8, pady=4 if big else 1)
            if short:                                        # (two columns of names)
                i = len(self.rows)
                f.configure(pady=0)
                f.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0, 4), pady=(0, 1))
            else:
                f.pack(fill="x", pady=(0, 6 if big else 1))
            n = tk.Label(f, bg=C["panel2"], font=("Segoe UI", 12 if big else 10, "bold" if big else "normal"), anchor="w", width=17 if short else 20)
            n.pack(fill="x")
            clickable(f, lambda k=k: self.pick(style=k))
            for x in (f, n):                                 # r236 owner: hover showed no preview on Windows, so any
                for e in ("<Enter>", "<Motion>"):            # movement on the row or its name counts
                    x.bind(e, lambda _e, k=k: self.hover(k), add="+")
                x.bind("<Leave>", lambda _e: self.hover(None), add="+")
            self.rows[k] = (f, n)
        self.host = tk.Frame(low, bg=SCENE, width=width - (340 if short else 260), height=max(200, min(500, short - (230 if low_screen else 276))) if short else 500)
        self.host.pack(side="left", fill="both", expand=True)
        self.host.pack_propagate(False)
        self.note = tk.Label(self, text="", bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 10), anchor="e")
        self.note.pack(fill="x", pady=(0 if short else 4, 0))
        self.paint()
        self.show(style)

    def title(self, t, more=""):
        r = tk.Frame(self, bg=C["panel2"])
        r.pack(fill="x")
        tk.Label(r, text=t, bg=C["panel2"], fg=C["text"], font=("Segoe UI", 12, "bold")).pack(side="left")
        if more:
            tk.Label(r, text=more, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 10)).pack(side="left", padx=(8, 0))

    def paint(self):
        for k, (f, cv, n) in self.lay.items():
            on = k == self.layout
            f.configure(highlightbackground=C["accent"] if on else C["line"], highlightcolor=C["accent"])
            n.configure(fg=C["accent"] if on else C["text"], text=("✓ " if on else "") + dict((a, b) for a, b, _c in LAYOUTS)[k])
            cv.delete("all")
            layout_icon(cv, k, C["accent"] if on else C["muted"], C["line"])
        for k, (f, n) in self.rows.items():
            on = k == self.style
            f.configure(highlightbackground=C["accent"] if on else (C["line"] if k in NEW else C["panel2"]), highlightcolor=C["accent"])
            n.configure(fg=C["accent"] if on else C["text"], text=("✓ " if on else "") + self.names[k] + ("   NEW" if k in NEW else ""))

    def hover(self, style):
        """The style under the mouse, drawn once the mouse rests on it; off the list, the picked one again."""
        style = style or self.style
        if style == self._want:
            return
        self._want = style
        if self._hover is not None:
            self.after_cancel(self._hover)
        self._hover = self.after(60, self.hover_now)

    def hover_now(self):
        self._hover = None
        if self._want != self.shown:
            self.show(self._want)

    def show(self, style):
        self.shown = self._want = style
        for c in self.host.winfo_children():
            c.destroy()
        box = tk.Frame(self.host, bg=SCENE)
        box.place(relx=.5, rely=.5, anchor="center")
        try:
            if style in NEW:
                from . import ovframes as F
                key = {"xpbar": "bar"}.get(self.layout, self.layout)
                room = self.host.winfo_reqwidth() - 24
                k = {"panel": 1.08 * F.SIZE[style], "split": F.SPLIT, "bar": min(1.0, room / 774)}[key]
                if key == "panel":                               # (the whole Panel, however tall the picture is)
                    k = min(k, (self.host.winfo_reqheight() - 24) / PANEL_H * F.SIZE[style])
                draws = {"panel": [lambda cv, p=p: F.draw_panel(cv, style, k, piece=p) for p in F.pieces(style)],
                         "split": [lambda cv: F.draw_split(cv, style, k, "run"), lambda cv: F.draw_split(cv, style, k, "tools")],
                         "bar": [lambda cv: F.draw_bar(cv, style, k)]}[key]
                for d in draws:
                    cv = tk.Canvas(box, bg=SCENE, highlightthickness=0)
                    cv.page = d(cv)
                    cv.page.behind(SCENE)
                    cv.pack(pady=4)
            else:
                self.preview(box, style, self.host.winfo_reqwidth() - 24, self.layout)
        except Exception:
            buglog.caught()
        self.note.configure(text=self.about.get(style, "").split(". Takes")[0].rstrip(".") + ".")

    def pick(self, layout=None, style=None):
        self.layout, self.style = layout or self.layout, style or self.style
        self.paint()
        self.show(self.style)
        self.on_change(self.layout, self.style)


class PriceStep(tk.Frame):
    """Where a price check on the Overlay lists what others ask: under the item's mods or beside it. Each choice is a
    small drawing of the card with sample words, in its own colors."""
    PICKS = ((False, "Under the mods", "One tall window."), (True, "Beside the item", "Two halves side by side."))
    MODS = (("P1", "+122 to maximum Life"), ("P2", "+28 to Intelligence"), ("S2", "+38% to Fire Resistance"),
            ("S1", "+20% to Chaos Resistance"))
    ASKS = (("1", "Divine Orb", "2 h ago"), ("45", "Exalted Orb", "5 h ago"), ("60", "Exalted Orb", "1 d ago"),
            ("2", "Divine Orb", "1 d ago"))

    def __init__(self, parent, beside, on_change, width, short=0):
        super().__init__(parent, bg=C["panel2"])
        self.beside, self.on_change, self.cards = beside, on_change, {}
        half = (width - 24) // 2
        self.k = max(.72, min(1.0, (short - 230) / 360)) if short else 1.0
        for i, (on, name, what) in enumerate(self.PICKS):
            self.columnconfigure(i, weight=1, uniform="p")
            f = tk.Frame(self, bg=C["panel2"], highlightthickness=2, padx=8, pady=8)
            f.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 6 if i == 0 else 0))
            cv = tk.Canvas(f, width=half - 24, height=round(360 * self.k), bg=SCENE, highlightthickness=0)
            cv.pack()
            n = tk.Label(f, text=name, bg=C["panel2"], font=("Segoe UI", 12, "bold"))
            n.pack(pady=(8, 0))
            tk.Label(f, text=what, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 9)).pack()
            self.draw(cv, half - 24, on)
            clickable(f, lambda on=on: self.pick(on))
            self.cards[on] = (f, cv, n)
        self.paint()

    def pick(self, on):
        self.beside = on
        self.paint()
        self.on_change(on)

    def paint(self):
        for on, (f, _cv, n) in self.cards.items():
            mine = on == self.beside
            f.configure(highlightbackground=C["accent"] if mine else C["line"], highlightcolor=C["accent"])
            n.configure(fg=C["accent"] if mine else C["text"], text=("✓ " if mine else "") + self.PICKS[int(on)][1])

    def draw(self, cv, w, beside):
        """The card as the Overlay draws it: the title in its rarity's color, the mods, the listings."""
        from .ovcard import band, tokens as T
        k, sans = self.k, T.sans()
        mid, row = w // 2, round(24 * k)
        wide = min(w - 16, 470) if beside else min(w - 16, 250)
        x0, y0, y1 = mid - wide // 2, 8, round(352 * k)
        col = wide // 2 if beside else wide

        def text(x, y, s, fill, size=11, anchor="w", bold=False):
            cv.create_text(x, y, text=s, fill=fill, anchor=anchor, font=(sans, -max(9, round(size * k)), "bold" if bold else "normal"))

        def strip(x, y, words):
            cv.create_rectangle(x + 8, y, x + col - 8, y + row - 4, fill=T.WELL_TITLE_BG, outline="")
            text(x + 14, y + row // 2 - 2, words, T.HEAD, 10, bold=True)
            return y + row
        cv.create_rectangle(x0, y0, x0 + wide, y1, fill=T.BG_PANEL, outline=T.FRAME_LINE)
        if beside:
            cv.create_line(x0 + col, y0, x0 + col, y1, fill=T.FRAME_LINE)
        rare = T.RARITY["Rare"]
        tall = round(42 * k)
        img = band.picture(cv, col - 1, tall, rare)
        cv.create_image(x0 + 1, y0 + 1, image=img, anchor="nw")
        self._pics = getattr(self, "_pics", []) + [img]
        text(x0 + col // 2, y0 + tall * .32, "Empyrean Coil", rare, 13, "center", True)
        text(x0 + col // 2, y0 + tall * .72, "Prismatic Ring", rare, 11, "center")
        y = y0 + tall + round(16 * k)
        text(x0 + col - 10, y, "≈ 1 div", T.PRICE_NUM, 14, "e", True)
        y = strip(x0, y + round(12 * k), "MODS")
        for tier, words in self.MODS:
            text(x0 + 14, y + row // 2, tier, T.TIER, 10, bold=True)
            text(x0 + 38, y + row // 2, words, T.MOD)
            y += row
        x = x0 + col if beside else x0
        y = strip(x, y0 + round(10 * k) if beside else y + round(6 * k), "SIMILAR LISTINGS")
        for amt, cur, when in self.ASKS:
            if y + row > y1:
                break
            text(x + 14, y + row // 2, amt, T.TEXT, 11, bold=True)
            text(x + 38, y + row // 2, cur, T.TEXT)
            text(x + col - 12, y + row // 2, when, T.MUTED, 10, "e")
            cv.create_line(x + 10, y + row, x + col - 10, y + row, fill=T.DIVIDER)
            y += row
