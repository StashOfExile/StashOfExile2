"""Card lab: try the three price check card layouts (soe2/pccard.py) in an overlay window, with sample items.

Run from the app folder: py tools/card_lab.py (or tools\\card_lab.bat). Nothing is searched. The window's size and
place are kept in card_lab.json in the app's data folder; your settings are not written.
Use it to judge the look, and whether the card flickers, lags or breaks when you resize it or its price changes.
"""
import os
import random
import sys
import time
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.pccard import LAYOUTS, CardView

SAMPLES = {
    "Waystone": dict(
        id="waystone", top="Waystone · Tier 15 · ilvl 80", corrupted=True, mod_count=6,
        head=[("+16%", "Item Rarity"), ("+7%", "Pack Size"), ("+67%", "Monster Rarity")],
        sub=[("Effectiveness", "+16%"), ("Drop Chance", "+90%")],
        mods=[("25% more Monster Life", "T1", 1), ("16% increased Monster Damage", "T2", 1),
              ("Monsters deal 16% of Damage as Extra Fire", "T2", 1), ("Monsters have 29% chance to Poison on Hit", "T3", 0),
              ("Monsters have 222% increased Critical Hit Chance", "T1", 0), ("Players have 20% less Recovery Rate", "T2", 1)],
        price="≈ 2 chaos", basis="5 cheapest of 21",
        rows=[("1 chaos", 5, "1 d ago", "Rarity +15% · Pack +7% · Mon. Rarity +62%"),
              ("2 chaos", 5, "4 h ago", "Rarity +16% · Pack +8% · Mon. Rarity +64%"),
              ("2 chaos", 4, "20 h ago", "Rarity +14% · Pack +7% · Mon. Rarity +60%"),
              ("5 chaos", 6, "9 h ago", "Rarity +17% · Pack +9% · Mon. Rarity +70%"),
              ("10 Vaal Orb", 5, "1 d ago", "Rarity +16% · Pack +9% · Mon. Rarity +67%")]),
    "Boots": dict(
        id="boots", top="Boots · ilvl 83 · 1 socket", corrupted=False, mod_count=6,
        head=[("254", "Evasion"), ("30%", "Move Speed"), ("42%", "Total Ele. Res.")],
        sub=[("Quality", "+20%"), ("Sockets", "1")],
        mods=[("42% total Elemental Resistance", "T5", 1), ("30% increased Movement Speed", "T5", 1),
              ("+36 to maximum Life", "T4", 0), ("20% increased Rarity of Items found", "T3", 0),
              ("+26% to Chaos Resistance", "T6", 1), ("+7% to Chaos Resistance", "", 0, "rune")],
        price="≈ 2 divine", basis="5 cheapest of 30",
        rows=[("40 exalted", 4, "6 d ago", "Evasion 242 · Move 30% · Ele. Res. 41%"),
              ("1 divine", 4, "2 d ago", "Evasion 260 · Move 30% · Ele. Res. 44%"),
              ("1 divine", 4, "3 h ago", "Evasion 238 · Move 30% · Ele. Res. 40%"),
              ("2 divine", 4, "20 h ago", "Evasion 251 · Move 30% · Ele. Res. 45%"),
              ("4 divine", 4, "9 h ago", "Evasion 270 · Move 30% · Ele. Res. 47%")]),
    "Amulet": dict(
        id="amulet", top="Amulet · ilvl 82", corrupted=True, flags=("mirrored",), mod_count=6,
        head=[("+48", "Spirit"), ("+3", "Skill Levels"), ("38%", "Total Ele. Res.")],
        sub=[],
        mods=[("+12 to all Attributes", "", 1, "implicit"), ("+3 to Level of all Spell Skills", "T1", 1, "fractured"),
              ("+48 to Spirit", "T2", 1, "desecrated"), ("+38% to Fire Resistance", "T3", 1, "crafted"),
              ("Allocates Heavy Buffer", "", 0, "enchant"), ("+141 to maximum Life", "T2", 0)],
        price="≈ 40 divine", basis="5 cheapest of 8",
        rows=[("28 divine", 3, "1 d ago", "Spirit +44 · Skill Levels +3 · Ele. Res. 31%"),
              ("35 divine", 4, "6 h ago", "Spirit +46 · Skill Levels +3 · Ele. Res. 36%"),
              ("40 divine", 4, "2 d ago", "Spirit +48 · Skill Levels +3 · Ele. Res. 38%"),
              ("55 divine", 4, "3 d ago", "Spirit +50 · Skill Levels +3 · Ele. Res. 40%"),
              ("2 mirror", 4, "5 d ago", "Spirit +52 · Skill Levels +3 · Ele. Res. 42%")]),
    "Bow": dict(
        id="bow", top="Bow · ilvl 82 · Quality +20%", corrupted=False, mod_count=6,
        head=[("412", "Total DPS"), ("298", "Physical DPS"), ("114", "Elemental DPS")],
        sub=[("Attacks per Second", "1.32"), ("Critical Hit Chance", "5%")],
        mods=[("164% increased Physical Damage", "T2", 1), ("Adds 34 to 58 Physical Damage", "T3", 1),
              ("Adds 41 to 132 Lightning Damage", "T2", 1), ("10% increased Attack Speed", "T4", 1),
              ("+4 to Level of all Projectile Skills", "T2", 0, "fractured"), ("+86 to Accuracy Rating", "", 0, "crafted")],
        price="≈ 12 divine", basis="5 cheapest of 17",
        rows=[("8 divine", 4, "2 d ago", "Total DPS 388 · Physical DPS 280 · Elemental DPS 108"),
              ("10 divine", 4, "5 h ago", "Total DPS 401 · Physical DPS 291 · Elemental DPS 110"),
              ("12 divine", 4, "1 d ago", "Total DPS 415 · Physical DPS 300 · Elemental DPS 115"),
              ("15 divine", 4, "3 d ago", "Total DPS 430 · Physical DPS 312 · Elemental DPS 118"),
              ("20 divine", 4, "9 h ago", "Total DPS 452 · Physical DPS 331 · Elemental DPS 121")]),
    "Gloves": dict(
        id="gloves", top="Gloves · ilvl 82 · Quality +30%", corrupted=False, mod_count=6,
        head=[("290", "Energy Shield"), ("+118", "Mana"), ("12%", "Cast Speed")],
        sub=[("Requires", "Level 80, 101 Int")],
        mods=[("+118 to maximum Mana", "T1", 1), ("99% increased Energy Shield", "T1", 1),
              ("+58 to maximum Energy Shield", "T1", 1), ("34% increased Critical Damage Bonus", "C", 0),
              ("11% chance to Gain Arcane Surge when you deal a Critical Hit", "T1", 0),
              ("12% increased Cast Speed", "T1", 1)],
        price="≈ 6 divine", basis="5 cheapest of 12",
        rows=[("4 divine", 4, "2 d ago", "ES 281 · Mana +110 · Cast 11%"),
              ("5 divine", 4, "1 d ago", "ES 285 · Mana +115 · Cast 12%"),
              ("6 divine", 5, "8 h ago", "ES 292 · Mana +120 · Cast 12%"),
              ("8 divine", 5, "3 d ago", "ES 300 · Mana +122 · Cast 12%"),
              ("12 divine", 6, "5 h ago", "ES 310 · Mana +124 · Cast 12%")]),
}


