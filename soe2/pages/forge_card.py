"""The Forge's item card, as the game shows it: its picture, name and properties, the finished weapon's or armour
piece's numbers, what the runes add, then its prefixes and suffixes. Built once; a pick, an add, a remove or a tier
swap changes only the parts that changed, so the card never flickers."""
import tkinter as tk

from .. import makeitem as MI
from ..config import SETTINGS
from ..inplace import set_cfg
from ..style import C, M, S_, XS, BODY, SMALL, HEAD, MOD_COL, Tooltip

SIDES = (("Prefix", "PREFIXES", "P", "red"), ("Suffix", "SUFFIXES", "S", "blue"))
REMOVE_TIP = "Remove mod"
LEGEND = "Item level · Chance"
FOOT = "Chance: one roll on a blank base"


def _shown(w):
    return bool(w.winfo_manager())


class ModRow:
    """One mod on the card: its tier tag, its words, item level and chance, a remove x, and, while open, its other
    tiers to swap to. The same widgets are kept while the mod is on the item; show() changes their words."""

    def __init__(self, card, parent):
        self.card, self.key, self.m, self.tier_sig, self.buttons = card, None, None, None, []
        dark = C["bg"]
        self.f = tk.Frame(parent, bg=dark)
        self.f.columnconfigure(1, weight=1)
        self.tag = tk.Label(self.f, bg=dark, width=3, anchor="w", font=("Segoe UI", BODY, "bold"))
        self.tag.grid(row=0, column=0, sticky="nw", padx=(0, S_), pady=2)
        self.txt = tk.Label(self.f, bg=dark, anchor="w", justify="left", font=("Segoe UI", BODY))
        self.txt.grid(row=0, column=1, sticky="ew", pady=2)
        self.info = tk.Label(self.f, bg=dark, fg=C["muted"], font=("Segoe UI", SMALL))
        self.info.grid(row=0, column=2, sticky="ne", padx=(S_, S_), pady=2)
        self.info_tip = Tooltip(self.info, "")
        self.x = tk.Label(self.f, text="✕", bg=dark, fg=C["muted"], cursor="hand2", font=("Segoe UI", BODY))
        self.x.grid(row=0, column=3, sticky="ne", pady=2)
        self.x.bind("<Button-1>", lambda e: self.card.view.remove(self.key))
        self.x.bind("<Enter>", lambda e: self.x.configure(fg=C["red"]))
        self.x.bind("<Leave>", lambda e: self.x.configure(fg=C["muted"]))
        Tooltip(self.x, REMOVE_TIP)
        for w in (self.tag, self.txt, self.info):
            w.configure(cursor="hand2")
            w._keep_fg = True
            w.bind("<Button-1>", lambda e: self.card.view.toggle(self.key))
        self.strip = tk.Frame(self.f, bg=C["panel2"])       # its other tiers: shown while the row is open

    def show(self, m, sel, letter, col):
        view = self.card.view
        self.key, self.m = m["key"], m
        crafted = m.get("crafted")
        bg = C["panel2"] if sel else C["bg"]
        set_cfg(self.f, bg=bg)
        set_cfg(self.tag, text="C" if crafted else f"{letter}{m['tier']}", bg=bg,
                fg=MOD_COL["crafted"] if crafted else col)
        set_cfg(self.txt, text=m["text"].replace(" / ", "\n"), bg=bg,
                fg=MOD_COL["desecrated"] if m["desecrated"] else MOD_COL["crafted"] if crafted else C["magic"])
        c = MI.chance(m, view.total)
        set_cfg(self.info, text="crafted" if crafted else f"ilvl {m['ilvl']} · {MI.pct(c)}", bg=bg)
        self.info_tip.text = "" if c is None else \
            f"{m['weight']:,} of {view.total:,} weight at item level {SETTINGS['make_item']['ilvl']}"
        set_cfg(self.x, bg=bg)
        tiers = [] if crafted or not sel else MI.tiers_of(m, view.opts)
        if tiers:
            self._tiers(tiers)
            if not _shown(self.strip):
                self.strip.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(0, XS))
        elif _shown(self.strip):
            self.strip.grid_remove()

    def _tiers(self, tiers):
        """The tier buttons, built again only when this row's mod has other tiers than before; a swap changes which
        one is lit."""
        sig = tuple(o["key"] for o in tiers)
        if sig != self.tier_sig:
            self.tier_sig = sig
            for b in self.buttons:
                b.destroy()
            self.buttons = []
            for i, o in enumerate(tiers):
                b = tk.Label(self.strip, padx=S_, pady=2, cursor="hand2")
                b.grid(row=i // 6, column=i % 6, sticky="ew", padx=(XS, 0), pady=(XS, 0))
                b.bind("<Button-1>", lambda e, b=b: self._swap(b.o))
                b.tip = Tooltip(b, "")
                self.buttons.append(b)
        for b, o in zip(self.buttons, tiers):
            on = o["key"] == self.key
            b.o = o
            b.tip.text = o["text"].replace(" / ", "\n")
            set_cfg(b, text=("✓ " if on else "") + f"T{o['tier']} · ilvl {o['ilvl']}",
                    bg=C["accent"] if on else C["panel"], fg=C["bg"] if on else C["text"],
                    font=("Segoe UI", SMALL, "bold" if on else "normal"), cursor="arrow" if on else "hand2")

    def _swap(self, o):
        if o["key"] != self.key:
            self.card.view.swap(self.key, o)


class ForgeCard:
    """The card's widgets, made once in `frame`; update() puts the item's current state in them."""

    def __init__(self, view, frame):
        self.view, self.cd = view, frame
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(6, weight=1)
        head = tk.Frame(frame, bg=C["panel2"])
        head.grid(row=0, column=0, sticky="ew")
        self.pic = tk.Label(head, bg=C["panel2"])
        self.names = tk.Frame(head, bg=C["panel2"])
        self.names.pack(side="left", fill="x", expand=True, padx=M, pady=S_)
        rare = C["rare"]
        self.title = tk.Label(self.names, text="Your item", bg=C["panel2"], fg=rare,
                              font=("Segoe UI", HEAD + 2, "bold"), anchor="center")
        self.title.pack(fill="x")
        self.base = tk.Label(self.names, bg=C["panel2"], fg=rare, font=("Segoe UI", HEAD), anchor="center")
        self.base.pack(fill="x")
        self.props = tk.Label(self.names, bg=C["panel2"], fg=C["text"], font=("Segoe UI", BODY), anchor="center")
        self.props.pack(fill="x")
        tk.Frame(frame, bg=C["gold_dim"], height=1).grid(row=1, column=0, sticky="ew")
        self.stats, self.stat_rows = tk.Frame(frame, bg=C["panel2"]), []
        self.stats_sep = tk.Frame(frame, bg=C["gold_dim"], height=1)
        self.added, self.added_rows = tk.Frame(frame, bg=C["panel2"]), []
        self.added_sep = tk.Frame(frame, bg=C["gold_dim"], height=1)
        self.rows = tk.Frame(frame, bg=C["bg"])
        self.rows.grid(row=6, column=0, sticky="nsew", padx=M, pady=(S_, M))
        self.legend = tk.Label(self.rows, text=LEGEND, bg=C["bg"], fg=C["muted"], font=("Segoe UI", SMALL))
        self.sides = {}
        for side, head_t, letter, col in SIDES:
            lab = tk.Label(self.rows, bg=C["bg"], fg=C[col], font=("Segoe UI", SMALL, "bold"), anchor="w")
            lab.pack(fill="x", pady=(S_, XS))
            body = tk.Frame(self.rows, bg=C["bg"])
            body.pack(fill="x")
            self.sides[side] = (lab, body, head_t, letter, C[col], [])
        foot = tk.Frame(frame, bg=C["bg"])
        foot.grid(row=7, column=0, sticky="ew")
        tk.Frame(foot, bg=C["line"], height=1).pack(fill="x")
        tk.Label(foot, text=FOOT, bg=C["bg"], fg=C["muted"], font=("Segoe UI", SMALL)).pack(side="right", padx=M,
                                                                                         pady=S_)

    def update(self, base, cfg, stat_lines, added, pic):
        if pic is not None:
            self.pic.configure(image=pic)
            self.pic.image = pic
            if not _shown(self.pic):
                self.pic.pack(side="left", padx=(M, 0), pady=S_, before=self.names)
        elif _shown(self.pic):
            self.pic.pack_forget()
        set_cfg(self.base, text=base)
        props = [f"Item level {cfg['ilvl']}"] + ([f"Quality +{cfg['quality']}%"] if cfg.get("quality") else []) \
            + ([f"{cfg['sockets']} socket{'s' if cfg['sockets'] != 1 else ''}"] if cfg.get("sockets") else [])
        set_cfg(self.props, text="  ·  ".join(props))
        self._stats(stat_lines)
        self._added(added)
        self._mods()

    def _place(self, box, sep, row, on):
        if on and not _shown(box):
            box.grid(row=row, column=0, sticky="ew")
            sep.grid(row=row + 1, column=0, sticky="ew")
        elif not on and _shown(box):
            box.grid_remove()
            sep.grid_remove()

    def _stats(self, lines):
        """The finished item's numbers, in the game's own words."""
        for i, (label, value) in enumerate(lines):
            if i == len(self.stat_rows):
                ln = tk.Frame(self.stats, bg=C["panel2"])
                a = tk.Label(ln, bg=C["panel2"], fg=C["muted"], font=("Segoe UI", BODY))
                a.pack(side="left")
                b = tk.Label(ln, bg=C["panel2"], fg=C["text"], font=("Segoe UI", BODY, "bold"))
                b.pack(side="right")
                self.stat_rows.append((ln, a, b))
            ln, a, b = self.stat_rows[i]
            set_cfg(a, text=label)
            set_cfg(b, text=value)
            if not _shown(ln):
                ln.pack(fill="x", padx=M)
        for ln, _a, _b in self.stat_rows[len(lines):]:
            if _shown(ln):
                ln.pack_forget()
        self._place(self.stats, self.stats_sep, 2, bool(lines))

    def _added(self, added):
        """What the runes add, in the game's own words."""
        for i, line in enumerate(added):
            if i == len(self.added_rows):
                self.added_rows.append(tk.Label(self.added, bg=C["panel2"], fg=C["blue"], font=("Segoe UI", BODY),
                                                anchor="center", wraplength=360))
            lab = self.added_rows[i]
            set_cfg(lab, text=line)
            if not _shown(lab):
                lab.pack(fill="x", padx=M)
        for lab in self.added_rows[len(added):]:
            if _shown(lab):
                lab.pack_forget()
        self._place(self.added, self.added_sep, 4, bool(added))

    def _mods(self):
        mods = self.view.mods
        if mods and not _shown(self.legend):
            self.legend.pack(anchor="e", before=self.sides["Prefix"][0])
        elif not mods and _shown(self.legend):
            self.legend.pack_forget()
        for side, (lab, body, head_t, letter, col, have) in self.sides.items():
            mine = [m for m in mods if m["side"] == side]
            set_cfg(lab, text=f"{head_t} · {len(mine)} of {MI.MAX_SIDE}")
            rows = self._match(have, mine, body)
            for i, (row, m) in enumerate(zip(rows, mine)):
                row.show(m, m["key"] == self.view.open_key, letter, col)
                packed = body.pack_slaves()
                if i < len(packed) and packed[i] is row.f:
                    continue
                if i == 0:
                    row.f.pack(fill="x", **({"before": packed[0]} if packed else {}))
                else:
                    row.f.pack(fill="x", after=rows[i - 1].f)
            have[:] = rows

    def _match(self, have, mine, body):
        """The rows for these mods: a mod still on the item keeps its row; a new mod takes the row of the mod that
        sat in its spot, as when a tier is swapped; any other gets a new row. Rows no mod takes are removed."""
        by_key = {r.key: r for r in have}
        keys = {m["key"] for m in mine}
        spare = {i: r for i, r in enumerate(have) if r.key not in keys}
        out = []
        for i, m in enumerate(mine):
            row = by_key.get(m["key"]) or spare.pop(i, None) or ModRow(self, body)
            out.append(row)
        for r in spare.values():
            r.f.destroy()
        return out
