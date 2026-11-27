"""3.3.0 owner: Your Item - the item you priced, above Cheapest Listings in a wide window, in the listings' own card
style: its picture, name, mods (ticked ones bright, the rest dimmed), flags and the price. It stays put while the
listings scroll, so each listing can be held up against it. Compare marks each listing's mods against yours."""
import tkinter as tk

from . import buglog
from .config import SETTINGS, save_json
from .style import C

SHOWN_GROUPS = ("implicit", "explicit", "fractured", "desecrated", "crafted")
PRICE_W = 240                                 # the price's column, right of the mods
COMPACT_W = 760                               # narrower than this: Your Item is the name and the price


def _shape(text):
    from .addmod import _shape as s
    return s(text)


def _kind(m):
    if m.get("group") == "implicit":
        return "implicit"
    fl = m.get("flags") or ()
    sid = str(m.get("sid") or "")
    for k in ("fractured", "desecrated"):
        if k in fl or sid.startswith(k + "."):
            return k
    return "crafted" if m.get("group") == "crafted" else "explicit"


def rows(app, rec):
    """[(tier, [lines], kind)] - your item's own mods, all of them, as its card shows them. A hybrid mod - two lines
    under one header ("Angel's": % increased Energy Shield and + maximum Mana) - is ONE row (owner, 3.3.0)."""
    if not rec:
        return []
    out, by = [], {}
    for m in (rec.get("item") or {}).get("mods") or []:
        if m.get("added") or str(m.get("group") or "explicit") not in SHOWN_GROUPS:
            continue
        text = str(m.get("shown") or m.get("text") or "")
        mid = m.get("mid")
        if mid is not None and mid in by:
            by[mid][1].append(text)
            continue
        tier = f"{(m.get('kind') or ' ')[0]}{m['tier']}" if m.get("tier") else ""
        row = (tier, [text], _kind(m))
        out.append(row)
        if mid is not None:
            by[mid] = row
    rank = {"implicit": 0, "P": 1, "S": 2}                # 3.3.0 owner: implicits, prefixes, then suffixes
    return sorted(out, key=lambda r: rank.get(r[2] if r[2] == "implicit" else r[0][:1], 3))


def shapes(app, rec):
    """[(shapes of its lines, tier, lines, kind)] of your mods - what Compare holds each listing up to."""
    return [([_shape(t) for t in lines], tier, lines, k) for tier, lines, k in rows(app, rec)]


def compare_on():
    return bool(SETTINGS.get("pc_compare", True))