def item_of(s):
    return dict(s, mods=[{"text": m[0], "tier": m[1], "on": bool(m[2]), "kind": m[3] if len(m) > 3 else "explicit"}
                         for m in s["mods"]])


def listings_of(s, item):
    mine = [(m["text"], m["kind"]) for m in item["mods"] if m["on"]]
    out = []
    for i, (price, match, when, stats) in enumerate(s["rows"]):
        mods = [(t, True, k) for t, k in mine[:3]] + [("+40 to maximum Life", False, "explicit")]
        out.append({"price": price, "match": match, "of": len(item["mods"]), "when": when, "stats": stats,
                    "mods": mods, "corrupted": s["corrupted"], "flags": s.get("flags") or ()})
    return out


def palette():
    """The app's theme, read from your settings (nothing is written), as the overlay windows use it."""
    from soe2.config import SETTINGS
    from soe2.overlaywin import theme_palette
    from soe2.style import apply_look
    from soe2.themes import pick_id
    apply_look(pick_id(SETTINGS.get("theme")))
    return dict(theme_palette())


class Lab:
    def __init__(self, root):
        from soe2.style import setup_style
        self.root = root
        self.P = P = palette()
        setup_style(root)
        try:
            from soe2.overlaywin import OverlayWindow
            from soe2.config import load_json
            from soe2.pccard import first_size
            w, h = first_size(root)
            geo = load_json("card_lab.json", {}).get("geo") or (120, 40, w, h)
            self.win = OverlayWindow(root, "Card lab", "⚖", tuple(geo), opacity=255, locked=False,
                                     min_size=(320, 260), on_close=root.destroy, follow_game=False,
                                     resizable=True, lockable=False, palette=P, on_moved=self.moved)
            body = self.win.body
            self.win.show()
        except Exception:
            self.win = tk.Toplevel(root)
            self.win.title("Card lab")
            self.win.geometry("430x820+120+80")
            self.win.protocol("WM_DELETE_WINDOW", root.destroy)
            body = self.win
        body.configure(bg=P["bg"])
        band = P.get("band", P["bg"])
        bar = tk.Frame(body, bg=band)
        bar.pack(fill="x")
        self.layout = tk.StringVar(value=LAYOUTS[0][1])
        self.sample = tk.StringVar(value="Waystone")
        tk.Label(bar, text="Layout", bg=band, fg=P["muted"]).pack(side="left", padx=(8, 4), pady=8)
        lc = ttk.Combobox(bar, textvariable=self.layout, values=[n for _k, n in LAYOUTS], width=10, state="readonly")
        lc.pack(side="left")
        tk.Label(bar, text="Item", bg=band, fg=P["muted"]).pack(side="left", padx=(12, 4))
        ic = ttk.Combobox(bar, textvariable=self.sample, values=list(SAMPLES), width=9, state="readonly")
        ic.pack(side="left")
        lc.bind("<<ComboboxSelected>>", lambda _e: self.draw())
        ic.bind("<<ComboboxSelected>>", lambda _e: self.new_item())
        bar2 = tk.Frame(body, bg=band)
        bar2.pack(fill="x")
        self.auto = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar2, text="New price every second", variable=self.auto, command=self.tick).pack(
            side="left", padx=8, pady=(0, 8))
        self.stat = tk.Label(body, text="", bg=band, fg=P["muted"], anchor="w")
        self.stat.pack(fill="x", ipadx=8, ipady=2)
        tk.Frame(body, bg=P["line"], height=1).pack(fill="x")

        box = tk.Frame(body, bg=P["bg"])
        box.pack(fill="both", expand=True)
        cv = tk.Canvas(box, bg=P["bg"], highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(box, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(cv, bg=P["bg"])
        wid = cv.create_window((0, 0), window=inner, anchor="nw", width=400)
        self.draw_ms = 0.0
        self.settle_ms = 0.0

        def apply(width):                     # (only once the resize stops: the card keeps its width meanwhile)
            t0 = time.perf_counter()
            cv.itemconfigure(wid, width=width)
            self._settle_t0 = t0
        cv.bind("<Configure>", lambda e: self.view.resized(e.width, apply))
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=(0, 0, e.width, e.height)))

        def wheel(e):
            cv.yview_scroll(-1 if (getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4) else 1, "units")
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.win.bind_all(ev, wheel)
        self.cv = cv
        self.view = CardView(inner, P, on_toggle=self.toggled, on_settled=self.settled)
        self.new_item()

    def moved(self, x, y, w, h):
        """The window was moved or resized: remembered for the next start."""
        from soe2.config import save_json
        save_json("card_lab.json", {"geo": [x, y, w, h]})

    def key(self):
        return next(k for k, n in LAYOUTS if n == self.layout.get())

    def new_item(self):
        s = SAMPLES[self.sample.get()]
        self.item = item_of(s)
        self.draw()

    def show_stat(self):
        self.stat.configure(text=f"Draw {self.draw_ms:.0f} ms · Resize {self.settle_ms:.0f} ms")

    def draw(self):
        t0 = time.perf_counter()
        self.view.show(self.item, listings_of(SAMPLES[self.sample.get()], self.item), self.key())
        self.root.update_idletasks()
        self.draw_ms = (time.perf_counter() - t0) * 1000
        self.show_stat()

    def settled(self):
        self.root.update_idletasks()
        self.settle_ms = (time.perf_counter() - getattr(self, "_settle_t0", time.perf_counter())) * 1000
        self.show_stat()

    def toggled(self, i):
        if i is not None:
            m = self.item["mods"][i]
            m["on"] = not m["on"]
        self.draw()

    def new_price(self):
        """What a price refresh does: a new number in the same card."""
        n = random.randint(1, 9)
        self.item["price"] = f"≈ {n} {self.item['price'].split(' ', 2)[-1]}"
        self.draw()

    def tick(self):
        if self.auto.get():
            self.new_price()
            self.root.after(1000, self.tick)


def main():
    root = tk.Tk()
    root.withdraw()
    Lab(root)
    root.mainloop()


if __name__ == "__main__":
    main()
