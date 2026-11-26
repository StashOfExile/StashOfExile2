"""3.3.0 owner: Your Item - the item you priced, above Cheapest Listings in a wide window, in the listings' own card
style: its picture, name, mods (ticked ones bright, the rest dimmed), flags and the price. It stays put while the
listings scroll, so each listing can be held up against it. Compare marks each listing's mods against yours."""
import tkinter as tk

from . import buglog
from .config import SETTINGS, save_json
from .style import C

SHOWN_GROUPS = ("explicit", "fractured", "desecrated", "crafted")
PRICE_W = 240                                 # the price's column, right of the mods


def _shape(text):
    from .addmod import _shape as s
    return s(text)


def _kind(m):
    fl = m.get("flags") or ()
    sid = str(m.get("sid") or "")
    for k in ("fractured", "desecrated"):
        if k in fl or sid.startswith(k + "."):
            return k
    return "crafted" if m.get("group") == "crafted" else "explicit"


def rows(app, rec):
    """[(tier, text, kind, ticked)] - your item's own mods, as its card shows them (ticked from the card)."""
    if not rec:
        return []
    on = {}
    try:
        v = app._card_view(rec)
        for _i, (m, tick, _r) in sorted((v.card_rows or {}).items()) if v is not None else []:
            on[id(m)] = bool(tick)
    except Exception:
        buglog.caught()
    out = []
    for m in (rec.get("item") or {}).get("mods") or []:
        if m.get("added") or str(m.get("group") or "explicit") not in SHOWN_GROUPS:
            continue
        tier = f"{(m.get('kind') or ' ')[0]}{m['tier']}" if m.get("tier") else ""
        out.append((tier, str(m.get("shown") or m.get("text") or ""), _kind(m), on.get(id(m), True)))
    return out


def shapes(app, rec):
    """{shape: (tier, text, kind)} of your mods - what Compare holds each listing up to."""
    return {_shape(t): (tier, t, k) for tier, t, k, _on in rows(app, rec)}


def compare_on():
    return bool(SETTINGS.get("pc_compare", False))


class YourItem:
    """The panel: Your Item strip (how sure on its right, the Compare chip beside it), then the card."""

    def __init__(self, app, parent):
        from .chrome import PanelHead
        self.app = app
        self.box = tk.Frame(parent, bg=C["panel2"], highlightthickness=1, highlightbackground=C["line"])
        self.head = PanelHead(self.box, "Your Item")
        self.head.pack(fill="x")
        self.chip = tk.Label(self.head, text="✓ Compare", width=10, font=("Segoe UI", 9), cursor="hand2", bd=0,
                             padx=4, pady=1,
                             highlightthickness=1)
        self.head.add_right(self.chip)
        self.chip.bind("<Button-1>", lambda e: self.toggle())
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
        self.chip_paint()

    def chip_paint(self):
        on = compare_on()
        self.chip.config(text=("✓ " if on else "") + "Compare", bg=C["panel2"],
                         fg=C["text"] if on else C["muted"],
                         highlightbackground=C["accent"] if on else C["line"])

    def toggle(self):
        SETTINGS["pc_compare"] = not compare_on()
        save_json("settings.json", SETTINGS)
        self.chip_paint()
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
        sig = (rec.get("id"), tuple(mods), self._width() // 40)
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
            if mods:
                g = tk.Frame(mid, bg=bg)
                g.pack(fill="x", pady=(8, 0))
                tw = look.tier_w(mid)
                g.columnconfigure(0, minsize=tw)
                for r, (tier, text, kind, on) in enumerate(mods):
                    tk.Label(g, text=tier, bg=bg, fg=C["muted"], font=look.f(9), anchor="w", bd=0).grid(
                        row=r, column=0, sticky="nw")
                    tk.Label(g, text=LC.kind_text(text, kind) if kind != "explicit" else text, bg=bg,
                             fg=LC.mod_color(kind) if on else C["muted"], font=look.f(9), anchor="w",
                             justify="left", bd=0, wraplength=max(80, room - tw)).grid(
                        row=r, column=1, sticky="w", pady=(0, 2))
            fr = LC._flag_row(mid, bg, own_flags(rec), look)
            if fr is not None:
                fr.pack(fill="x", pady=(8, 0))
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
    """A listing's mods held up to yours -> ([(tier, mark + text, kind)], missing [(tier, text, kind)], shared)."""
    have, out = set(), []
    for tier, text, kind in mods:
        s = _shape(text)
        hit = s in mine
        if hit:
            have.add(s)
        out.append((tier, ("✓ " if hit else "") + text, kind))
    missing = [v for s, v in mine.items() if s not in have]
    return out, missing, len(have)
