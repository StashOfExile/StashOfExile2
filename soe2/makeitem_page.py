"""3.3.0 owner: Make an Item (BETA, a page under Price Checks): the item as the game shows it on the left - its
picture, name, item level, quality and sockets, then its prefixes and suffixes - and the mods its base can roll on
the right. Each mod shows its tier, item level and chance to roll. Click a mod on the item to swap its tier. The item
can be price checked to see whether it's already for sale (each mod at the low end of its tier)."""
import tkinter as tk
from tkinter import ttk

from . import buglog
from . import makeitem as MI
from .config import SETTINGS
from .style import C, M, S_, XS, BODY, SMALL, HEAD, Tooltip
from .addmod import AUGMENT_HEAD
from .core import itemfill as IF
from .ui.dropdown import dropdown
from .ui import itempaste
from .core import weaponstats as WS
from .core import socketables as SK

_SOCK = {}


def _sock_table():
    """Game Search's runes, soul cores and idols, read once."""
    if "tab" not in _SOCK:
        try:
            from . import gamesearch
            _SOCK["tab"] = SK.table(gamesearch.load().get("rows") or ())
        except Exception:
            buglog.caught()
            return {}
    return _SOCK["tab"]


def _cls_kind(base):
    from . import gamedata
    gd = gamedata.load()
    cls = (((gd.get("bases") or {}).get(base) or {}).get("class")) or ""
    return cls, ((gd.get("classes") or {}).get(cls) or {}).get("kind") or ""


def socket_lines(base, picks):
    """The lines the picked runes add to this base, socket by socket."""
    try:
        cls, kind = _cls_kind(base)
        tab = _sock_table()
        return [line for p in picks or () for line in SK.lines_for(tab, p, cls, kind)]
    except Exception:
        buglog.caught()
        return []


def weapon_lines(base, mod_lines, quality=0):
    """The Forge card's numbers for this base and these mods: a weapon's damage, or an armour piece's defences."""
    from . import gamedata
    try:
        b = (gamedata.load().get("bases") or {}).get(base) or {}
        if not b.get("weapon") and not b.get("armour"):  # (a downloaded copy from before these fields: the app's own)
            b = gamedata.bundled_base(base) or b
        w = b.get("weapon")
        if w:
            own = gamedata.bundled_base(base).get("weapon") or {}
            if any(k not in w for k in own):              # a download from before a weapon field, like "ele"
                w = own
            return WS.card_lines(w, mod_lines, int(quality or 0))
        return WS.defence_lines(b.get("armour"), mod_lines, int(quality or 0))
    except Exception:
        buglog.caught()
        return []
from .ui.itempaste import PasteBox
from .ui.sortable import sortable
from .ui import fieldmark
from .pages.forge_card import ForgeCard
from .inplace import tv_sync

KINDS = ("All", "Prefix", "Suffix", "Desecrated", "Crafted")
GROUPS = ("PREFIXES", "SUFFIXES", "DESECRATED", "CRAFTED")         # the mod list's groups, in the order fill() adds them
ART_PX = 72
ILVL_MAX, QUALITY_MAX, SOCKETS_MAX = 86, 65, 6     # r211 owner
SOCKETS = tuple(str(n) for n in range(SOCKETS_MAX + 1))   # 0 is a base with no sockets
CLEAR_RUNES_TIP = "Empty every rune box"            # draft, waiting for the owner's OK


