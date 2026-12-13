"""2.84.0: Price Checks ↳ Favorites (feedback: a favorites (bookmark) tracker that takes a pasted trade link and
loads an item view like the Price Checks section plus the trade site options for that item, with Add to
favorites next to Open on trade site, and reorganize, rename, edit and delete through a context menu).

Left: your favorites in groups (drag to reorder or move between groups; right-click for everything; F2 renames,
Alt+↑/↓ moves, Delete removes, Ctrl+Z undoes). Middle: the item card with every filter (an item from Price Checks) or
the pasted search's filters (a trade link). Right: the trade site's listings, as on Price Checks.
GGG ToS: trade-site searches within its limits; nothing is bought, listed or whispered."""
import copy
import threading
import time
import re
import tkinter as tk
import webbrowser
from tkinter import simpledialog, ttk
from urllib.parse import quote

from . import buglog
from . import favorites as FV
from .core import linkscan as LS
from .config import SETTINGS
from .style import over_app, trade_icon
from .style import C
from .ui.dropdown import dropdown
from .ui import fieldmark

KEY = "favorites"
GROUP_PRE = "grp:"
SHARED_PRE = "s:"           # 2.132.6: a Community / Official favorite (not one of yours)
GROUP_TYPES = {"and": "All of these", "not": "None of these", "if": "If present", "count": "At least {n} of these",
               "weight": "Weighted sum ≥ {n}", "weight2": "Weighted sum ≥ {n}"}
FAV_WIDE_PX = 1440          # r194: from this page width up the listings sit beside the card; under it below


def _ago(ts):
    if not ts:
        return ""
    s = max(0, time.time() - ts)
    return "just now" if s < 60 else f"{int(s // 60)}m ago" if s < 3600 else f"{int(s // 3600)}h ago" \
        if s < 86400 else f"{int(s // 86400)}d ago"


FILTER_WORDS = {"lvl": "Level", "str": "Strength", "dex": "Dexterity", "int": "Intelligence", "ilvl": "Item level",
                "gem_level": "Gem level", "ar": "Armour", "es": "Energy Shield", "ev": "Evasion"}


def _pretty(key):
    return FILTER_WORDS.get(key) or key.replace("_", " ").strip().capitalize()


