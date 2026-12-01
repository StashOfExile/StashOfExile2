"""Card lab: try the three price check card layouts (soe2/pccard.py) in an overlay window, with sample items.

Run from the app folder: py tools/card_lab.py (or tools\\card_lab.bat). Nothing is searched; no settings are written.
Use it to judge the look, and whether the card flickers, lags or breaks when you resize it or it refills.
"""
import os
import random
import sys
import time
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2.pccard import LAYOUTS, CardView  # noqa: E402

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
              ("+26% to Chaos Resistance", "T6", 1), ("+7% to Chaos Resistance", "Rune", 0)],
        price="≈ 2 divine", basis="5 cheapest of 30",
        rows=[("40 exalted", 4, "6 d ago", "Evasion 242 · Move 30% · Ele. Res. 41%"),
              ("1 divine", 4, "2 d ago", "Evasion 260 · Move 30% · Ele. Res. 44%"),
              ("1 divine", 4, "3 h ago", "Evasion 238 · Move 30% · Ele. Res. 40%"),
              ("2 divine", 4, "20 h ago", "Evasion 251 · Move 30% · Ele. Res. 45%"),
              ("4 divine", 4, "9 h ago", "Evasion 270 · Move 30% · Ele. Res. 47%")]),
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
    return dict(s, mods=[{"text": t, "tier": tier, "on": bool(on)} for t, tier, on in s["mods"]])


def listings_of(s, item):
    mine = [m["text"] for m in item["mods"] if m["on"]]
    out = []
    for i, (price, match, when, stats) in enumerate(s["rows"]):
        mods = [(t, True) for t in mine[:3]] + [("+40 to maximum Life", False)]
        out.append({"price": price, "match": match, "of": len(item["mods"]), "when": when, "stats": stats,
                    "mods": mods, "corrupted": s["corrupted"]})
    return out


def palette():
    try:
        from soe2.overlaywin import pal
        P = dict(pal())
    except Exception:
        P = {}
    base = {"bg": "#0c0b09", "text": "#d9d0bf", "muted": "#a99c88", "line": "#3b3427", "field": "#14120f"}
    for k, v in base.items():
        P.setdefault(k, v)
    P["bg"] = "#0c0b09"                     # (the lab shows the game-card look whatever the theme)
    return P


class Lab:
    def __init__(self, root):
        self.root = root
        self.P = P = palette()
        try:
            from soe2.overlaywin import OverlayWindow
            self.win = OverlayWindow(root, "Card lab", "⚖", (120, 80, 430, 820), opacity=255, locked=False,
                                     min_size=(320, 260), on_close=root.destroy, follow_game=False,
                                     resizable=True, lockable=False, palette=P)
            body = self.win.body
            self.win.show()
        except Exception:
            self.win = tk.Toplevel(root)
            self.win.title("Card lab")
            self.win.geometry("430x820+120+80")
            self.win.protocol("WM_DELETE_WINDOW", root.destroy)
            body = self.win
        body.configure(bg=P["bg"])
        bar = tk.Frame(body, bg="#1d1a15")
        bar.pack(fill="x")
        self.layout = tk.StringVar(value=LAYOUTS[0][1])
        self.sample = tk.StringVar(value="Waystone")
        tk.Label(bar, text="Layout", bg=bar["bg"], fg=P["muted"]).pack(side="left", padx=(8, 2), pady=4)
        lc = ttk.Combobox(bar, textvariable=self.layout, values=[n for _k, n in LAYOUTS], width=10, state="readonly")
        lc.pack(side="left")
        tk.Label(bar, text="Item", bg=bar["bg"], fg=P["muted"]).pack(side="left", padx=(8, 2))
        ic = ttk.Combobox(bar, textvariable=self.sample, values=list(SAMPLES), width=9, state="readonly")
        ic.pack(side="left")
        lc.bind("<<ComboboxSelected>>", lambda _e: self.draw())
        ic.bind("<<ComboboxSelected>>", lambda _e: self.new_item())
        bar2 = tk.Frame(body, bg="#1d1a15")
        bar2.pack(fill="x")
        tk.Button(bar2, text="Refill", command=self.refill, bg="#14120f", fg=P["text"], relief="flat",
                  activebackground="#2a2315").pack(side="left", padx=8, pady=4)
        self.auto = tk.BooleanVar(value=False)
        tk.Checkbutton(bar2, text="Auto-refill", variable=self.auto, command=self.tick, bg=bar2["bg"],
                       fg=P["text"], selectcolor="#14120f", activebackground=bar2["bg"]).pack(side="left")
        self.stat = tk.Label(body, text="", bg="#1d1a15", fg=P["muted"], anchor="w")
        self.stat.pack(fill="x", ipadx=8)

        box = tk.Frame(body, bg=P["bg"])
        box.pack(fill="both", expand=True)
        cv = tk.Canvas(box, bg=P["bg"], highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(box, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(cv, bg=P["bg"])
        wid = cv.create_window((0, 0), window=inner, anchor="nw")
        self.resize_ms = 0.0

        def on_cv(e):
            t0 = time.perf_counter()
            cv.itemconfigure(wid, width=e.width)
            self.view.resized(e.width)
            self.resize_ms = (time.perf_counter() - t0) * 1000
        cv.bind("<Configure>", on_cv)
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=(0, 0, e.width, e.height)))

        def wheel(e):
            cv.yview_scroll(-1 if (getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4) else 1, "units")
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.win.bind_all(ev, wheel)
        self.cv = cv
        self.view = CardView(inner, P, body="Segoe UI" if sys.platform == "win32" else "DejaVu Sans",
                             on_toggle=self.toggled)
        self.new_item()

    def key(self):
        return next(k for k, n in LAYOUTS if n == self.layout.get())

    def new_item(self):
        s = SAMPLES[self.sample.get()]
        self.item = item_of(s)
        self.view.open = set()
        self.draw()

    def draw(self, what="Drew"):
        t0 = time.perf_counter()
        self.view.show(self.item, listings_of(SAMPLES[self.sample.get()], self.item), self.key())
        self.root.update_idletasks()
        ms = (time.perf_counter() - t0) * 1000
        self.stat.configure(text=f"{what} in {ms:.0f} ms · resize {self.resize_ms:.1f} ms")

    def toggled(self, i):
        if i is not None:
            m = self.item["mods"][i]
            m["on"] = not m["on"]
        self.draw("Updated" if i is not None else "Drew")

    def refill(self):
        """A price refresh: new numbers in the same item."""
        n = random.randint(1, 9)
        self.item["price"] = f"≈ {n} {self.item['price'].split(' ', 2)[-1]}"
        self.draw("Refilled")

    def tick(self):
        if self.auto.get():
            self.refill()
            self.root.after(1000, self.tick)


def main():
    root = tk.Tk()
    root.withdraw()
    Lab(root)
    root.mainloop()


if __name__ == "__main__":
    main()