class YourItem:
    """The panel: Your Item strip (how sure on its right, the Compare chip beside it), then the card."""

    def __init__(self, app, parent):
        from .chrome import PanelHead
        self.app = app
        self.box = tk.Frame(parent, bg=C["panel2"], highlightthickness=1, highlightbackground=C["line"])
        self.head = PanelHead(self.box, "Your Item")
        self.head.pack(fill="x")
        from tkinter import ttk                      # 3.3.0 owner: a real tick box - easy to see on any theme
        self.cmp_var = tk.BooleanVar(value=compare_on())
        self.chip = ttk.Checkbutton(self.head, text="Compare", variable=self.cmp_var, style="Card.TCheckbutton",
                                    command=self.toggle, takefocus=0)
        self.head.add_right(self.chip)
        self.body = tk.Frame(self.box, bg=C["panel2"], padx=12, pady=8)
        self.body.pack(fill="x")
        self.ns = None
        self.sig = None
        self.rec = None
        self.job = None
        parent.bind("<Configure>", self._resized, add="+")      # (the column's width, never the card's own)

    def _resized(self, _e=None):
        if self.rec is None or self.job:
            return

        def go():
            self.job = None
            if (self.sig or (None, None, None))[2] != self._width() // 40:
                self.paint(self.rec)
        self.job = self.body.after(150, go)

    def _width(self):
        try:
            return int(self.box.master.winfo_width())
        except tk.TclError:
            return 0

    def toggle(self):
        SETTINGS["pc_compare"] = bool(self.cmp_var.get())
        save_json("settings.json", SETTINGS)
        rec = self.app.records.get(getattr(self.app, "pc_rid", None))
        try:
            self.app.pc_draw_list(rec)
        except Exception:
            buglog.caught()

    def paint(self, rec):
        """Draw the card for this record (again only when its mods, ticks or price changed); the price in place."""
        from . import listingcard as LC
        from .pricecheck_page import art_url, own_flags
        self.rec = rec
        if rec is None:
            return
        it = rec.get("item") or {}
        mods = rows(self.app, rec)
        if 0 < self._width() < COMPACT_W:                # 3.3.0 owner: too narrow for the mods beside the price -
            mods = []                                    # name and price only, nothing cut off
        sig = (rec.get("id"), repr(mods), self._width() // 40, rec.get("state"))
        if sig != self.sig:
            self.sig = sig
            for w in self.body.winfo_children():
                w.destroy()
            self.ns = None
            look = LC._Look(1.0)
            bg = C["panel2"]
            card = tk.Frame(self.body, bg=bg)
            card.pack(fill="x")
            card.columnconfigure(1, weight=1)
            pic = tk.Canvas(card, width=LC.PIC, height=LC.PIC, bg=bg, highlightthickness=0, bd=0)
            pic.grid(row=0, column=0, padx=(0, 12), sticky="n")
            LC._placeholder(pic)
            url = art_url(it.get("name") if str(it.get("rarity") or "").lower() == "unique" else it.get("base"))
            if url and SETTINGS.get("pc_art", True):
                img = self.app.pc_art(url)
                if img is not None:
                    LC._place_art(pic, img)
            mid = tk.Frame(card, bg=bg)
            mid.grid(row=0, column=1, sticky="new")
            right = tk.Frame(card, bg=bg)
            right.grid(row=0, column=2, sticky="ne", padx=(12, 0))
            tk.Label(right, text="PRICE", bg=bg, fg=C["muted"], font=look.f(8, "bold"), anchor="e", bd=0).pack(
                anchor="e")                                  # 3.3.0 owner: the number says what it is
            self.ns = self.app.price_card_build(right)
            self.ns.frame.config(highlightthickness=0, padx=0, width=PRICE_W)   # (fixed height: a width too)
            self.ns.frame.pack(anchor="e")
            try:
                room = max(160, self._width() - 8 - 2 - 24 - LC.PIC - 12 - PRICE_W - 12)
            except tk.TclError:
                room = 260
            f = {"name": it.get("name") or it.get("base") or "", "base": it.get("base") or "",
                 "rarity": it.get("rarity") or "", "ilvl": it.get("ilvl"), "ts": None}
            LC._title(self.app, mid, f, bg, look, room).pack(fill="x")
            seen = set()
            for tier, lines, kind in mods:               # 3.3.0 owner: game order, PREFIXES / SUFFIXES lines
                side = "PREFIXES" if tier.startswith("P") else "SUFFIXES" if tier.startswith("S") else None
                if side and side not in seen:
                    seen.add(side)
                    LC._divider(mid, bg, side, look).pack(fill="x", pady=(8, 1))
                row = tk.Frame(mid, bg=bg)
                row.pack(fill="x")
                tk.Label(row, text=tier, bg=bg, fg=C["muted"], font=look.f(9), width=3, anchor="w", bd=0).pack(
                    side="left", anchor="n")
                text = "\n".join(lines)                     # (a hybrid: its lines under one tier)
                tk.Label(row, text=text, bg=bg, fg=LC.mod_color(kind), font=look.f(9), anchor="w", justify="left",
                         bd=0, wraplength=max(80, room - 40)).pack(side="left", anchor="w")
                if kind in ("fractured", "desecrated", "crafted"):     # (a small pin, as on the listings)
                    col = LC.MOD_COL[LC.FLAG_COL[kind]]
                    tk.Label(row, text=kind.lower(), bg=bg, fg=col, font=look.f(7), bd=0, padx=4,
                             highlightthickness=1, highlightbackground=col).pack(side="left", anchor="n",
                                                                                padx=(8, 0), pady=(2, 0))
            fr = LC._flag_row(mid, bg, own_flags(rec), look)
            if fr is not None:
                fr.pack(fill="x", pady=(8, 0))
                from .style import flowify               # 3.3.0 owner (Crafted was cut off in the Drawer): wraps
                flowify(fr)
        if self.ns is not None:
            try:
                self.app.price_card_paint(self.ns, rec)
                how = self.ns.how
                shown = bool(how.winfo_manager())
                self.head.config(text="Your Item" + (" · " + how.cget("text") if shown else ""))
                if shown:
                    how.pack_forget()
            except tk.TclError:
                pass


def mark_mods(mods, mine):
    """A listing's mods held up to yours ([(shapes, tier, lines, kind)]) -> ([(tier, ✓ + text, kind)], missing
    [(tier, text, kind)], shared). One of yours is shared when the listing has all its lines; a hybrid counts once."""
    used, marks = set(), set()
    shapes_ = [_shape(text) for _t, text, _k in mods]
    shared, missing = 0, []
    for sh, tier, lines, kind in mine:
        idx = []
        for s_ in sh:
            j = next((i for i, x in enumerate(shapes_) if x == s_ and i not in used and i not in idx), None)
            if j is None:
                idx = None
                break
            idx.append(j)
        if idx is None:
            missing.append((tier, " / ".join(lines), kind))
            continue
        shared += 1
        used.update(idx)
        marks.update(idx)
    out = [(tier, ("✓ " if i in marks else "") + text, kind) for i, (tier, text, kind) in enumerate(mods)]
    return out, missing, shared