class FavoritesPage:
    # ---------------------------------------------------------------- the page
    def favs(self):
        if getattr(self, "fav_store", None) is None:
            self.fav_store = FV.FavStore()
        return self.fav_store

    def fav_open_tab(self):
        """3.3.0 owner: Favorites is a Price Checks tab."""
        self.shell.open_tab("pricecheck", "Favorites")

    def build_favorites(self, body):
        from .pricecheck_page import PCView
        P1, P2 = C["panel"], C["panel2"]
        self.fav_sel, self.fav_res, self.fav_busy = None, {}, set()
        from .share_page import VIEWS as SHARE_VIEWS  # noqa: F401
        # 3.3.0 owner: the same three rows as Regex's Favorites: find, act, add (share_page.share_toolbar)
        self.fav_q = tk.StringVar()
        self.fav_q.trace_add("write", lambda *_a: self.root.after_idle(self.fav_refill))
        tools, self.fav_view, self.fav_tools = self.share_toolbar(body, KEY, self.fav_q, self.fav_view_changed, {
            "main": ("Search", self.fav_tool_search, "Search the trade site for this favorite"),
            "open": ("Trade Site", self.fav_tool_open, "Open its search on the trade site"),
            "rename": ("Rename", self.fav_rename, "Rename one of yours"),
            "tags": ("Tags…", self.fav_tags, "Tag one of yours"),
            "post": ("Post", self.fav_post, "Share one of yours on the Community board"),
            "take": ("Add to Mine", self.fav_take, "Keep a Community or Built-in one in your Favorites"),
            "official": ("Make Built-in", self.fav_admin_official,
                         "Admin: moves this favorite to the Built-in list, or takes it back off."),
            "delete": ("Delete", lambda: self.fav_delete(self.fav_tv.selection()), "Delete yours. Ctrl+Z undoes it.")})
        tools.pack(fill="x")
        trade_icon(self.fav_tools["open"])
        bar = tk.Frame(body, bg=P1, padx=8)
        bar.pack(fill="x")
        self.fav_link_var = tk.StringVar()
        tk.Label(bar, text="Add", bg=P1, fg=C["muted"], font=("Segoe UI", 9)).pack(side="left", padx=(0, 8))
        ent = fieldmark.url(ttk.Entry(bar, textvariable=self.fav_link_var), "trade")
        ent.pack(side="left", fill="x", expand=True)
        self._fav_hint(ent)                               # P2 (2.104.0): a hint in the empty box
        ent.bind("<Return>", lambda e: self.fav_add_link())
        self.fav_link_entry = ent
        ttk.Button(bar, text="Add trade link", command=self.fav_add_link).pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="New group", command=self.fav_new_group).pack(side="left", padx=(8, 0))
        self.fav_msg = tk.Label(body, text="Right-click a favorite for everything you can do; drag to reorder.",
                                bg=P1, fg=C["muted"], anchor="w", justify="left", padx=12)
        self.fav_msg.pack(fill="x", pady=(8, 0))
        wrap = tk.Frame(body, bg=P2)
        self.limit_banner(body, wrap)                     # 2.103.3 (feedback): the "Staying under the limits" line
        self.notes_banner(body, wrap)                     # 3.0.7: Prices are from ... / Rating changed, one button
        wrap.pack(fill="both", expand=True, pady=(8, 0))
        # ---- your favorites
        lf = tk.Frame(wrap, bg=P1, width=300)             # P2: narrower list, wider card
        lf.pack(side="left", fill="y")
        lf.pack_propagate(False)
        from .chrome import PanelHead
        self.fav_head = PanelHead(lf, "Favorites")        # the theme's header strip, as on every other panel
        self.fav_head.pack(fill="x")
        tv = ttk.Treeview(lf, columns=("price", "when"), show="tree headings", selectmode="extended")
        tv.heading("#0", text="Name")
        tv.heading("price", text="Price")
        tv.heading("when", text="Checked")
        tv.column("#0", width=110, minwidth=80, stretch=True)
        tv.column("price", width=72, anchor="e", stretch=False)
        tv.column("when", width=78, anchor="e", stretch=False)
        sb = ttk.Scrollbar(lf, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(fill="both", expand=True)
        tv.tag_configure("group", font=("Segoe UI", 9, "bold"), foreground=C["accent"])
        self.fav_tv = tv
        self.list_register(KEY, tv, delete=self.fav_delete)
        tv.menu_actions = self.fav_menu_actions
        tv.bind("<<TreeviewSelect>>", lambda e: self.fav_selected())
        tv.bind("<Return>", lambda e: (self.fav_search(), "break")[-1])
        tv.bind("<F2>", lambda e: (self.fav_rename(), "break")[-1])
        tv.bind("<Alt-Up>", lambda e: (self.fav_step(-1), "break")[-1])
        tv.bind("<Alt-Down>", lambda e: (self.fav_step(1), "break")[-1])
        tv.bind("<Control-v>", lambda e: (self.fav_paste(e), "break")[-1])     # (a key press: one read)
        tv.bind("<ButtonPress-1>", self.fav_drag_start, add="+")
        tv.bind("<B1-Motion>", self.fav_drag_move, add="+")
        tv.bind("<ButtonRelease-1>", self.fav_drag_end, add="+")
        tv.bind("<<TreeviewOpen>>", lambda e: self.fav_group_open(True))
        tv.bind("<<TreeviewClose>>", lambda e: self.fav_group_open(False))
        from .chrome import EmptyState                    # 2.120.0: one empty look everywhere
        self.fav_empty = EmptyState(wrap, "★", "No favorites yet\nPress ☆ Favorite on a price check, or paste "
                                              "a trade-site link above.",
                                    button=("Open Price Checks", lambda: self.shell.open_tab("pricecheck", "Check")))
        # ---- the card
        mid = tk.Frame(wrap, bg=P2, width=480)
        mid.pack(side="left", fill="y")
        mid.pack_propagate(False)
        lcanvas, inner = self._pc_scroller(mid, padx=12)
        left = tk.Frame(inner, bg=P2)
        left.pack(fill="x")
        # r194 owner: "trade listings need moved beneath the favorited results or something, this layout doesn't
        # work in narrow drawer" - a narrow page lists them here, under the card: fav_layout_w
        nbox = tk.Frame(inner, bg=P2)
        ncount = tk.Label(nbox, text="", bg=P2, fg=C["text"], font=("Segoe UI", 10, "bold"), anchor="w")
        ncount.pack(fill="x", pady=(0, 8))
        nlist = tk.Frame(nbox, bg=P2)
        nlist.pack(fill="x")
        # ---- the listings
        right = tk.Frame(wrap, bg=P1)
        right.pack(side="left", fill="both", expand=True)
        head = tk.Frame(right, bg=P1, padx=12, pady=8)
        head.pack(fill="x")
        count = tk.Label(head, text="", bg=P1, fg=C["text"], font=("Segoe UI", 10, "bold"))
        count.pack(side="left")
        ob = trade_icon(ttk.Button(head, text="Trade Site", command=self.fav_open_trade, state="disabled"))
        rcanvas, lst = self._pc_scroller(right, padx=12, bg_key="panel")
        self.favv = PCView(left, lcanvas, lst, rcanvas, count, ob)
        self.favv.rid = None
        self.favv.redraw = lambda: self.fav_show()
        self.favv.recard = lambda: self.fav_show(card_only=True)
        self.favv.search_btn = None
        self.favv.head_open = ob                            # P2: the card's own button replaces it while shown
        self.fav_lf, self.fav_mid, self.fav_right, self.fav_wrap = lf, mid, right, wrap
        self.fav_nbox, self.fav_nlist, self.fav_ncount = nbox, nlist, ncount
        self.fav_wide_parts = (lst, count, rcanvas)
        self._fav_has, self._fav_narrow, self._fav_packed = True, None, (True, False)
        self.pcv_fit(self.favv, wrap, mid, lo=460, share=0.42, hi=900,    # 2.97.0: scale to fit; P2: a wider card
                     layout=self.fav_layout_w)
        wrap.bind("<Configure>", self._fav_wrap_cfg, add="+")     # the list takes ~a quarter of the page, the card
        self.fav_fill()
        self.fav_show()

    # ---------------------------------------------------------------- scale to fit
    FAV_LIST_SHARE, FAV_LIST_MIN, FAV_LIST_MAX = 0.26, 300, 460

    def fav_list_width(self, page_w):
        """The list column: about a quarter of the page, 300 to 460 px; the card and the listings take the rest."""
        return max(self.FAV_LIST_MIN, min(self.FAV_LIST_MAX, int(page_w * self.FAV_LIST_SHARE)))

    def _fav_wrap_cfg(self, e):
        if e.widget is not self.fav_wrap:
            return
        w = self.fav_list_width(e.width)
        try:
            if abs(int(self.fav_lf.cget("width")) - w) >= 4:
                self.fav_lf.config(width=w)
        except tk.TclError:
            pass

    def fav_layout(self, listings):
        """Nothing picked: the card takes the whole width after the list; else the listings sit beside it, or under
        the card on a narrow page. Re-packed only when that changes."""
        self._fav_has = bool(listings)
        self._fav_place()

    def fav_layout_w(self, width=None, check=False):
        """pcv_fit's layout for the page's width, as Price Checks has it: the shared layout_for says side or stack.
        check: -> does this width need the other layout? -> True when the layout changed."""
        from .core.bulk_layout import layout_for
        try:
            w = int(width if width is not None else self.fav_wrap.winfo_width())
            h = self.fav_wrap.winfo_height()
        except (tk.TclError, AttributeError):
            return False
        if w <= 1:
            return False
        narrow = layout_for(w, h, FAV_WIDE_PX) == "stack"
        if check or narrow == self._fav_narrow:
            return narrow != self._fav_narrow
        self._fav_narrow = narrow
        self._fav_place()
        return True

    def _fav_place(self):
        """Packs the listings beside the card, under it, or not at all, and points the view at the list in use."""
        has, narrow = getattr(self, "_fav_has", True), bool(getattr(self, "_fav_narrow", False))
        key = (has and not narrow, has and narrow)
        if key == getattr(self, "_fav_packed", None):
            return
        self._fav_packed = key
        v = self.favv
        old = v.lst
        try:
            if key[0]:
                self.fav_mid.pack_configure(fill="y", expand=False)
                self.fav_right.pack(side="left", fill="both", expand=True)
            else:
                self.fav_right.pack_forget()
                self.fav_mid.pack_configure(fill="both", expand=True)
            if key[1]:
                self.fav_nbox.pack(fill="x", pady=(16, 0))
            else:
                self.fav_nbox.pack_forget()
            v.lst, v.count, v.rcanvas = (self.fav_nlist, self.fav_ncount, v.lcanvas) if narrow \
                else self.fav_wide_parts
            if old is not v.lst:                         # hidden now: they go without a flicker
                for c in old.winfo_children():
                    c.destroy()
                v.cards, v.list_w = [], -1
        except tk.TclError:
            pass

    # ---------------------------------------------------------------- the list
    def _fav_in(self, st, gid):
        """A group's favorites, or the loose ones, that match the search box."""
        q = (self.fav_q.get() if getattr(self, "fav_q", None) is not None else "").strip().lower()
        rows = st.in_group(gid)
        if not q:
            return rows
        return [x for x in rows if q in str(x.get("name", "")).lower()
                or any(q in str(t).lower() for t in x.get("tags") or ())]

    def fav_refill(self):
        if getattr(self, "fav_tv", None) is not None:
            self.fav_fill()
            self.fav_tool_greys()

    def fav_tool_search(self):
        return self.fav_search()

    def fav_tool_open(self):
        if self.fav_view.get() != "Mine":
            return self.fav_shared_open()
        return self.fav_open_trade()

    def fav_tool_greys(self):
        """The toolbar follows the picked row: gray until there is one it works on."""
        tools = getattr(self, "fav_tools", None)
        if not tools:
            return
        if self.fav_view.get() != "Mine":
            r = self._fav_shared_one()
            self.share_tool_greys(tools, {"main": bool(r), "open": bool(r), "take": bool(r),
                                          "delete": self.share_can_delete((r or {}).get("_post"))},
                                  (r or {}).get("_post"))
        else:
            sel = self.fav_tv.selection()
            ids = self._fav_ids(sel)
            one = len(ids) == 1 and len(sel) == 1
            self.share_tool_greys(tools, {"main": one, "open": one, "rename": len(sel) == 1, "tags": one,
                                          "post": one, "delete": bool(sel)})
        head = getattr(self, "fav_head", None)
        if head is not None:
            n = len([i for i in self.fav_tv.get_children("") for i in [i] + list(self.fav_tv.get_children(i))
                     if not str(i).startswith(GROUP_PRE)])
            head.config(text=f"FAVORITES · {n} · {self.fav_view.get()}")

    def fav_fill(self, select=None):
        tv = getattr(self, "fav_tv", None)
        if tv is None:
            return
        if getattr(self, "fav_view", None) is not None and self.fav_view.get() != "Mine":
            return self.fav_shared_fill()
        st = self.favs()
        keep = list(select) if select is not None else list(tv.selection())
        want = [("", f["id"]) for f in self._fav_in(st, "")] + [x for g in st.groups for x in
                [("", GROUP_PRE + g["id"])] + [(GROUP_PRE + g["id"], f["id"]) for f in self._fav_in(st, g["id"])]]
        have = [x for c in tv.get_children("") for x in [("", c)] + [(c, i) for i in tv.get_children(c)]]
        if want == have:
            self._fav_empty_show(st)
            self._fav_fill_same(st)                   # 2.103.4 (feedback: Favorites still flickered): same rows -
            if select is not None:                    # their words change in place, nothing is built again
                keep = [i for i in keep if tv.exists(i)]
                if keep and list(tv.selection()) != keep:
                    tv.selection_set(keep)
                    tv.see(keep[0])
            return
        tv.delete(*tv.get_children())
        for f in self._fav_in(st, ""):
            self._fav_row("", f)
        for g in st.groups:
            n = len(self._fav_in(st, g["id"]))
            tv.insert("", "end", iid=GROUP_PRE + g["id"], text=f"{g['name']}  ({n})", open=g.get("open", True),
                      values=("", ""), tags=("group",))
            for f in self._fav_in(st, g["id"]):
                self._fav_row(GROUP_PRE + g["id"], f)
        keep = [i for i in keep if tv.exists(i)]
        if keep:
            tv.selection_set(keep)
            tv.see(keep[0])
        self._fav_empty_show(st)

    def _fav_empty_show(self, st):
        self.fav_tool_greys()
        if st.items or st.groups:
            self.fav_empty.place_forget()
        else:
            self._fav_empty_place()

    def _fav_empty_place(self):
        """3.3.0 owner: the empty box sat over the item panel. It goes on the list it speaks for, and wraps to it."""
        e, tv = self.fav_empty, self.fav_tv
        try:
            e.place(in_=tv, relx=0.5, rely=0.5, anchor="center", relwidth=0.94)
            e.lift()
            e._wrap = max(120, int(tv.winfo_width() * 0.94) - 60)
            e._fit()
        except tk.TclError:
            e.place(relx=0.5, rely=0.4, anchor="center")

    def _fav_hint(self, ent):
        """P2: "Paste a trade-site search link here" in gray while the box is empty and not being typed in."""
        hint = "Paste a trade-site search link here"
        lab = tk.Label(ent, text=hint, bg=C["odd"], fg=C["muted"],
                       font=("Segoe UI", 9), anchor="w", cursor="xterm")

        def show(_e=None):
            if not self.fav_link_var.get() and self.root.focus_get() is not ent:
                lab.place(x=6, rely=0.5, anchor="w")
            else:
                lab.place_forget()
        lab.bind("<Button-1>", lambda e: (lab.place_forget(), ent.focus_set()))
        ent.bind("<FocusIn>", show, add="+")
        ent.bind("<FocusOut>", show, add="+")
        self.fav_link_var.trace_add("write", lambda *a: show())
        self.root.after(50, show)

    def _fav_fill_same(self, st):
        tv = self.fav_tv
        for f in st.items:
            last = f.get("last") or {}
            text = ("🔗 " if f.get("kind") == "link" else "◆ ") + f["name"]
            vals = (last.get("price") or "", _ago(last.get("ts")))
            if tv.item(f["id"], "text") != text or tuple(str(x) for x in tv.item(f["id"], "values")) != vals:
                tv.item(f["id"], text=text, values=vals)
        for g in st.groups:
            text = f"{g['name']}  ({len(st.in_group(g['id']))})"
            if tv.item(GROUP_PRE + g["id"], "text") != text:
                tv.item(GROUP_PRE + g["id"], text=text)
            if bool(tv.item(GROUP_PRE + g["id"], "open")) != bool(g.get("open", True)):
                tv.item(GROUP_PRE + g["id"], open=g.get("open", True))

    def _fav_row(self, parent, f):
        last = f.get("last") or {}
        icon = "🔗 " if f.get("kind") == "link" else "◆ "
        self.fav_tv.insert(parent, "end", iid=f["id"], text=icon + f["name"],
                           values=(last.get("price") or "", _ago(last.get("ts"))))

    def fav_changed(self, select=None):
        self.favs().save()
        self.fav_fill(select)

    def _fav_ids(self, sel=None):
        sel = self.fav_tv.selection() if sel is None else sel
        return [i for i in sel if not str(i).startswith((GROUP_PRE, SHARED_PRE))]

    # ---------------------------------------------------------------- 2.132.6: Community / Official favorites
    @staticmethod
    def _fav_share_key(d):
        import json
        return json.dumps(d.get("query") or {}, sort_keys=True)

    def fav_view_changed(self):
        mine = self.fav_view.get() == "Mine"
        self.fav_sel = None                                # the card on the right belongs to the view it came from
        if mine:
            self.fav_tv.delete(*self.fav_tv.get_children())
            self.fav_fill()
            self.fav_show()
            return self.fav_tool_greys()
        self.share_fetch("trade", self.fav_shared_fill)
        self.fav_shared_fill()
        self.fav_show()

    def fav_shared_fill(self):
        if getattr(self, "fav_view", None) is None or self.fav_view.get() == "Mine":
            return
        from .share_page import view_rows
        tv = self.fav_tv
        keep = [i for i in tv.selection() if str(i).startswith(SHARED_PRE)]
        tv.delete(*tv.get_children())
        self.fav_shared = {}
        rows = view_rows(self.fav_view.get(), [], self.share_posts("trade"), self.share_official("trade"),
                         self._fav_share_key)
        q = (self.fav_q.get() if getattr(self, "fav_q", None) is not None else "").strip().lower()
        if q:
            rows = [r for r in rows if q in str(r["data"].get("name", "")).lower()
                    or any(q in str(t).lower() for t in r["data"].get("tags") or ())]
        for n, r in enumerate(rows):
            d, post = r["data"], r.get("_post") or {}
            iid = SHARED_PRE + (str(post["id"]) if post else f"o{n}")
            self.fav_shared[iid] = dict(r, data=d)
            by = (post.get("author") or {}).get("name") or d.get("author", "")
            last = (self.favs().get(iid) or {}).get("last") or {}       # (searched this session: its price)
            tv.insert("", "end", iid=iid, text="🔗 " + str(d.get("name", "")), values=(last.get("price") or "", by))
        keep = [i for i in keep if tv.exists(i)]
        if keep:
            tv.selection_set(keep)
        self.fav_shared_greys()
        if rows:
            self.fav_empty.place_forget()
        else:
            self._fav_empty_place()

    def _fav_shared_one(self):
        sel = [i for i in self.fav_tv.selection() if str(i).startswith(SHARED_PRE)]
        return self.fav_shared.get(sel[0]) if len(sel) == 1 and hasattr(self, "fav_shared") else None

    def fav_shared_greys(self):
        return self.fav_tool_greys()

    def fav_shared_show(self):
        """A picked Community or Official favorite shows its search and its listings on the right, as yours do."""
        sel = [i for i in self.fav_tv.selection() if str(i).startswith(SHARED_PRE)]
        r = self._fav_shared_one()
        if not r or len(sel) != 1:
            return None
        d = r["data"]
        info = {"league": SETTINGS.get("league") or "", "query": copy.deepcopy(d.get("query") or {}),
                "sort": copy.deepcopy(d.get("sort") or {"price": "asc"})}
        g = self.favs().guest(sel[0], self._fav_shared_url(d), info, str(d.get("name") or "") or None)
        if self.fav_sel == g["id"]:
            return g
        self.fav_sel = g["id"]
        self.fav_show(first=True)
        return g

    def fav_admin_official(self):
        post = (self._fav_shared_one() or {}).get("_post")
        if not post:
            return self.fav_say("Pick a Community or Built-in favorite.")
        return self.share_admin("trade", post, "unpromote" if post.get("promoted") else "promote",
                                self.fav_shared_fill)

    def _fav_shared_url(self, d):
        """The trade site link of a shared favorite. 3.3.0 owner: it opened with any seller; it follows your
        Seller setting, Instant Buyout unless you changed it, like your own favorites."""
        import json
        from .trade import STATUS_CHOICES
        league = SETTINGS.get("league") or "Standard"
        q = copy.deepcopy(d.get("query") or {})
        q["status"] = {"option": dict(STATUS_CHOICES).get(SETTINGS.get("status"), "securable")}
        body = {"query": q, "sort": d.get("sort") or {"price": "asc"}}
        return (f"https://www.pathofexile.com/trade2/search/poe2/{quote(league)}?q="
                + quote(json.dumps(body, separators=(",", ":"))))

    def fav_shared_open(self):
        r = self._fav_shared_one()
        if r:
            webbrowser.open(self._fav_shared_url(r["data"]))

    def fav_take(self):
        """A shared favorite -> yours (a trade-link favorite with its search)."""
        r = self._fav_shared_one()
        if not r:
            return self.fav_say("Pick a Community or Built-in favorite.")
        d = r["data"]
        info = {"league": SETTINGS.get("league") or "", "query": copy.deepcopy(d.get("query") or {}),
                "sort": copy.deepcopy(d.get("sort") or {"price": "asc"})}
        f = self.favs().add_link(self._fav_shared_url(d), info, name=str(d.get("name") or "") or None)
        if d.get("tags"):
            f["tags"] = list(d["tags"])
        self.favs().save()
        self.fav_say(f"\"{f['name']}\" is in your favorites, under Mine.", C["green"])
        return f

    def fav_post(self):
        """Post one of yours: its search's filters only (never an account, a price paid or a note)."""
        f = self._fav_one()
        if not f:
            return self.fav_say("Pick one of your favorites to post it.")

        def send(q, sort):
            data = {"name": str(f["name"])[:60], "query": q, "sort": sort or {"price": "asc"}}
            item = FV.link_name(q)
            if item:
                data["item"] = item[:80]
            if f.get("tags"):
                data["tags"] = list(f["tags"])
            return self.share_post("trade", data, self.fav_shared_fill)
        if f.get("kind") == "link":
            return send(FV.clean_query(f.get("query")), f.get("sort"))
        url = self._fav_url(f)
        if not url:
            return self.fav_say("Search it first (Enter) - then it can be posted.")
        self.run_bg(lambda: FV.read_link(url), lambda res: send(FV.clean_query(res[0]["query"]), res[0].get("sort"))
                    if res and res[0] else self.fav_say(res[1] if res else "Couldn't read its search.", C["red"]))
        return True

    def fav_tags(self):
        f = self._fav_one()
        if not f:
            return self.fav_say("Pick one of your favorites to tag it.")

        def save(tags):
            f["tags"] = tags
            self.fav_changed()
        return self.share_tags(f["name"], f.get("tags"), save)

    def _fav_groups_sel(self, sel=None):
        sel = self.fav_tv.selection() if sel is None else sel
        return [i[len(GROUP_PRE):] for i in sel if str(i).startswith(GROUP_PRE)]

    def fav_say(self, text, col=None):
        if hasattr(self, "fav_msg"):
            self.fav_msg.config(text=text, fg=col or C["muted"])

    def fav_menu_actions(self, sel):
        ids, gids = self._fav_ids(sel), self._fav_groups_sel(sel)
        one = len(ids) == 1 and not gids
        acts = []
        if getattr(self, "fav_view", None) is not None and self.fav_view.get() != "Mine":
            r = self._fav_shared_one()
            return [("Search now", self.fav_search, bool(r), "Enter"),
                    ("Trade Site", self.fav_shared_open, bool(r)), ("Add to Mine", self.fav_take, bool(r)),
                    ("Report…", lambda: self.share_report("trade", (r or {}).get("_post"), self.fav_shared_fill),
                     bool(r and r.get("_post")))] + self.share_admin_actions("trade", (r or {}).get("_post"),
                                                                             self.fav_shared_fill)
        if one:
            acts += [("Search now", self.fav_search, True, "Enter"),
                     ("Trade Site", self.fav_open_trade, True),
                     ("Copy trade link", self.fav_copy_link, True), None,
                     ("Rename…", self.fav_rename, True, "F2"),
                     ("Edit…", self.fav_edit, True),
                     ("Duplicate", self.fav_duplicate, True),
                     ("Tags…", self.fav_tags, True),                             # 2.132.6
                     ("Post to Community", self.fav_post, True), None,
                     ("Move up", lambda: self.fav_step(-1), True, "Alt+↑"),
                     ("Move down", lambda: self.fav_step(1), True, "Alt+↓")]
        if ids:
            acts += [(f"Move {len(ids)} to group…" if len(ids) > 1 else "Move to group…", self.fav_move_to, True)]
        if len(gids) == 1 and not ids:
            acts += [("Rename group…", self.fav_rename, True, "F2"),
                     ("Move group up", lambda: self.fav_step(-1), True, "Alt+↑"),
                     ("Move group down", lambda: self.fav_step(1), True, "Alt+↓")]
        acts += [None, ("New group…", self.fav_new_group, True)]   # (GGG policy: no Paste item - a click never reads)
        return acts

    # ---------------------------------------------------------------- adding
    def pc_add_fav(self, rec=None, btn=None):
        """☆ Favorite on Price Checks (and Bulk Pricing's picked item: rec, its button): this item with your
        filters."""
        rec = rec or self.records.get(getattr(self, "pc_rid", None))
        if not rec:
            return
        st = self.favs()
        if rec.get("fav") and st.get(rec["fav"]):
            self.fav_open_tab()
            return self.fav_pick(rec["fav"])
        f = st.add_item(rec)
        rec["fav"] = f["id"]
        self.fav_store_last(f, rec)
        self.fav_changed([f["id"]])
        self.pc_fav_state(rec, btn)
        try:
            self.app_toast(f"\"{f['name']}\" is in Price Checks › Favorites.", title="Added to favorites",
                           kind="success", actions=(("Open", lambda: (self.fav_open_tab(), self.fav_pick(f["id"]))),
                                                    ("Rename", lambda: (self.fav_open_tab(), self.fav_pick(f["id"]),
                                                                        self.fav_rename()))))
        except Exception:
            buglog.caught()

    def pc_fav_state(self, rec, btn=None):
        b = btn if btn is not None else getattr(self, "pc_fav_btn", None)
        if b is None:
            return
        on = bool(rec and rec.get("fav") and self.favs().get(rec["fav"]))
        b.config(text="★ Favorited" if on else "☆ Favorite", state="normal" if rec else "disabled")

    def fav_paste(self, event):
        """Ctrl+V on the list: the trade link on the clipboard, read once for this key press."""
        from .clipread import app_paste
        t = app_paste(self.root, event)
        if not FV.is_link(t):
            return self.fav_say("The clipboard has no trade-site link. Copy the address of a trade search first.",
                                C["red"])
        self.fav_link_var.set(t.strip())
        self.fav_add_link()

    def fav_add_link(self, url=None, group=None):
        if url is None and not fieldmark.ok(getattr(self, "fav_link_entry", None)):     # a URL field
            return None
        url = (url or self.fav_link_var.get()).strip()
        if not FV.is_link(url):
            return self.fav_say("Paste a trade search link from pathofexile.com.", C["red"])
        if group is None:
            gids = self._fav_groups_sel()
            f0 = self.favs().get((self._fav_ids() or [None])[0])
            group = gids[0] if gids else (f0.get("group", "") if f0 else "")
        self.fav_say("Reading the link…")

        def work():
            info, err = FV.read_link(url)
            self.ui_q.put(("fav_link_read", url, info, err, group))
        threading.Thread(target=work, daemon=True).start()

    def ev_fav_link_read(self, url, info, err, group):
        if err:
            return self.fav_say(err, C["red"])
        name = simpledialog.askstring("Name this bookmark", "Name:", initialvalue=FV.link_name(info["query"]),
                                      parent=self.root)     # 2.103.3 (feedback): a name when it's added
        if name is None:
            return self.fav_say("Not added.")
        f = self.favs().add_link(url, info, name=name.strip() or None, group=group or "")
        LS.hold(url)                                      # A34: saved as not checked yet; the app never opens it
        self.fav_link_var.set("")
        self.fav_changed([f["id"]])
        self.fav_say(f"Added \"{f['name']}\".", C["green"])
        self.fav_pick(f["id"])

    def fav_new_group(self):
        name = simpledialog.askstring("New group", "Name of the group:", parent=self.root)
        if not name or not name.strip():
            return
        g = self.favs().add_group(name.strip())
        ids = self._fav_ids()
        if ids:                                           # the selected favorites go into it
            self.favs().move(ids, g["id"])
        self.fav_changed([GROUP_PRE + g["id"]])

    # ---------------------------------------------------------------- organizing
    def fav_rename(self):
        ids, gids = self._fav_ids(), self._fav_groups_sel()
        st = self.favs()
        if len(ids) == 1:
            f = st.get(ids[0])
            name = simpledialog.askstring("Rename favorite", "Name:", initialvalue=f["name"], parent=self.root)
            if name and name.strip():
                f["name"] = name.strip()
                self.fav_changed()
                self.fav_show()
        elif len(gids) == 1:
            g = st.group(gids[0])
            name = simpledialog.askstring("Rename group", "Name:", initialvalue=g["name"], parent=self.root)
            if name and name.strip():
                g["name"] = name.strip()
                self.fav_changed()

    def fav_step(self, d):
        ids, gids, st = self._fav_ids(), self._fav_groups_sel(), self.favs()
        if len(ids) == 1 and st.step(ids[0], d):
            self.fav_changed()
        elif len(gids) == 1 and not ids and st.step_group(gids[0], d):
            self.fav_changed()

    def fav_duplicate(self):
        ids = self._fav_ids()
        if len(ids) == 1:
            c = self.favs().duplicate(ids[0])
            if c:
                self.fav_changed([c["id"]])

    def fav_group_choice(self, title, current=""):
        """A small window: pick a group (or none, or a new one) -> group id, "" or None (canceled)."""
        st = self.favs()
        names = ["(no group)"] + [g["name"] for g in st.groups] + ["New group…"]
        dlg = tk.Toplevel(self.root)
        over_app(dlg, self.dlg_parent())               # 2.114.3: over the app, on its monitor
        dlg.title(title)
        dlg.configure(bg=C["panel2"], padx=16, pady=12)
        dlg.transient(self.root)
        tk.Label(dlg, text="Group:", bg=C["panel2"], fg=C["text"]).pack(anchor="w")
        cur = st.group(current)
        var = tk.StringVar(value=cur["name"] if cur else names[0])
        cb = dropdown(dlg, var, names, width=32)
        cb.pack(fill="x", pady=(4, 8))
        out = {"v": None}

        def ok():
            out["v"] = var.get()
            dlg.destroy()
        row = tk.Frame(dlg, bg=C["panel2"])
        row.pack(fill="x")
        ttk.Button(row, text="OK", style="Primary.TButton", command=ok).pack(side="right")
        ttk.Button(row, text="Cancel", command=dlg.destroy).pack(side="right", padx=(0, 8))
        dlg.bind("<Return>", lambda e: ok())
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        cb.focus_set()
        try:
            dlg.grab_set()
        except tk.TclError:
            pass
        self.root.wait_window(dlg)
        v = out["v"]
        if v is None:
            return None
        if v == "(no group)":
            return ""
        if v == "New group…":
            name = simpledialog.askstring("New group", "Name of the group:", parent=self.root)
            return st.add_group(name.strip())["id"] if name and name.strip() else None
        return next((g["id"] for g in st.groups if g["name"] == v), "")

    def fav_move_to(self):
        ids = self._fav_ids()
        if not ids:
            return
        cur = self.favs().get(ids[0]).get("group", "")
        gid = self.fav_group_choice("Move to group", cur)
        if gid is None:
            return
        self.favs().move(ids, gid)
        self.fav_changed(ids)

    def fav_group_open(self, on):
        f = self.fav_tv.focus()
        if str(f).startswith(GROUP_PRE):
            g = self.favs().group(f[len(GROUP_PRE):])
            if g:
                g["open"] = on
                self.favs().save()

    def fav_delete(self, rows):
        if getattr(self, "fav_view", None) is not None and self.fav_view.get() != "Mine":
            post = (self._fav_shared_one() or {}).get("_post")      # one of the board's: its author or an admin
            if not self.share_can_delete(post):
                return self.fav_say("Only its author or an admin can delete a favorite from the board.")
            return self.share_delete("trade", post, self.fav_shared_fill)
        st = self.favs()
        ids, gids = self._fav_ids(rows), self._fav_groups_sel(rows)
        undo = []
        names = [st.get(i)["name"] for i in ids if st.get(i)]
        if ids:
            _gone, restore = st.remove(ids)
            undo.append(restore)
            for rid, rec in list(self.records.items()):        # their open cards go too
                if rec.get("src") == "fav" and rec.get("fav") in ids:
                    self.records.pop(rid, None)
        for g in gids:
            r = st.remove_group(g)
            if r:
                undo.append(r)
        if not undo:
            return
        label = (f"\"{names[0]}\"" if len(names) == 1 and not gids else
                 f"{len(ids)} favorite{'s' if len(ids) != 1 else ''}" + (f" and {len(gids)} group"
                                                                          f"{'s' if len(gids) != 1 else ''}" if gids else ""))

        def restore_all():
            for r in reversed(undo):
                r()
            self.fav_changed()
        self.push_undo(KEY, label, restore_all)
        if self.fav_sel in ids:
            self.fav_sel = None
        self.fav_changed([])
        self.fav_show()
        self.fav_say(f"Removed {label}" + (" (their favorites stay, ungrouped)" if gids else "") +
                     ". Ctrl+Z puts it back.")

    # ---- drag and drop
    def fav_drag_start(self, e):
        self._fav_drag = {"row": self.fav_tv.identify_row(e.y), "y": e.y, "on": False}

    def fav_drag_move(self, e):
        d = getattr(self, "_fav_drag", None)
        if d and d["row"] and abs(e.y - d["y"]) > 6:
            d["on"] = True
            self.fav_tv.configure(cursor="fleur")

    def fav_drag_end(self, e):
        d, self._fav_drag = getattr(self, "_fav_drag", None), None
        tv = self.fav_tv
        tv.configure(cursor="")
        if not d or not d["on"]:
            return
        target = tv.identify_row(e.y)
        self.fav_drop(d["row"], target, e.y)

    def fav_drop(self, row, target, y=None):
        """Drop `row` (with the other selected rows) on `target`: on a group = into it; on a favorite = before it (or
        after it, lower half of the row); on empty space = ungrouped, at the end."""
        st, tv = self.favs(), self.fav_tv
        if str(row).startswith(GROUP_PRE):                        # a group: reorder the groups
            if str(target).startswith(GROUP_PRE):
                st.move_group(row[len(GROUP_PRE):], target[len(GROUP_PRE):])
            elif target and st.get(target) and st.get(target).get("group"):
                st.move_group(row[len(GROUP_PRE):], st.get(target)["group"])
            else:
                st.move_group(row[len(GROUP_PRE):], None)
            return self.fav_changed([row])
        sel = set(tv.selection())
        ids = self._fav_ids(sel if row in sel else {row})          # dragging a row outside the selection: just it
        ids = [f["id"] for f in st.items if f["id"] in ids]
        if target in ids:
            return
        if not target:
            st.move(ids, "")
        elif str(target).startswith(GROUP_PRE):
            st.move(ids, target[len(GROUP_PRE):])
        else:
            t = st.get(target)
            before = target
            if y is not None:
                bb = tv.bbox(target)
                if bb and y > bb[1] + bb[3] / 2:                   # lower half: after it
                    sib = st.in_group(t.get("group", ""))
                    i = sib.index(t)
                    nxt = next((s for s in sib[i + 1:] if s["id"] not in ids), None)
                    before = nxt["id"] if nxt else None
            st.move(ids, t.get("group", ""), before)
        self.fav_changed(ids)

    # ---------------------------------------------------------------- edit
    def fav_edit(self):
        ids = self._fav_ids()
        if len(ids) != 1:
            return
        st = self.favs()
        f = st.get(ids[0])
        dlg = tk.Toplevel(self.root)
        over_app(dlg, self.dlg_parent())               # 2.114.3: over the app, on its monitor
        dlg.title("Edit favorite")
        P2 = C["panel2"]
        dlg.configure(bg=P2, padx=16, pady=12)
        dlg.transient(self.root)
        vars_ = {}
        rows = [("name", "Name", f["name"]), ("note", "Note", f.get("note") or "")]
        if f.get("kind") == "link":
            rows.append(("url", "Trade link", f.get("url") or ""))
        for key, label, val in rows:
            tk.Label(dlg, text=label, bg=P2, fg=C["text"]).pack(anchor="w")
            v = tk.StringVar(value=val)
            box = fieldmark.field(ttk.Entry(dlg, textvariable=v, width=60), "trade" if key == "url" else None)
            box.pack(fill="x", pady=(2, 8))
            vars_[key] = v
        tk.Label(dlg, text="Group", bg=P2, fg=C["text"]).pack(anchor="w")
        gnames = ["(no group)"] + [g["name"] for g in st.groups]
        cur = st.group(f.get("group", ""))
        gv = tk.StringVar(value=cur["name"] if cur else gnames[0])
        dropdown(dlg, gv, gnames, width=20).pack(fill="x", pady=(2, 8))
        msg = tk.Label(dlg, text="", bg=P2, fg=C["red"], anchor="w")
        msg.pack(fill="x")

        def save():
            if not fieldmark.ok_in(dlg):                # owner, 9 Dec: the link box checks links, the rest take none
                return None
            name = vars_["name"].get().strip()
            if not name:
                return msg.config(text="It needs a name.")
            f["name"], f["note"] = name, vars_["note"].get().strip()
            gid = next((g["id"] for g in st.groups if g["name"] == gv.get()), "")
            if gid != f.get("group", ""):
                st.move([f["id"]], gid)
            new_url = vars_.get("url").get().strip() if "url" in vars_ else None
            dlg.destroy()
            if new_url and new_url != f.get("url"):
                if not FV.is_link(new_url):
                    self.fav_say("That isn't a trade-site link - the old search is kept.", C["red"])
                else:
                    self.fav_relink(f["id"], new_url)
            self.fav_changed([f["id"]])
            self.fav_show()
        row = tk.Frame(dlg, bg=P2)
        row.pack(fill="x")
        ttk.Button(row, text="Save", style="Primary.TButton", command=save).pack(side="right")
        ttk.Button(row, text="Cancel", command=dlg.destroy).pack(side="right", padx=(0, 8))
        dlg.bind("<Return>", lambda e: save())
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        try:
            dlg.grab_set()
        except tk.TclError:
            pass

    def fav_relink(self, fid, url):
        self.fav_say("Reading the link…")

        def work():
            info, err = FV.read_link(url)
            self.ui_q.put(("fav_relinked", fid, url, info, err))
        threading.Thread(target=work, daemon=True).start()

    def ev_fav_relinked(self, fid, url, info, err):
        f = self.favs().get(fid)
        if f is None:
            return
        if err:
            return self.fav_say(err, C["red"])
        f.update(url=url, league=info.get("league") or "", query=info["query"], sort=info.get("sort"),
                 qid=info.get("qid"))
        LS.hold(url)
        self.fav_res.pop(fid, None)
        self.fav_changed([fid])
        self.fav_say(f"\"{f['name']}\" now uses the new link.", C["green"])
        if self.fav_sel == fid:
            self.fav_show()

    # ---------------------------------------------------------------- open / search
    def fav_pick(self, fid):
        tv = getattr(self, "fav_tv", None)
        if tv is not None and tv.exists(fid):
            parent = tv.parent(fid)
            if parent:
                tv.item(parent, open=True)
            tv.selection_set(fid)
            tv.focus(fid)
            tv.see(fid)
        self.fav_selected()

    def fav_selected(self):
        if getattr(self, "fav_view", None) is not None and self.fav_view.get() != "Mine":
            self.fav_shared_greys()
            return self.fav_shared_show()
        self.fav_tool_greys()
        ids = self._fav_ids()
        fid = ids[0] if len(ids) == 1 and len(self.fav_tv.selection()) == 1 else None
        if fid == self.fav_sel:
            return
        self.fav_sel = fid
        self.fav_show(first=True)

    def fav_rec(self, f, make=True):
        """An item favorite's live record (made the first time it's opened)."""
        rid = next((r["id"] for r in self.records.values() if r.get("src") == "fav" and r.get("fav") == f["id"]), None)
        if rid is not None or not make:
            return self.records.get(rid)
        rid = self.next_id
        self.next_id += 1
        self.records[rid] = {"id": rid, "item": FV.unpack_item(f["item"]), "state": "idle", "label": "", "total": 0,
                             "prices": [], "est": None, "qid": None, "time": time.time(),
                             "resolved": bool(f.get("resolved")), "mark": "new", "raw": f.get("raw") or "",
                             "src": "fav", "fav": f["id"], "opts": copy.deepcopy(f.get("opts") or {}),
                             "fav_last": dict(f.get("last") or {})}
        self.dirty = True
        return self.records[rid]

    def fav_show(self, first=False, card_only=False):
        """Draw the selected favorite. Picking one never searches: the trade site is asked only on Search.
        2.103.3 (feedback: every action flickered): the card is built out of sight and swapped in immediately, and
        card_only keeps the listings as they are."""
        v = getattr(self, "favv", None)
        if v is None:
            return
        f = self.favs().get(self.fav_sel) if self.fav_sel else None
        self.fav_layout(f is not None)
        keep = card_only and f is not None and f.get("kind") == "item" and v.rid is not None
        real, old = v.left, list(v.left.winfo_children())
        top = v.lcanvas.yview()[0] if keep else 0
        holder = tk.Frame(real, bg=C["panel2"])
        v.left = holder
        try:
            self._fav_show_into(v, f, first, keep)
        finally:
            v.left = real
            for w in old:
                w.destroy()
            holder.pack(fill="both", expand=True)
            v.lcanvas.update_idletasks()
            v.lcanvas.yview_moveto(top)

    def _fav_show_into(self, v, f, first, keep):
        rid0 = v.rid
        v.rid = None
        v.search_btn = None
        v.open_btn = v.head_open                            # (the old card's button is gone with the old card)
        if f is None:
            n = len(self._fav_ids()) if hasattr(self, "fav_tv") else 0
            if not (self.favs().items or self.favs().groups):
                v.open_btn.config(state="disabled")             # P2: the empty list says what to do
                return self.pcv_entries(v, None, 0, 0, "")
            tk.Label(v.left, text=f"{n} favorites selected" if n > 1 else "Pick a favorite on the left.",
                     bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 10), anchor="nw", justify="left").pack(
                fill="x", pady=12)
            v.open_btn.config(state="disabled")
            return self.pcv_entries(v, None, 0, 0, "")
        if f.get("kind") == "item":
            rec = self.fav_rec(f)
            v.rid = rec["id"]
            _card, v.search_btn = self.pcv_card(v, rec)
            self._fav_note(v, f)
            if not (keep and rid0 == rec["id"]):
                self.pcv_list(v, rec)
            return                                      # owner, 9 Dec: a pick only shows it; Search asks the trade site
        self.fav_link_card(v, f)
        self._fav_note(v, f)
        res = self.fav_res.get(f["id"])
        v.open_btn.config(state="normal")
        if f["id"] in self.fav_busy:
            self.pcv_entries(v, None, 0, 0, "Searching the trade site…")
        elif res is None:
            self.pcv_entries(v, None, 0, 0, "")
        elif res.get("err"):
            self.pcv_entries(v, None, 0, 0, "Couldn't search: " + res["err"][:90])
        else:
            from .trade import RAW_LISTINGS
            ids = res.get("ids") or []
            self.pcv_entries(v, [RAW_LISTINGS[i] for i in ids if i in RAW_LISTINGS], res.get("total", 0), len(ids),
                             rec={"id": "link:" + f["id"]})       # (the cards' open state: per favorite)

    def _fav_note(self, v, f):
        if f.get("note"):
            tk.Label(v.left, text=f["note"], bg=C["panel2"], fg=C["muted"], font=("Segoe UI", 9, "italic"),
                     anchor="w", justify="left", wraplength=440).pack(fill="x", pady=(8, 0))

    def fav_rec_changed(self, rec, redraw=True, card_only=False):
        """Price Checks' card machinery changed an item favorite (a filter, a search): keep it, redraw it.
        2.103.3: redraw=False - a tick painted in place; card_only - the listings stay."""
        f = self.favs().get(rec.get("fav"))
        if f is not None:
            f["item"], f["opts"] = FV.pack_item(rec["item"]), copy.deepcopy(rec.get("opts") or {})
            f["resolved"] = bool(rec.get("resolved"))
            if rec.get("state") == "done":
                self.fav_store_last(f, rec)
            self._fav_save_soon()
        v = getattr(self, "favv", None)
        if redraw and v is not None and v.rid == rec["id"]:
            self.fav_show(card_only=card_only)

    def fav_store_last(self, f, rec):
        from .pricefmt import fmt_div, fmt_price
        if rec.get("state") != "done":
            return
        price = fmt_div(rec["est"]) if rec.get("est") is not None else fmt_price(rec["prices"][0]) \
            if rec.get("prices") else ("-" if not rec.get("total") else "")    # P2: "-" (was "none")
        f["last"] = {"price": price, "total": rec.get("total") or 0, "ts": time.time()}

    def _fav_save_soon(self):
        if getattr(self, "_fav_save_job", None) is None:
            def go():
                self._fav_save_job = None
                self.fav_changed()
            self._fav_save_job = self.root.after(400, go)

    def fav_search(self):
        f = self.favs().get(self.fav_sel) if self.fav_sel else None
        if f is None:
            ids = self._fav_ids()
            f = self.favs().get(ids[0]) if len(ids) == 1 else None
        if f is None:
            return
        if f.get("kind") == "item":
            rec = self.fav_rec(f)
            rec["fav_searched"] = True
            return self.search_press([rec["id"]])
        self.fav_search_link(f)

    @staticmethod
    def fav_status(f):
        """2.105.1 (feedback: a link favorite searched status Any): Seller follows your Seller setting (Settings) unless
        you picked one on this card - a trade link's own status (the site's default) doesn't count."""
        from .trade import STATUS_CHOICES
        q = f.setdefault("query", {})
        st = q.setdefault("status", {"option": "securable"})
        if not f.get("status_own"):
            st["option"] = dict(STATUS_CHOICES).get(SETTINGS.get("status"), "securable")
        return st

    def fav_search_link(self, f):
        if f["id"] in self.fav_busy:
            return
        self.fav_status(f)
        self.fav_busy.add(f["id"])
        league = SETTINGS.get("league") or f.get("league") or "Standard"
        body = {"query": FV.clean_query(f.get("query")), "sort": f.get("sort") or {"price": "asc"}}
        if self.fav_sel == f["id"]:
            self.fav_show()

        def work():
            try:
                from .config import BASE
                from .net import call
                from .trade import collapse_sellers, fetch_rich
                res = call("POST", f"{BASE}/search/poe2/{quote(league)}", json=body)
                ids = (res.get("result") or [])[:10]
                if ids:                                             # (keeps each listing for the cards; 2.113.0:
                    ids = [r["id"] for r in collapse_sellers(fetch_rich(res.get("id"), ids))] or ids   # one per seller)
                from .trade import RAW_LISTINGS
                first = next((((RAW_LISTINGS.get(i) or {}).get("listing") or {}).get("price") for i in ids
                              if (((RAW_LISTINGS.get(i) or {}).get("listing") or {}).get("price"))), None)
                out = {"total": res.get("total", 0), "ids": ids, "qid": res.get("id"), "league": league,
                       "first": (first["amount"], first["currency"]) if first else None}
            except Exception as ex:
                out = {"err": str(ex)}
            self.ui_q.put(("fav_link_done", f["id"], out))
        threading.Thread(target=work, daemon=True).start()

    def ev_fav_link_done(self, fid, out):
        self.fav_busy.discard(fid)
        self.fav_res[fid] = out
        f = self.favs().get(fid)
        if f is not None and not out.get("err"):
            p = out.get("first")
            amt = (int(p[0]) if float(p[0]).is_integer() else p[0]) if p else None
            f["last"] = {"price": f"{amt} {p[1]}" if p else "none", "total": out.get("total", 0), "ts": time.time()}
            self.fav_changed()
        if self.fav_sel == fid:
            self.fav_show()

    def _fav_url(self, f):
        if f.get("kind") == "item":
            rec = self.fav_rec(f, make=False)
            qid = rec.get("qid") if rec else None
            return f"https://www.pathofexile.com/trade2/search/poe2/{quote(SETTINGS['league'])}/{qid}" if qid else None
        # 2.105.1 (feedback: it opened without the mods ticked on the card): the search as the card has it now -
        # the trade site takes it in the link (?q=), so nothing is searched from here
        import json
        self.fav_status(f)
        league = SETTINGS.get("league") or f.get("league") or "Standard"
        body = {"query": FV.clean_query(f.get("query")), "sort": f.get("sort") or {"price": "asc"}}
        return (f"https://www.pathofexile.com/trade2/search/poe2/{quote(league)}?q="
                + quote(json.dumps(body, separators=(",", ":"))))

    def _fav_one(self):
        ids = self._fav_ids()
        return self.favs().get(ids[0]) if len(ids) == 1 else (self.favs().get(self.fav_sel) if self.fav_sel else None)

    def fav_open_trade(self):
        f = self._fav_one()
        if f and f.get("kind") == "item":                   # 2.105.1: changes on the card are searched first
            rec = self.fav_rec(f, make=False)
            if rec is not None and (rec.get("changed") or rec.get("qid")):
                return self.open_rec_trade(rec)
        url = self._fav_url(f) if f else None
        if url:
            webbrowser.open(url)
        elif f:
            self.fav_say("Search it first (Enter) - then it opens on the trade site.")    # (an item not searched yet)

    def fav_regex(self, f):
        """3.3.0 owner: a stash search for this favorite's searched mods, as Farming Strategies makes for its tablets.
        -> text or ''."""
        from . import moneymakers as MM
        from .trade import mod_impact
        if f and f.get("kind") == "link":            # r74: a trade link - its search's stat filters, in words
            return self._fav_link_regex(f)
        if not f or f.get("kind") != "item" or not f.get("item"):
            return ""
        rec = self.fav_rec(f, make=False) or {"item": FV.unpack_item(f["item"]), "opts": f.get("opts") or {}}
        it = rec.get("item") or {}
        lines = [m.get("text") for m in it.get("mods") or [] if m.get("text") and m.get("group") != "pseudo"
                 and m.get("kind") not in ("Total", "Rune") and mod_impact(rec, m) != "ignore"]
        cls = str(it.get("gclass") or it.get("class") or "").lower()
        kind = "waystone" if "waystone" in cls else "tablet" if "tablet" in cls else "relic" if "relic" in cls \
            else "jewel" if "jewel" in cls else "gear"
        try:
            return MM.item_regex([{"kind": kind, "key_mods": lines}]) if lines else ""
        except Exception:
            buglog.caught()
            return ""

    def _fav_link_regex(self, f):
        """A trade-link favorite -> a stash regex. r75 owner (Breach Tablets ANY gave only "fou"): the item kind is the
        one whose mods match the searched lines best (tablet, waystone, relic, jewel, gear - fuzzier last), and each
        stat group keeps its meaning - All of these: every term; At least N: any one of them (a regex can't count);
        None of these: not."""
        from . import regex as R
        from .mods import TEXT2SID
        back = {}
        for text, sid in TEXT2SID.items():
            back.setdefault(sid, text)
        groups = []                                     # [(type, [line])]
        for grp in (f.get("query") or {}).get("stats") or []:
            lines = [back.get(flt.get("id")) for flt in grp.get("filters") or [] if not flt.get("disabled")]
            lines = [t for t in lines if t]
            if lines:
                groups.append((grp.get("type") or "and", lines))
        if not groups:
            return ""
        every = [ln for _t, ls in groups for ln in ls]
        kind = max(R.KINDS, key=lambda k: (sum(1 for ln in every if R.matching_mods(k, ln)), -R.KINDS.index(k)))
        if not any(R.matching_mods(kind, ln) for ln in every):
            return ""

        def ids(lines):
            out = []
            for ln in lines:
                for x in R.matching_mods(kind, ln)[:1]:        # (the closest one: a line is one mod)
                    if x not in out:
                        out.append(x)
            return out
        must = ids([ln for t, ls in groups if t in ("and", "weight") for ln in ls])
        anyof = ids([ln for t, ls in groups if t in ("count", "if") for ln in ls])
        never = ids([ln for t, ls in groups if t == "not" for ln in ls])
        parts = []
        try:
            if must or never:
                parts.append(R.build(kind, [(x, None) for x in must], [(x, None) for x in never], True, {})[0])
            if anyof:
                parts.append(R.build(kind, [(x, None) for x in anyof], [], False, {})[0])
        except Exception:
            buglog.caught()
            return ""
        terms = re.findall(r'"[^"]*"|\S+', " ".join(p for p in parts if p))
        return " ".join(dict.fromkeys(terms))

    def fav_copy_regex(self):
        f = self._fav_one()
        if not f:
            self._say("Pick a favorite first.", 5)
            return self.fav_say("Pick a favorite first.")
        rx = self.fav_regex(f)
        if not rx:
            self._say("No searched mods to make a regex from.", 6)
            return self.fav_say("No searched mods to make a regex from.")
        self.root.clipboard_clear()
        self.root.clipboard_append(rx)
        self.root.update()                            # (Windows keeps the clipboard after the call returns)
        self._say(f"Regex copied: {rx}", 8)
        self.fav_say(f"Regex copied: {rx}")

    def fav_copy_link(self):
        f = self._fav_one()
        url = self._fav_url(f) if f else None
        if not url:
            return self.fav_say("Search it first (Enter) - then its link can be copied.")
        self.ignore_clip(url)
        self.root.clipboard_clear()
        self.root.clipboard_append(url)
        self.fav_say("Copied the trade-site link.", C["green"])

    # ---------------------------------------------------------------- a pasted search's filters
    # owner (round 2): a pasted search's filters as the item card has them - the card's box, its head (the name, what
    # it is in one muted line) and its sections in the card's order and words (names.CARD_SECTIONS): Base and
    # Properties (what it searches for, type, equipment, sockets ...), Requirements, Item Flags, Mods (each stat group
    # with its own line), Trade Filters (price, Seller)
    LINK_SECTIONS = (("props", ("type_filters", "equipment_filters", "weapon_filters", "armour_filters",
                                "socket_filters", "map_filters")),
                     ("req", ("req_filters",)), ("misc", ("misc_filters",)), ("stats", ()), ("trade", ("trade_filters",)))

    def fav_link_card(self, v, f):
        """The search behind a trade link, as the item card: every stat and filter with its switch and Min / Max, in
        the card's sections and order. Changes are kept with the favorite; Search (Enter) runs it again."""
        from . import themes as _th
        from .mods import SIDTEXT
        from .names import CARD_SECTIONS
        from .trade import STATUS_CHOICES
        P2 = C["panel2"]
        bg = P2
        q = f.setdefault("query", {})
        if FV.heal_stats(q) and not f.get("guest"):     # r194 owner: the card shows what Search sends
            self._fav_save_soon()
        card = tk.Frame(v.left, bg=bg, highlightthickness=1, highlightbackground=C["line"], padx=16, pady=12)
        card.pack(fill="x")
        t = _th.ST.theme
        col = (t.c("unique", "#af6025") if t is not None else "#af6025") if q.get("name") else C["text"]
        tk.Label(card, text=f["name"], bg=bg, fg=col, font=(_th.head_font(), 13, "bold"), anchor="w",
                 justify="left", wraplength=400).pack(fill="x")
        typ = q.get("type")
        typ = (typ.get("option") or typ.get("discriminator") or "") if isinstance(typ, dict) else (typ or "")
        what = [x for x in (str(typ) if typ and typ != f["name"] else
                            (FV.link_name(q) if FV.link_name(q) != f["name"] else ""),
                            f"searches {SETTINGS.get('league') or f.get('league') or ''}") if x]
        tk.Label(card, text=" \u00b7 ".join(what), bg=bg, fg=C["muted"], font=("Segoe UI", 9), anchor="w").pack(
            fill="x", pady=(4, 0))
        n = {"heads": 0}

        def section(key, summary=""):
            """The section's heading, as the item card heads it."""
            tk.Label(card, text=CARD_SECTIONS[key] + (f" \u00b7 {summary}" if summary else ""), bg=bg, fg=C["text"],
                     font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(16 if not n["heads"] else 12, 4))
            n["heads"] += 1

        def changed(_e=None):
            self._fav_save_soon()

        def vbox(row, holder, key, width=5):
            val = holder.get(key)
            e = fieldmark.nolinks(
                tk.Entry(row, width=width, bg=C["panel"], fg=C["text"], insertbackground=C["text"], relief="flat",
                         highlightthickness=1, highlightbackground=C["line"], highlightcolor=C["accent"],
                         font=("Segoe UI", 9), justify="center"))
            e.insert(0, "" if val is None else f"{val:g}" if isinstance(val, (int, float)) else str(val))

            def keep(_e=None):
                t = e.get().strip().replace(",", ".")
                if not t:
                    holder.pop(key, None)
                else:
                    try:
                        holder[key] = int(float(t)) if float(t).is_integer() else float(t)
                    except ValueError:
                        return e.config(highlightbackground=C["red"])
                e.config(highlightbackground=C["line"])
                changed()
            e.bind("<KeyRelease>", keep)
            e.bind("<Return>", lambda _e: (keep(), self.fav_search(), "break")[-1])
            return e

        def switch(row, holder, text, fg=C["text"], group=None, stats_group=False):
            var = tk.BooleanVar(value=not holder.get("disabled"))

            def flip():
                if var.get():
                    holder.pop("disabled", None)
                    if group is not None and group[0].get("disabled"):    # 2.105.1 (feedback: ticked legacies
                        group[0].pop("disabled", None)                     # weren't searched - their group was
                        group[1].set(True)                                 # off): a ticked stat turns it on
                else:
                    holder["disabled"] = True
                    if stats_group and FV.heal_stats(q):    # r194 owner: the last group with ticked stats stays on
                        var.set(True)
                changed()
            cb = tk.Checkbutton(row, variable=var, command=flip, bg=bg, activebackground=bg, selectcolor=C["panel"],
                                fg=fg, activeforeground=fg, text=text, anchor="w", justify="left", wraplength=260,
                                font=("Segoe UI", 9), highlightthickness=0, bd=0)
            cb.pack(side="left")            # r194 owner: only the box and its words flip it, not the empty row
            cb.var = var
            return cb

        def filter_rows(grp):
            for key, val in (grp.get("filters") or {}).items():
                if not isinstance(val, dict):
                    continue
                row = tk.Frame(card, bg=bg)
                row.pack(fill="x", pady=1)
                if "option" in val and key != "price":
                    opt = val.get("option")
                    if key == "category":
                        opt = str(opt).split(".")[-1].replace("_", " ").title()
                    switch(row, val, f"{_pretty(key)}: {opt}")
                elif key == "account":                 # (privacy: no seller name on the page)
                    switch(row, val, "One seller only")
                else:
                    switch(row, val, _pretty(key))
                    vbox(row, val, "max").pack(side="right", padx=(4, 0))
                    vbox(row, val, "min").pack(side="right")
                    if key == "price" and val.get("option"):
                        from .pricecheck_page import cur_label
                        tk.Label(row, text=cur_label(val["option"]), bg=bg, fg=C["muted"],
                                 font=("Segoe UI", 9)).pack(side="right", padx=(0, 8))

        groups = {g: grp for g, grp in (q.get("filters") or {}).items() if isinstance(grp, dict) and grp.get("filters")}
        known = {g for _k, gs in self.LINK_SECTIONS for g in gs}
        for key, gnames in self.LINK_SECTIONS:
            if key == "props":
                item_rows = [(k, q.get(k)) for k in ("name", "type", "term") if q.get(k)]
                gs = [g for g in gnames if g in groups] + [g for g in groups if g not in known]   # (and any other)
                if not item_rows and not gs:
                    continue
                section(key)
                for k, val in item_rows:
                    if isinstance(val, dict):
                        val = val.get("option") or val.get("discriminator") or ""
                    row = tk.Frame(card, bg=bg)
                    row.pack(fill="x", pady=1)
                    tk.Label(row, text={"term": "Text"}.get(k, k.capitalize()), bg=bg, fg=C["muted"], width=8,
                             anchor="w", font=("Segoe UI", 9)).pack(side="left")
                    tk.Label(row, text=str(val), bg=bg, fg=C["text"], anchor="w", font=("Segoe UI", 9)).pack(
                        side="left")
                for g in gs:
                    filter_rows(groups[g])
            elif key == "stats":
                shown = [g for g in q.get("stats") or [] if (g.get("filters") or []) or g.get("type") != "and"]
                if not shown:
                    continue
                section(key)
                for gi, g in enumerate(shown):
                    fl = g.get("filters") or []
                    nmin = (g.get("value") or {}).get("min")
                    title = GROUP_TYPES.get(g.get("type"), str(g.get("type") or "").title()).format(
                        n=nmin if nmin is not None else "?")
                    row = tk.Frame(card, bg=bg)
                    row.pack(fill="x", pady=(8 if gi else 0, 1))
                    gcb = switch(row, g, title, C["muted"], stats_group=True)
                    if g.get("type") in ("count", "weight", "weight2"):
                        g.setdefault("value", {})
                        tk.Label(row, text="min", bg=bg, fg=C["muted"], font=("Segoe UI", 9)).pack(side="left")
                        vbox(row, g["value"], "min", 4).pack(side="left", padx=(4, 0))
                    for flt in fl:
                        row = tk.Frame(card, bg=bg)
                        row.pack(fill="x", pady=1, padx=(12, 0))
                        sid = str(flt.get("id") or "")
                        text = SIDTEXT.get(sid) or sid
                        text = text[:1].upper() + text[1:]
                        kind = sid.split(".")[0] if "." in sid else ""
                        if kind and kind not in ("explicit",):     # (the kind in a word first, as the card says it)
                            text = f"{kind.title()} \u00b7 {text}"
                        switch(row, flt, text, group=(g, gcb.var))
                        flt.setdefault("value", {})
                        if isinstance(flt["value"], dict) and "option" not in flt["value"]:
                            vbox(row, flt["value"], "max").pack(side="right", padx=(4, 0))
                            vbox(row, flt["value"], "min").pack(side="right")
                        elif isinstance(flt["value"], dict):
                            tk.Label(row, text=str(flt["value"].get("option")), bg=bg, fg=C["muted"],
                                     font=("Segoe UI", 9)).pack(side="right")
            elif key == "trade":
                section(key)
                for g in gnames:
                    if g in groups:
                        filter_rows(groups[g])
                row = tk.Frame(card, bg=bg)
                row.pack(fill="x", pady=(4, 0))
                tk.Label(row, text="Seller", bg=bg, fg=C["muted"], font=("Segoe UI", 9), width=8, anchor="w").pack(
                    side="left")
                st = self.fav_status(f)
                names = [nm for nm, _v in STATUS_CHOICES]
                var = tk.StringVar(value=next((nm for nm, val in STATUS_CHOICES if val == st.get("option")), names[0]))
                cb = dropdown(row, var, names, width=20,
                              on_pick=lambda _v: (st.__setitem__("option", dict(STATUS_CHOICES)[var.get()]),
                                                  f.__setitem__("status_own", True), changed()))
                cb.pack(side="left", fill="x", expand=True)
            else:
                gs = [g for g in gnames if g in groups]
                if gs:
                    section(key)
                    for g in gs:
                        filter_rows(groups[g])
        btns = tk.Frame(v.left, bg=P2)
        btns.pack(fill="x", pady=(8, 0))
        go = ttk.Button(btns, text="Search", command=self.fav_search)      # (the one orange is the toolbar's)
        go.pack(side="left", fill="x", expand=True)
        self.search_line_add(go, v.left, P2, 0, lambda: f, lambda _f: "Search", after=btns,       # r194: gray while
                             busy_fn=lambda ff: ff["id"] in self.fav_busy)                         # it searches
        ob = trade_icon(ttk.Button(btns, text="Trade Site", command=self.fav_open_trade))   # P2: under the card
        ob.pack(side="left", padx=(8, 0))
        ttk.Button(btns, text="Copy regex", style="Quiet.TButton", command=self.fav_copy_regex).pack(   # 3.3.0 owner
            side="left", padx=(8, 0))
        v.open_btn = ob
        v.lcanvas.yview_moveto(0)