class MakeItemView:
    def __init__(self, app, parent):
        self.app, self.mods, self.rid, self.opts, self.total, self.open_key = app, [], None, [], 0, None
        self.cardview = None
        cfg = SETTINGS.setdefault("make_item", {})
        self.base = tk.StringVar(value=cfg.get("base") or "Sapphire Ring")
        self.ilvl = tk.StringVar(value=str(cfg.get("ilvl") or 82))
        self.quality = tk.StringVar(value=str(cfg.get("quality") or 0))
        self.sockets = tk.StringVar(value=str(cfg.get("sockets") or 0))
        self.q, self.kind = tk.StringVar(), tk.StringVar(value="All")
        self.page = tk.Frame(parent, bg=C["panel"])
        self.page.pack(fill="both", expand=True)
        itempaste.watch(app)                             # r188: the copy key fills this page only while it's in front
        self._build()
        self.reload()

    # ---- layout
    def _label(self, parent, text):
        return tk.Label(parent, text=text, bg=parent["bg"], fg=C["muted"], font=("Segoe UI", SMALL), anchor="w")

    def _build(self):
        p = self.page
        bar = tk.Frame(p, bg=C["panel"])
        bar.pack(fill="x", padx=M, pady=(M, S_))
        self.result = tk.Label(bar, text="", bg=C["panel"], fg=C["muted"], font=("Segoe UI", BODY, "bold"),
                               anchor="w")
        self.result.pack(side="left")
        self.check_btn = ttk.Button(bar, text="Price check this item", style="Primary.TButton", command=self.price)
        self.check_btn.pack(side="right")
        self.clear_btn = ttk.Button(bar, text="Clear", style="Quiet.TButton", command=self.clear)   # r74 owner
        self.clear_btn.pack(side="right", padx=(0, S_))
        self.open_btn = ttk.Button(bar, text="Open in Bulk Pricing", style="Quiet.TButton", command=self.open_check)

        body = tk.Frame(p, bg=C["panel"])
        body.pack(fill="both", expand=True, padx=M, pady=(0, M))
        body.columnconfigure(0, weight=2, uniform="mi")     # (the mod list needs the room more than the card)
        body.columnconfigure(1, weight=3, uniform="mi")
        body.rowconfigure(0, weight=1)

        self.card = tk.Frame(body, bg=C["bg"], highlightthickness=2, highlightbackground=C["gold_dim"])
        self.card.grid(row=0, column=0, sticky="nsew", padx=(0, S_))

        right = tk.Frame(body, bg=C["panel2"], highlightthickness=1, highlightbackground=C["line"])
        right.grid(row=0, column=1, sticky="nsew", padx=(S_, 0))
        self.paste = PasteBox(right, self._fill_from).pack(fill="x", padx=S_, pady=(S_, 0))   # r188 owner
        form = tk.Frame(right, bg=C["panel2"])
        form.pack(fill="x", padx=S_, pady=(S_, XS))
        form.columnconfigure(0, weight=1)
        for col, text in enumerate(("Base", "Item level", "Quality %", "Sockets")):
            self._label(form, text).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else S_, 0))
        cb = dropdown(form, self.base, sorted(MI.bases()), on_pick=lambda _v: self.reload(), width=20, free=True,
                      groups=MI.base_groups())
        cb.grid(row=1, column=0, sticky="ew")
        for col, (var, lo, hi) in enumerate(((self.ilvl, 1, ILVL_MAX), (self.quality, 0, QUALITY_MAX)), 1):
            sp = fieldmark.nolinks(ttk.Spinbox(form, from_=lo, to=hi, textvariable=var, width=5, command=self.reload))
            sp.grid(row=1, column=col, sticky="w", padx=(S_, 0))
            sp.bind("<Return>", lambda e: self.reload())
            sp.bind("<FocusOut>", lambda e: self.reload())
        self.sock_box = dropdown(form, self.sockets, SOCKETS, on_pick=lambda _v: self.reload(), width=4)
        self.sock_box.grid(row=1, column=3, sticky="w", padx=(S_, 0))
        cb.bind("<Return>", lambda e: self.reload())
        self.rune_box, self._rune_sig, self.rune_vars = tk.Frame(right, bg=C["panel2"]), None, []
        self.rune_box.pack(fill="x", padx=S_)

        self._label(right, "Search mods").pack(fill="x", padx=S_, pady=(S_, 0))
        se = fieldmark.nolinks(ttk.Entry(right, textvariable=self.q))
        se.pack(fill="x", padx=S_)
        self.q.trace_add("write", lambda *_: self.fill())
        chips = tk.Frame(right, bg=C["panel2"])
        chips.pack(fill="x", padx=S_, pady=(XS, XS))
        for k in KINDS:
            ttk.Radiobutton(chips, text=k, value=k, variable=self.kind, style="Toolbutton",
                            command=self.fill).pack(side="left", padx=(0, XS))

        self._build_list(right)

    def _build_list(self, right):
        """The mods the base can roll, with their tier, item level and chance."""
        wrap = tk.Frame(right, bg=C["panel2"])
        wrap.pack(fill="both", expand=True, padx=S_, pady=(0, XS))
        self.tree = ttk.Treeview(wrap, columns=("tier", "ilvl", "chance"), show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Mod", anchor="w")
        self.tree.heading("tier", text="Tier")
        self.tree.heading("ilvl", text="Item level")
        self.tree.heading("chance", text="Chance")
        self.tree.column("#0", width=240, minwidth=120, stretch=True)
        for c, w in (("tier", 46), ("ilvl", 84), ("chance", 72)):
            self.tree.column(c, width=w, anchor="e", stretch=False)

        def fit(_e=None):
            """The Mod column takes the room the three number columns leave: Chance stays in view at every width."""
            try:
                room = self.tree.winfo_width() - 46 - 84 - 72 - 4
                if room >= 120 and int(self.tree.column("#0", "width")) != room:
                    self.tree.column("#0", width=room)
            except tk.TclError:
                pass
        self.tree.bind("<Configure>", fit, add="+")
        self._sortable()
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")                  # (first: the list never pushes it, or Chance, out of sight)
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.tag_configure("head", foreground=C["accent"])
        self.tree.tag_configure("off", foreground=C["muted"])
        from .style import MOD_COL
        self.tree.tag_configure("des", foreground=MOD_COL["desecrated"])
        self.tree.tag_configure("craft", foreground=MOD_COL["crafted"])
        self.tree.bind("<Double-1>", lambda e: self.add())
        self.tree.bind("<Return>", lambda e: self.add())
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._sel())
        low = tk.Frame(right, bg=C["panel2"])
        low.pack(fill="x", padx=S_, pady=(0, S_))
        self.add_btn = ttk.Button(low, text="+ Add mod", style="Quiet.TButton", command=self.add, state="disabled")
        self.add_btn.pack(side="left")

    def _sortable(self):
        """Headings sort the mods inside each group; the groups keep their own order."""
        sortable(self.tree, {"#0": "word", "tier": "rank", "ilvl": "number", "chance": "number"}, top=False)

    # ---- data
    def _int(self, var, lo, hi, dflt):
        try:
            return max(lo, min(hi, int(float(var.get()))))
        except (ValueError, tk.TclError):
            return dflt

    def _limits(self):
        """Item level, quality and sockets kept in range, and each box shows the number the item uses."""
        got = (self._int(self.ilvl, 1, ILVL_MAX, 82), self._int(self.quality, 0, QUALITY_MAX, 0),
               self._int(self.sockets, 0, SOCKETS_MAX, 0))
        for var, n in zip((self.ilvl, self.quality, self.sockets), got):
            if var.get() != str(n):
                var.set(str(n))
        return got

    def reload(self):
        ilvl, quality, sockets = self._limits()
        base = self.base.get().strip()
        if base not in MI.bases():
            return
        cfg = SETTINGS.setdefault("make_item", {})
        if cfg.get("base") != base:
            self.mods = []
        cfg.update(base=base, ilvl=ilvl, quality=quality, sockets=sockets)
        self._draw_runes(base, cfg["sockets"])
        self.opts = MI.options(base, ilvl)
        self.total = MI.total_weight(self.opts)
        self.opts += MI.crafted_options(self.opts)
        keys = {o["key"] for o in self.opts}
        kept = []
        for m in self.mods:                             # (owner r73: a lower item level steps a mod down to the
            if m["key"] in keys:                        # best tier still allowed - it doesn't drop it)
                kept.append(next(o for o in self.opts if o["key"] == m["key"]))
            elif m.get("outside"):                      # r191: a copied mod the base's pool doesn't roll stays
                kept.append(m)
            else:
                down = MI.best_allowed(m, self.opts)
                if down:
                    kept.append(down)
        self.mods = kept
        self.rid = None
        self.fill()
        self.draw_card()

    def _draw_runes(self, base, n):
        """One box per socket, each listing what fits this base. Rebuilt only when the base's class or the socket
        count changes."""
        cls, kind = _cls_kind(base)
        sig = (cls, n)
        if sig == self._rune_sig:
            return
        self._rune_sig = sig
        for w in self.rune_box.winfo_children():
            w.destroy()
        self.rune_vars = []
        values = SK.choices(_sock_table(), cls, kind)
        if not n or not values:
            return
        cfg = SETTINGS.setdefault("make_item", {})
        picks = list(cfg.get("runes") or [])
        head = tk.Frame(self.rune_box, bg=C["panel2"])
        head.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(S_, 0))
        self._label(head, SK.GROUP).pack(side="left")
        x = tk.Label(head, text="✕", bg=C["panel2"], fg=C["muted"], cursor="hand2", font=("Segoe UI", SMALL))
        x.pack(side="left", padx=(S_, 0))
        x.bind("<Button-1>", lambda e: self.clear_runes())
        x.bind("<Enter>", lambda e, w=x: w.configure(fg=C["red"]))
        x.bind("<Leave>", lambda e, w=x: w.configure(fg=C["muted"]))
        Tooltip(x, CLEAR_RUNES_TIP)
        for i in range(n):
            var = tk.StringVar(value=picks[i] if i < len(picks) and picks[i] in values else "")
            self.rune_vars.append(var)
            dd = dropdown(self.rune_box, var, [""] + values, on_pick=lambda _v: self._pick_runes(), width=18, free=True)
            dd.grid(row=1 + i // 3, column=i % 3, sticky="ew", padx=(0 if i % 3 == 0 else S_, 0), pady=(0, XS))
            dd.bind("<FocusOut>", lambda e: self._pick_runes(), add="+")
        for c in range(3):
            self.rune_box.columnconfigure(c, weight=1)

    def runes(self):
        """The picked runes, socket by socket; a typed name that isn't a rune counts as empty."""
        tab = _sock_table()
        return [v.get() for v in self.rune_vars if v.get() in tab]

    def _pick_runes(self):
        cfg = SETTINGS.setdefault("make_item", {})
        picks = [v.get() for v in self.rune_vars]
        if picks != list(cfg.get("runes") or [])[:len(picks)]:
            cfg["runes"] = picks + list(cfg.get("runes") or [])[len(picks):]
            self.draw_card()

    def clear_runes(self):
        """Every rune box empty; the boxes stay."""
        for v in self.rune_vars:
            v.set("")
        SETTINGS.setdefault("make_item", {})["runes"] = []
        self.draw_card()

    def fill(self):
        """The mods the base can roll, by group. Only the rows that changed change: a pick keeps the list, its
        scroll and its selection."""
        t = self.tree
        groups = self._groups()
        want = [hid for hid, _head, _rows in groups]
        for hid in t.get_children(""):
            if hid not in want:
                t.delete(hid)
        for i, (hid, head, rows) in enumerate(groups):
            if not t.exists(hid):
                t.insert("", i, iid=hid, text=head, open=True, tags=("head",))
            elif t.index(hid) != i:
                t.move(hid, "", i)
            tv_sync(t, rows, parent=hid)
        self._sel()

    def _groups(self):
        """-> [(group iid, heading, [(mod key, row options)])] for the search words and the kind picked."""
        words = [w for w in self.q.get().lower().split() if w]
        kind = self.kind.get()
        # r74 owner: desecrated and crafted mods in their own groups, each marked with its side and in its color
        def plain(o):
            return not o["desecrated"] and not o.get("crafted") and not o.get("rune")
        groups = (("PREFIXES", lambda o: o["side"] == "Prefix" and plain(o)),
                  ("SUFFIXES", lambda o: o["side"] == "Suffix" and plain(o)),
                  (AUGMENT_HEAD, lambda o: o.get("rune")),
                  ("DESECRATED", lambda o: o["desecrated"]), ("CRAFTED", lambda o: o.get("crafted")))
        out = []
        for head, fits in groups:
            if kind == "Prefix" and head != "PREFIXES" or kind == "Suffix" and head != "SUFFIXES" or \
                    kind == "Desecrated" and head != "DESECRATED" or kind == "Crafted" and head != "CRAFTED":
                continue
            found = [o for o in self.opts if fits(o) and all(w in o["text"].lower() for w in words)]
            if not found:
                continue
            rows = []
            for o in sorted(found, key=lambda o: (o["side"], o["tpl"].lower(), o["tier"])):
                why = MI.can_add(self.mods, o)
                extra = f"  · {o['side']}" if o["desecrated"] or o.get("crafted") or o.get("rune") else ""
                extra += f" · {o['rune']}" if o.get("rune") else ""
                chance = f"✕ {why}" if why else MI.pct(MI.chance(o, self.total))
                tag = "off" if why else "des" if o["desecrated"] else "craft" if o.get("crafted") else ""
                rows.append((o["key"], dict(text=o["text"] + extra, tags=(tag,) if tag else (),
                                            values=("C" if o.get("crafted") else f"T{o['tier']}", o["ilvl"] or "",
                                                    chance))))
            out.append(("group:" + head, head, rows))
        return out

    def _sel(self):
        o = self._picked()
        self.add_btn.configure(state="normal" if o and not MI.can_add(self.mods, o) else "disabled")

    def _picked(self):
        sel = self.tree.selection()
        return next((o for o in self.opts if sel and o["key"] == sel[0]), None)

    def add(self):
        o = self._picked()
        if not o or MI.can_add(self.mods, o):
            return
        self.mods.append(o)
        self.rid = None
        self.fill()
        self.draw_card()

    def remove(self, key):
        self.mods = [m for m in self.mods if m["key"] != key]
        self.open_key = None if self.open_key == key else self.open_key
        self.rid = None
        self.fill()
        self.draw_card()

    def clear(self):
        """r211 owner: Clear empties the mods, the runes and the base box. The page opens on its default base next
        time."""
        self.mods, self.open_key, self.rid = [], None, None
        for v in self.rune_vars:
            v.set("")
        self.base.set("")
        self.opts, self.total = [], 0
        SETTINGS.setdefault("make_item", {}).update(base="", runes=[])
        self.fill()
        self.draw_card()

    def toggle(self, key):
        self.open_key = None if self.open_key == key else key
        self.draw_card()

    def swap(self, key, new):
        self.mods = [new if m["key"] == key else m for m in self.mods]
        self.open_key = new["key"]
        self.rid = None
        self.fill()
        self.draw_card()

    # ---- r188 owner: copy any item in, then change its mods
    def take_copy(self, text):
        """The copy key's one read -> this page, only when it is a base this page knows. -> "Make an Item" when it
        took the item, else None and the page is unchanged: the copy goes on to Price Checks."""
        if IF.read_copy(text, MI.bases())["error"]:
            return None
        return "Make an Item" if self.paste.feed(text) else None

    def _fill_from(self, text):
        """A copied item -> its base, item level, quality, sockets and mods here. -> (took it, the status line)."""
        got = IF.read_copy(text, MI.bases())
        if got["error"]:
            return False, f"✕ {got['error']}."
        self.base.set(got["base"])
        if got["ilvl"]:
            self.ilvl.set(str(min(ILVL_MAX, int(got["ilvl"]))))
        self.quality.set(str(min(QUALITY_MAX, int(got["quality"] or 0))))
        self.sockets.set(str(min(SOCKETS_MAX, int(got["sockets"] or 0))))
        self.mods = []
        self.reload()
        self.mods, missed = IF.match_mods(got["mods"], self.opts)
        self.open_key, self.rid = None, None
        self.fill()
        self.draw_card()
        n = len(self.mods)
        line = f"✓ {got['base']} · {n} mod{'s' if n != 1 else ''}"
        return True, line + (f" · ✕ {len(missed)} not found" if missed else "")

    # ---- the item, as the game shows it
    def draw_card(self):
        """The card shows the item's current state. Its widgets are made once; a pick changes them in place."""
        if self.cardview is None:
            self.cardview = ForgeCard(self, self.card)
        cfg = SETTINGS["make_item"]
        added = socket_lines(self.base.get(), self.runes())
        lines = weapon_lines(self.base.get(), [m["text"].replace(" / ", "\n") for m in self.mods] + added,
                             cfg.get("quality"))
        self.cardview.update(self.base.get(), cfg, lines, added, self._art())
        self.check_btn.configure(state="normal" if self.mods else "disabled")
        self.show_result()

    def _art(self):
        """The base's picture from the game's image server, or None while it loads: then the card asks again."""
        pic = None
        try:
            from .pricecheck_page import art_url
            pic = self.app.pc_art(art_url(self.base.get()), ART_PX) \
                if hasattr(self.app, "pc_art") and self.base.get() else None
        except Exception:
            buglog.caught()
        if pic is None and hasattr(self.app, "pc_art") and self.base.get() and not getattr(self, "_art_tries", 0) > 5:
            self._art_tries = getattr(self, "_art_tries", 0) + 1
            self.page.after(800, self._art_retry)
        return pic

    def _art_retry(self):
        if self.page.winfo_exists():
            self.draw_card()

    # ---- price check: is it already for sale?
    def price(self):
        if not self.mods:
            return
        cfg = SETTINGS["make_item"]
        text = MI.item_text(self.base.get(), cfg["ilvl"], self.mods, cfg.get("quality"), cfg.get("sockets"))
        try:
            self.rid = self.app.add_item_text(text)
        except Exception:
            buglog.caught()
            self.rid = None
        self.show_result()

    def show_result(self):
        from .pricefmt import fmt_div
        rec = self.app.records.get(self.rid) if self.rid is not None and hasattr(self.app, "records") else None
        if not rec:
            self.result.configure(text="")
            self.open_btn.pack_forget()
            return
        st = rec.get("state")
        if st == "done":
            if rec.get("est") is not None:
                txt, col = f"✓ {rec.get('total', 0)} listings · Price {fmt_div(rec['est'])}", C["good"]
            else:
                txt, col = "✕ No listings", C["red"]
        elif st == "error":
            txt, col = "✕ " + (rec.get("label") or "Couldn't price it."), C["red"]
        else:
            txt, col = "… Searching", C["muted"]
            self.page.after(600, self.show_result)
        self.result.configure(text=txt, fg=col)
        self.open_btn.pack(side="right", padx=(0, S_))

    def open_check(self):
        rid = self.rid
        self.app.shell.open("checks")
        tree = getattr(self.app, "tree", None)
        if rid is not None and tree is not None and tree.exists(str(rid)):
            tree.selection_set(str(rid))
            tree.see(str(rid))
