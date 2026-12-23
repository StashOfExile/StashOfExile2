"""Game Search's browser-style tabs and its one patch row. Roadmap i0498, n20261209z2, n20261207e.

Tabs: + opens a new one, × closes one, a click shows one. Each tab has its own search box, category and results, in a
frame built the first time it is shown and then only shown or hidden. The shown tab's parts are the page's gs_*
attributes, so every Game Search method works on the shown tab; a switch puts them away and takes the other tab's out.
The open tabs, their searches and categories are kept in settings "gs_tabs".

The patch row: the patch every tab shows, a Compare switch, and the patch to compare it with. Settings "gs_compare"
keeps [the patch compared with, the patch shown] and "gs_side_by_side" the switch, as before the tabs. "gs_newest" is
the newest patch then: a pick of it follows new game data (gamesnap.saved_pick)."""
import tkinter as tk
from tkinter import ttk

from .. import buglog
from ..config import SETTINGS, save_json
from ..style import C
from .gs_notes import GameSearchNotes

TAB_ATTRS = ("gs_active", "gs_shown", "gs_job", "gs_last", "gs_q", "gs_entry", "gs_side", "gs_scroll", "gs_chips",
             "gs_summary", "gs_head", "gs_text", "gs_sb", "gs_cards", "gs_save_job", "gs_open", "_gs_chip_rows",
             "gs_tree", "gs_title", "gs_title_sub", "gs_title_row")
TITLE_CHARS = 22


def one_line(text):
    """A game line the data wraps with a newline, as one line: a newline inside a column row drew over the next words."""
    return " ".join(str(text or "").split())
SAME_VERSION = "! Pick two different versions to compare."      # owner words, d63
NO_DATA = "No game data for it at {patch}."                     # r221: words for the owner's OK


def tab_title(q, empty):
    """A tab is named by its search; a tab with nothing typed by the page's name."""
    q = " ".join(str(q or "").split())
    if not q:
        return empty
    return q if len(q) <= TITLE_CHARS else q[:TITLE_CHARS - 1] + "…"


def saved_tabs(cfg):
    """settings "gs_tabs" -> ([{"id", "q", "cat"}], current id). At least one tab."""
    cfg = cfg if isinstance(cfg, dict) else {}
    tabs = [{"id": str(t.get("id")), "q": str(t.get("q") or ""), "cat": t.get("cat") or None}
            for t in cfg.get("tabs") or [] if isinstance(t, dict) and t.get("id")]
    tabs = list({t["id"]: t for t in tabs}.values()) or [{"id": "t1", "q": "", "cat": None}]
    cur = cfg.get("current")
    return tabs, cur if cur in [t["id"] for t in tabs] else tabs[0]["id"]


class GameSearchTabs(GameSearchNotes):
    """Mixed into SearchPage."""
    SAME_VERSION = SAME_VERSION

    # ---------------------------------------------------------------- building
    def _gs_tabs_build(self, body):
        from ..names import PAGES
        from ..ui.tabstrip import TabStrip
        self.gs_page_name = PAGES.get("search", "Game Search")
        tabs, cur = saved_tabs(SETTINGS.get("gs_tabs"))
        self.gs_tabs = {t["id"]: dict(t, attrs=None, frame=None, dirty=False) for t in tabs}
        self.gs_order = [t["id"] for t in tabs]
        self.gs_tab_cur = None
        self.gs_pv_cache = {}
        self.gs_strip = TabStrip(body, items=self._gs_tab_items, current=lambda: self.gs_tab_cur,
                                 on_pick=self.gs_tab_pick, on_close=self.gs_tab_close, on_add=self.gs_tab_new,
                                 add_tip="New search tab", last_closable=self._gs_last_has_search)
        self.gs_strip.pack(fill="x")
        prow = tk.Frame(body, bg=C["panel"], padx=16)
        prow.pack(fill="x", pady=(8, 0))
        self._gs_patch_bar(prow)
        self.gs_host = tk.Frame(body, bg=C["panel"])
        self.gs_host.pack(fill="both", expand=True)

        def art_done(_done):
            for t in self.gs_tabs.values():
                cl = (t["attrs"] or {}).get("gs_cards") if t["id"] != self.gs_tab_cur else getattr(self, "gs_cards", None)
                try:
                    if cl is not None and cl.winfo_exists():
                        cl.refresh_art()
                except tk.TclError:
                    pass
        self._art_hooks = getattr(self, "_art_hooks", []) + [art_done]
        self.gs_tab_pick(cur, save=False)

    def _gs_tab_keys(self, entry):
        """Ctrl+T opens a new tab, Ctrl+Tab shows the next one."""
        entry.bind("<Control-t>", lambda e: (self.gs_tab_new(), "break")[1])
        entry.bind("<Control-Tab>", lambda e: (self.gs_tab_step(1), "break")[1])

    def _gs_tab_items(self):
        out = []
        for tid in self.gs_order:
            t = self.gs_tabs[tid]
            if tid == self.gs_tab_cur and getattr(self, "gs_q", None) is not None:
                q = self.gs_q.get()
            elif t["attrs"]:
                q = t["attrs"]["gs_q"].get()
            else:
                q = t["q"]
            out.append((tid, tab_title(q, self.gs_page_name)))
        return out

    # ---------------------------------------------------------------- switching
    def _gs_flush(self):
        """The shown tab's waiting search and save run now, so they never land on the next tab."""
        if getattr(self, "gs_job", None):
            self.root.after_cancel(self.gs_job)
            self._gs_go()
        if getattr(self, "gs_save_job", None):
            self.root.after_cancel(self.gs_save_job)
            self._gs_saved()

    def gs_tab_pick(self, tid, save=True):
        if tid not in self.gs_tabs or tid == self.gs_tab_cur:
            return
        old = self.gs_tabs.get(self.gs_tab_cur)
        if old is not None:
            self._gs_flush()
            old["attrs"] = {a: getattr(self, a, None) for a in TAB_ATTRS}
        t = self.gs_tabs[tid]
        self.gs_tab_cur = tid
        if t["attrs"] is None:                             # built the first time it is shown, then kept
            t["frame"] = self._gs_tab_build(self.gs_host)
            t["attrs"] = {}
            self.gs_active = t["cat"]
            if t["q"]:
                self.gs_q.set(t["q"])
                if self.gs_job:
                    self.root.after_cancel(self.gs_job)
                    self.gs_job = None
            self.gs_render()
            t["dirty"] = False
        else:
            for a in TAB_ATTRS:
                setattr(self, a, t["attrs"][a])
        if old is not None and old["frame"] is not None:
            old["frame"].pack_forget()
        t["frame"].pack(fill="both", expand=True)
        if t["dirty"]:                                     # the patch changed while it was hidden
            t["dirty"] = False
            self.gs_render(keep_scroll=True)
        self.gs_strip.paint()
        if save:
            self._gs_tabs_save()
            try:
                self.gs_entry.focus_set()
            except tk.TclError:
                pass

    def gs_tab_new(self):
        n = 1 + max([int(i[1:]) for i in self.gs_order if i[1:].isdigit()] + [0])
        tid = f"t{n}"
        self.gs_tabs[tid] = {"id": tid, "q": "", "cat": None, "attrs": None, "frame": None, "dirty": False}
        self.gs_order.append(tid)
        self.gs_tab_pick(tid)

    def gs_tab_step(self, step):
        i = self.gs_order.index(self.gs_tab_cur)
        self.gs_tab_pick(self.gs_order[(i + step) % len(self.gs_order)])

    def _gs_last_has_search(self):
        """Owner, 12 Dec 2026: the only tab shows its x while it holds a search or a picked category."""
        q = getattr(self, "gs_q", None)
        return bool((q is not None and q.get().strip()) or getattr(self, "gs_active", None))

    def gs_tab_close(self, tid):
        if tid not in self.gs_tabs:
            return
        if len(self.gs_order) < 2:                         # the last tab: x takes it back to the start
            self.gs_clear()
            self._gs_tabs_save()
            return
        if tid == self.gs_tab_cur:
            i = self.gs_order.index(tid)
            self.gs_tab_pick(self.gs_order[i + 1] if i + 1 < len(self.gs_order) else self.gs_order[i - 1], save=False)
        t = self.gs_tabs.pop(tid)
        self.gs_order.remove(tid)
        for job in ((t["attrs"] or {}).get("gs_job"), (t["attrs"] or {}).get("gs_save_job")):
            if job:
                self.root.after_cancel(job)
        if t["frame"] is not None:
            t["frame"].destroy()
        self.gs_strip.paint()
        self._gs_tabs_save()

    # ---------------------------------------------------------------- typing and saving
    def _gs_typed(self):
        self._gs_later()
        strip = getattr(self, "gs_strip", None)
        if strip is not None:
            strip.paint()

    def _gs_saved(self):
        self.gs_save_job = None
        self.gs_recent_add()
        self._gs_tabs_save()

    def _gs_tabs_save(self):
        tabs = []
        for tid in getattr(self, "gs_order", []):
            t = self.gs_tabs[tid]
            if tid == self.gs_tab_cur:
                q, cat = self.gs_q.get(), self.gs_active
            elif t["attrs"]:
                q, cat = t["attrs"]["gs_q"].get(), t["attrs"]["gs_active"]
            else:
                q, cat = t["q"], t["cat"]
            tabs.append({"id": tid, "q": q, "cat": cat})
        new = {"tabs": tabs, "current": self.gs_tab_cur}
        strip = getattr(self, "gs_strip", None)
        if strip is not None:
            strip.paint()                                  # a picked category shows the last tab's x
        if SETTINGS.get("gs_tabs") != new:
            SETTINGS["gs_tabs"] = new
            save_json("settings.json", SETTINGS)

    # ---------------------------------------------------------------- the patch row
    def _gs_patch_bar(self, row):
        """Data: <the patch every tab shows>   [ ] Compare   vs <the other patch>"""
        from .. import gamesnap
        from ..ui.dropdown import dropdown
        P1 = C["panel"]
        self.gs_patches = gamesnap.patch_list()
        self.gs_vlabels = {gamesnap.label(v): v for v in self.gs_patches}
        if not self.gs_patches:
            return
        a, b, on = self.gs_patch_state()
        names = list(self.gs_vlabels)
        tk.Label(row, text="Data:", bg=P1, fg=C["muted"], font=("Segoe UI", 9)).pack(side="left", padx=(0, 8))
        self.gs_cmp = [tk.StringVar(value=gamesnap.label(a)), tk.StringVar(value=gamesnap.label(b))]
        self.gs_patch_box = dropdown(row, self.gs_cmp[0], names, on_pick=lambda _v: self.gs_patch_pick())
        self.gs_patch_box.pack(side="left")
        if len(self.gs_patches) < 2:
            return
        self.gs_sbs = tk.BooleanVar(value=on)
        ttk.Checkbutton(row, text="Compare", variable=self.gs_sbs, command=self.gs_patch_pick,
                        style="Bar.TCheckbutton").pack(side="left", padx=(16, 0))
        self.gs_vs = tk.Label(row, text="vs", bg=P1, fg=C["muted"], font=("Segoe UI", 9))
        self.gs_vs_box = dropdown(row, self.gs_cmp[1], names, on_pick=lambda _v: self.gs_patch_pick())
        self.gs_cmp_note = tk.Label(row.master, text="", bg=P1, fg=C["accent"], font=("Segoe UI", 9), anchor="w")
        self.gs_patch_row = row                            # the note goes on a line under it, for room in the Drawer
        self.gs_cmp_boxes = (self.gs_patch_box, self.gs_vs_box)
        self._gs_view_row(row.master, row)
        self._gs_vs_show()

    def gs_patch_state(self):
        """-> (the patch shown, the patch compared with, Compare on)."""
        pl = getattr(self, "gs_patches", None) or []
        if not pl:
            return None, None, False
        from .. import gamesnap
        got = gamesnap.saved_pick()
        got = list(got) + [None, None] if isinstance(got, list) else [None, None]
        a = got[1] if got[1] in pl else pl[0]
        b = got[0] if got[0] in pl else (pl[1] if len(pl) > 1 and a == pl[0] else pl[0])
        return a, b, bool(SETTINGS.get("gs_side_by_side", False)) and len(pl) > 1

    def _gs_vs_show(self):
        """The second patch and its note show only while Compare is on: shown or hidden, never built again."""
        if getattr(self, "gs_sbs", None) is None:
            return
        on = bool(self.gs_sbs.get())
        self._gs_view_show(on)
        same = on and self.gs_cmp[0].get() == self.gs_cmp[1].get()
        self.gs_cmp_note.config(text=SAME_VERSION if same else "")
        for w, pad in ((self.gs_vs, (8, 8)), (self.gs_vs_box, 0)):
            if on and not w.winfo_manager():
                w.pack(side="left", padx=pad)
            elif not on and w.winfo_manager():
                w.pack_forget()
        note = self.gs_cmp_note
        if same and not note.winfo_manager():
            note.pack(after=self.gs_patch_row, fill="x", padx=16, pady=(4, 0))
        elif not same and note.winfo_manager():
            note.pack_forget()

    def gs_patch_pick(self):
        """A new patch, a second patch or the switch: every tab follows; the shown one now, the others when shown."""
        from .. import gamesearch, gamesnap
        a = self.gs_vlabels.get(self.gs_cmp[0].get())
        b = self.gs_vlabels.get(self.gs_cmp[1].get())
        on = bool(self.gs_sbs.get()) if getattr(self, "gs_sbs", None) is not None else False
        self._gs_vs_show()
        new = [b, a]
        if new == gamesnap.saved_pick() and on == bool(SETTINGS.get("gs_side_by_side", False)):
            return
        snaps = gamesnap.versions()
        moved = gamesnap.pick_pair(snaps, gamesnap.saved_pick(snaps)) != gamesnap.pick_pair(snaps, new)
        SETTINGS["gs_compare"], SETTINGS["gs_side_by_side"] = new, on
        SETTINGS["gs_newest"] = snaps[-1] if snaps else None
        save_json("settings.json", SETTINGS)
        self.gs_pv_cache = {}
        if moved:                                          # the Changed in rows are for the two snapshots picked
            gamesearch.forget()
            d = gamesearch.load()
            if self.gs_active and not self._gs_has_node(d):
                self.gs_active = next((g for g in d.get("order", ()) if str(g).startswith("Changed in")), None)
        for tid, t in self.gs_tabs.items():
            if tid != self.gs_tab_cur:
                t["dirty"] = True
        self.gs_render(keep_scroll=True)

    def _gs_patchview(self, row):
        """CardList asks per card: None, its lines at the patch shown, or Compare's rows."""
        a, b, on = self.gs_patch_state()
        if not a:
            return None
        if on:
            self.gs_mods_wanted()
        key = (row.get("n"), row.get("g"), a, b, on)
        if key not in self.gs_pv_cache:
            try:
                self.gs_pv_cache[key] = self._gs_pv_make(row, a, b, on)
            except Exception:
                buglog.caught()
                self.gs_pv_cache[key] = None
        return self.gs_pv_cache[key]

    def gs_mods_wanted(self):
        """A95: Compare's newest patch reads each unique's mods from poe.ninja's unique lists, through our server:
        fetched in the background the first time Compare is on, again when over an hour old."""
        import threading
        import time
        lg = self.gs_league()
        if not lg or getattr(self, "gs_mods_busy", False) or (
                lg == getattr(self, "gs_mods_league", None) and time.time() - getattr(self, "gs_mods_ts", 0) < 3600):
            return
        self.gs_mods_busy, self.gs_mods_league, self.gs_mods_ts = True, lg, time.time()

        def work():
            from ..wealth import WPRICES, NINJA_ITEM_TYPES
            try:
                WPRICES.ensure_types(lg, tuple(NINJA_ITEM_TYPES))
            except Exception:
                buglog.caught()
            self.ui_q.put(("search_mods",))
        threading.Thread(target=work, daemon=True).start()

    def ev_search_mods(self):
        self.gs_mods_busy = False
        self.gs_pv_cache = {}
        if getattr(self, "gs_text", None) is not None and self.gs_text.winfo_exists():
            self.gs_render(keep_scroll=True)

    def _gs_pv_make(self, row, a, b, on):
        from .. import gamesnap
        from ..core import gs_merge, patchdiff
        if on and a != b:
            old, new = sorted((a, b), key=gamesnap._vkey)   # r202 owner: the older patch on the left, everywhere
            at = dict(row, of=gs_merge.home_group(row))     # a Changed in row: the group it came from
            lo, ln = gamesnap.lines_at(at, old), gamesnap.lines_at(at, new)
            if lo is not None and ln is not None:
                return {"heads": (gamesnap.label(old), gamesnap.label(new)),
                        "rows": patchdiff.view_rows([one_line(x) for x in lo], [one_line(x) for x in ln],
                                                    a_newer=False)}
            if row.get("chg") is not None and tuple(row.get("vs") or ()) == (old, new):
                return self._gs_pv_change(row)              # a removed thing: its two snapshots are the pair picked
            return self._gs_pv_none(row, old if lo is None else new)
        if a != self.gs_patches[0]:
            la = gamesnap.lines_at(row, a)
            return {"lines": la} if la else None           # a passive not on that patch's tree: its card as it is
        return None

    @staticmethod
    def _gs_pv_change(row):
        lo, ln = row.get("labels") or ("", "")
        word = {"changed": "changed", "new": "added", "removed": "removed"}
        rows = [(word[k], one_line(was) if k != "new" else "", one_line(now)) for k, now, was in row["chg"]]
        return {"heads": (lo, ln), "rows": rows} if rows else None

    @staticmethod
    def _gs_pv_none(row, patch):
        """r221 owner: Compare never falls back to another patch. A unique or gem with no data at a picked patch
        says so on its card; other rows have nothing to compare."""
        from .. import gamesnap
        from ..core import gs_merge
        if gs_merge.home_group(row) not in ("Unique Items",) + gamesnap.GEM_GROUPS + gamesnap.PASSIVE_GROUPS:
            return None
        return {"note": NO_DATA.format(patch=gamesnap.label(patch))}
