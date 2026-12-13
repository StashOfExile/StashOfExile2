"""Farming Strategies › New strat (3.0.6, the approved mockup v2 - it replaces the Add my own form: the old form was
hard to
understand). One page, drawn on a canvas in the Farming Strategies page like an opened strat (stratview.StratCanvas),
in five numbered parts:

  1 What you farm      name, activity (Mapping / Bossing), mechanics (tablet tiles, several: the first is MAIN, the
                       rest ALSO), map type (City adds a tablet slot), map content, bosses, effort, budget, play style
  2 In your map device the waystone and up to 4 tablets as slots: hover one in game, Ctrl+Alt+C - it lands in the next
                       slot; the picked one's mods are toggles; Made for you: a stash regex for the ticked mods, Copy
                       regex and a Trade Site search. A 4th tablet ticks City (only Cities have a 4th slot)
  3 Atlas master       one master a strat (three tabs), up to 4 of its 12 choices in the game's 3 × 4 grid
  4 How it goes        numbered steps (a new one appears when the last is filled), loot to sell as chips
  5 Notes              tips, risks, the source - optional
A side panel shows how it shows in Find, Cost per map (worked out from the copies at today's prices - a sum, one
hover from how) and the parts. Cancel (ghost) and Save strat (the one orange button, grayed until it's ready -
"Needs: ..." says what's missing). An older strat's other fields (requirements, other setup, its stash search ...) are
kept as they are; the opened strat shows them under From the author.

GGG policy: the copies come only through the app's one clipboard read per copy key press (clipread -> clip_read_once
-> mm_new_take_clip, while this page shows). Nothing here reads the clipboard or the screen, and no timer reads."""
import re
import time
import tkinter as tk
import webbrowser

from . import buglog
from . import moneymakers as MM
from .core import atlastrees as AT
from .core import linkscan as LS
from .core import sourcelinks as SL
from .core import stratparts as SP
from . import themes as TH
from .config import SETTINGS
from .style import C
from .stratview import R, _rr_points

TAB_STRATS = MM.TAB_STRATS
from .listkit import _menu as menu_theme   # 3.3.0 owner: one menu look across the app
from .ui import fieldmark

PLAY = MM.TAG_GROUPS["Play style"]
ALSO = MM.TAG_GROUPS["Also uses"]                 # the mechanics: the first picked is the main one, the rest Also uses
MECH_ORDER = ("Abyss", "Breach", "Delirium", "Expedition", "Overseer", "Ritual", "Temple",       # 3.3.0 owner: the
              "Essence", "Rogue Exiles", "Shrines", "Strongbox")      # main ones A-Z, then the rest A-Z (1.0's joins the first)              # (the mockup's order: the tablets first)
MAP_TYPES = MM.TAG_GROUPS["Map type"]
BOSS_TAGS = tuple(tag for _w, tag in MM.BOSS_CHIPS)
F9, F10, FB = ("Segoe UI", 9), ("Segoe UI", 10), ("Segoe UI", 8, "bold")  # token-ok (canvas)
URL = re.compile(r"https?://\S+")
ROWS = (("p1", "Prefix 1"), ("p2", "Prefix 2"), ("s1", "Suffix 1"), ("s2", "Suffix 2"))
ROWS = dict(ROWS)
ANY = "Any"            # 3.0.6 (owner): a tablet row that can be any mod - it doesn't go in the search
PICKER_BUSY = "Finish or cancel the picker first"
HAND_W = 650                                             # the by-hand pickers' width at most


def _map_content():
    g = MM.content_groups()
    return tuple(sorted(g.get("Map content") or MM.CONTENT["Map content"], key=str.lower))   # (r72: A to Z)


class StratNewPage:
    """Mixed into the Farming Strategies page (MoneyMakersPage)."""

    # ------------------------------------------------------------------ open / close
    def mm_new_open(self, s=None, suggest=False):
        """New strat (s None), or one of yours to edit (s), or someone else's Community strat to suggest an edit to
        (suggest=True): the same page, filled in."""
        ask = None
        if s is None and not suggest:                    # 3.4.6: a crash or power cut left a draft: r184 owner, ask
            ask = self.mm_new_draft_load()
        s = dict(s or {})
        s.pop("origin", None)
        draft = bool(s.pop("_draft", False))
        new = draft or not s.get("name")
        tags = list(s.get("tags") or [])
        items = s.get("items") or []
        cards = [c for c in (MM.item_card(it) for it in items if it.get("kind") == "tablet") if c]
        way = next((c for c in (MM.item_card(it) for it in items if it.get("kind") == "waystone") if c), None)
        own = MM.league_base(SETTINGS.get("league")) if new else ""
        typ = s.get("type") if MM.is_farming(s) else None
        mechs = ([typ] if typ in ALSO else []) + [t for t in tags if t in ALSO and t != typ]
        content = _map_content()
        handled = set(MM.BUDGETS) | set(PLAY) | set(ALSO) | set(MAP_TYPES) | set(BOSS_TAGS) | set(content)
        self.mm_nd = d = {
            "base": s, "new": new, "suggest": bool(suggest), "post": s.get("_post"),
            "cat": s.get("category") if s.get("category") in MM.TAXONOMY else "Mapping",
            "mechs": mechs, "typ_keep": typ if typ and typ not in ALSO else None,
            "bosses": [t for t in tags if t in BOSS_TAGS], "maptype": [t for t in tags if t in MAP_TYPES],
            "content": [t for t in tags if t in content], "city_auto": False,
            "keep_tags": [t for t in tags if t not in handled],
            "effort": "Easy" if new and not draft else MM.effort_of(s), "effort0": None if new else MM.effort_of(s),
            "budget": MM.budget_of(s), "play": [t for t in tags if t in PLAY],
            "cards": cards[:MM.TABLETS_MAX], "way": way, "sel": None,
            "others": [it for it in items if it.get("kind") not in ("tablet", "waystone")],
            "masters": {k: list(v) for k, v in (s.get("masters") or {}).items() if v},
            "mtab": MM.master_of(s.get("masters"))[0] or next(iter(MM.MASTERS)),
            # 3.0.6 (owner): some strats need no atlas master - a saved strat with none picked had said so
            "no_master": bool(not new and s.get("name") and not any((s.get("masters") or {}).values())),
            "trees": {k: list(v) for k, v in (s.get("atlas_trees") or {}).items() if v}, "ttab": None,
            "genesis": [str(i) for i in s.get("genesis_tree") or []],
            "loot": list(s.get("loot") or []),
            # r191 owner: the author's own Cost per run and Profit Per Hour, each a price box's holder
            "cost_run": {"est": s["est_cost"]} if isinstance(s.get("est_cost"), dict) else {},
            "profit_hr": {"est": s["est_profit"]} if isinstance(s.get("est_profit"), dict) else {},
            "league": s.get("league") or own, "msg": None,
            "gen": 0, "job": None,
        }
        if len(cards) > MM.TABLETS_MAX:                     # (an older strat with more: kept as they were)
            d["others"] += [it for it in items if it.get("kind") == "tablet"][MM.TABLETS_MAX:]
        self._mm_new_widgets(s)
        self.mm_new_on = True
        if ask:
            self.mm_new_draft_ask(ask)
        self._mm_frames()
        cv = self.mm_new_cv
        cv.yview_moveto(0)
        cv.later(10)
        self._mm_draft_last = None
        self._mm_draft_mine = draft                       # the kept draft is this page's now: Cancel or Save end it
        self.mm_new_draft_tick()
        return d

    # ---- 3.4.6 owner, 20 Nov: a new strat is kept on this PC as you go, so a crash or power cut loses nothing
    DRAFT_FILE = "strat_draft.json"
    DRAFT_EVERY_MS = 5000

    def mm_new_draft_load(self):
        """The strat New strat was holding when the app last stopped, marked as a draft - or None."""
        from .config import load_json
        try:
            d = load_json(self.DRAFT_FILE, {})
        except Exception:
            buglog.caught()
            return None
        if not isinstance(d, dict) or not MM.draft_worth(d):
            return None
        return dict({k: v for k, v in d.items() if k not in ("id", "author")}, _draft=True)

    DRAFT_ASK = "Continue where you left off?"

    def mm_new_draft_ask(self, draft):
        """New strat opened empty while a draft is kept: ask once. Continue fills the page with the draft; Start over
        lets it go. No answer keeps it for next time."""
        def go_on():
            if getattr(self, "mm_new_on", False) and (getattr(self, "mm_nd", None) or {}).get("new"):
                self.mm_new_open(dict(draft))

        def start_over():
            from .config import save_json
            self._mm_draft_last = None
            save_json(self.DRAFT_FILE, {})
        try:
            from .ui.askbox import ask                     # r188 owner: in the middle of the window, not the corner
            self._mm_draft_box = ask(self.root, self.DRAFT_ASK, [("Continue", go_on), ("Start over", start_over)])
        except Exception:
            buglog.caught()

    def mm_new_draft_save(self):
        """Write the new strat as the page shows it now, when it changed. Only a new strat of yours: an edit and a
        suggestion keep their saved copy."""
        from .config import save_json
        d = getattr(self, "mm_nd", None)
        if not d or not getattr(self, "mm_new_on", False) or not d.get("new") or d.get("suggest") or d.get("post"):
            return False
        try:
            s = self.mm_new_build()
        except Exception:
            buglog.caught()
            return False
        if s == self._mm_draft_last or not MM.draft_worth(s):
            return False
        self._mm_draft_last = s
        self._mm_draft_mine = True
        save_json(self.DRAFT_FILE, s)
        return True

    def mm_new_draft_tick(self):
        job = getattr(self, "_mm_draft_job", None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except (tk.TclError, ValueError):
                pass
        self._mm_draft_job = None
        if not getattr(self, "mm_new_on", False):
            return
        self.mm_new_draft_save()
        try:
            self._mm_draft_job = self.root.after(self.DRAFT_EVERY_MS, self.mm_new_draft_tick)
        except tk.TclError:
            pass

    def mm_new_draft_clear(self):
        from .config import save_json
        d = getattr(self, "mm_nd", None) or {}
        if d.get("new") and not d.get("suggest") and not d.get("post") and getattr(self, "_mm_draft_mine", False):
            self._mm_draft_last = None                    # (a draft left unanswered on the ask stays for next time)
            self._mm_draft_mine = False
            save_json(self.DRAFT_FILE, {})

    def mm_new_close(self):
        """Cancel (or after Save): back to where you were - Find, or the opened strat."""
        self.mm_new_draft_clear()
        box = getattr(self, "_mm_draft_box", None)       # the ask is about this page: it closes with it
        if box is not None:
            try:
                box.destroy()
            except tk.TclError:
                pass
            self._mm_draft_box = None
        d = getattr(self, "mm_nd", None) or {}
        if d.get("job"):
            try:
                self.root.after_cancel(d["job"])
            except (tk.TclError, ValueError):
                pass
        self.mm_new_on = False
        self.mm_new_draft_tick()                          # (stops the saving)
        self._mm_frames()

    def _mm_frames(self):
        """Exactly one of Find, an opened strat and New strat shows."""
        new, det = getattr(self, "mm_new_on", False), getattr(self, "mm_detail_on", False)
        want = self.mm_new_f if new else self.mm_open_f if det else self.mm_find_f
        for f in (self.mm_find_f, self.mm_open_f, self.mm_new_f):
            if f is not want and f.winfo_manager():
                f.pack_forget()
        if not want.winfo_manager():
            want.pack(fill="both", expand=True)
        for cv in (self.mm_find_cv, self.mm_detail_cv, self.mm_new_cv):
            cv.later(10)
        sh = getattr(self, "shell", None)                   # 3.3.0 owner: the open strat is a row in the sidebar
        if sh is not None and hasattr(sh, "set_open_item"):
            s = self.mm_current() if det and not new else None
            sh.set_open_item("money", str(s.get("name") or "")[:24] or None if s else None, under=TAB_STRATS)

    # ------------------------------------------------------------------ the typed fields (real entries on the canvas)
    def _mm_new_entry(self, value="", hint="", lines=0, right=False, link_field=None, choices=None):
        """A field drawn on the page: an Entry (right: a number, right-aligned), or (lines) a Text that grows with its
        lines; hint shows while empty. link_field: a URL field's name for the link checker; else it takes no links.
        choices: a typeable dropdown over them that takes free text too, never a link."""
        cv = self.mm_new_cv
        kw = dict(bg=C["odd"], fg=C["text"], insertbackground=C["text"], relief="flat", highlightthickness=1,
                  highlightbackground=C["line"], highlightcolor=C["accent"], font=F10)
        if lines:
            w = fieldmark.field(tk.Text(cv, height=1, wrap="word", padx=8, pady=8, undo=True, bd=0, **kw), link_field)
            w.insert("1.0", value)
            w.bind("<<Modified>>", lambda e: (w.edit_modified(False), self._mm_new_typed()))
            w.edit_modified(False)

            def empty():
                return not w.get("1.0", "end-1c")
        elif choices is not None:
            from .ui.dropdown import dropdown
            var = tk.StringVar(value=value)
            w = dropdown(cv, var, choices, free=True, font=F10)
            w.var = var
            var.trace_add("write", lambda *_a: self._mm_new_typed())

            def empty():
                return not var.get()
        else:
            var = tk.StringVar(value=value)
            w = fieldmark.field(tk.Entry(cv, textvariable=var, bd=7, justify="right" if right else "left", **kw),
                                link_field)   # (bd: its padding)
            w.var = var
            var.trace_add("write", lambda *_a: self._mm_new_typed())

            def empty():
                return not var.get()
        if hint:
            ph = tk.Label(cv, text=hint, bg=C["odd"], fg=C["muted"], font=F10)
            ph.bind("<Button-1>", lambda e: w.focus_set())

            def show(*_a):
                try:
                    if not empty() or self.root.focus_get() is w:
                        ph.place_forget()
                    else:
                        if right:
                            ph.place(in_=w, relx=1.0, x=-8, rely=0.5, anchor="e")
                        else:
                            ph.place(in_=w, x=7 if not lines else 8, rely=0.5, anchor="w")
                except (tk.TclError, KeyError):
                    pass
            for ev in ("<FocusIn>", "<FocusOut>", "<Map>", "<KeyRelease>"):
                w.bind(ev, show, add="+")
            w.hint = ph
        return w

    def _mm_new_widgets(self, s):
        cv = self.mm_new_cv
        for w in list(cv.winfo_children()):
            w.destroy()
        nw = self.mm_nw = {"name": self._mm_new_entry(s.get("name", ""), "for example Delirium into Simulacrums")}
        nw["steps"] = [self._mm_new_entry(x) for x in s.get("steps") or []]
        nw["steps"].append(self._mm_new_entry("", "Next step…"))
        from .ui.dropdown import dropdown                 # r184 owner: League as a dropdown, as everywhere else
        lg = self.mm_new_leagues()
        nw["league_var"] = tk.StringVar(value=(getattr(self, "mm_nd", None) or {}).get("league") or (lg[0] if lg else ""))
        nw["league"] = dropdown(cv, nw["league_var"], lg, on_pick=lambda v: self.mm_new_pick("league", v), width=24)
        nw["loot"] = self._mm_new_entry("", "Add an item…", choices=self.mm_new_loot_names())
        nw["loot"].bind("<<ComboboxSelected>>", lambda e: self.mm_new_loot_add(), add="+")
        nw["loot"].bind("<Return>", lambda e: self.mm_new_loot_add())
        nw["loot"].bind("<FocusOut>", lambda e: self.mm_new_loot_add(), add="+")
        src = (s.get("sources") or [{}])[0]
        stext = " ".join(x for x in (src.get("url", ""), src.get("title", "") if src.get("title") != src.get("url")
                                     else "") if x)
        nw["tips"] = self._mm_new_entry("\n".join(s.get("tips") or []), "One per line", lines=1)
        nw["risks"] = self._mm_new_entry("\n".join(s.get("risks") or []), "What can go wrong", lines=1)
        nw["source"] = self._mm_new_entry(stext, "Link to the guide or video, and its author",
                                          link_field="source")
        nw["hand_q"] = self._mm_new_entry("", "Search…")                           # the by-hand pickers
        nw["hand_rows"] = {r: self._mm_new_entry("", "min", right=True) for r in ROWS}
        nw["hand_rows_max"] = {r: self._mm_new_entry("", "max", right=True) for r in ROWS}
        nw["hand_props"] = {name: self._mm_new_entry("", "min", right=True) for name in MM.hand_props()}
        nw["hand_props_max"] = {name: self._mm_new_entry("", "max", right=True) for name in MM.hand_props()}

    def _mm_new_typed(self):
        """A key typed in a field: a new empty step when the last is filled; the side panel and Needs follow."""
        nw = getattr(self, "mm_nw", None)
        if not nw:
            return
        steps = nw["steps"]
        if steps and steps[-1].var.get().strip():
            for e in steps[:-1]:
                if getattr(e, "hint", None) is not None:
                    e.hint.place_forget()
            steps.append(self._mm_new_entry("", "Next step…"))
        if getattr(self, "mm_nd", None):
            self.mm_nd["msg"] = None
        self.mm_new_cv.later(180)

    def _mm_val(self, w):
        try:
            return w.get("1.0", "end-1c") if isinstance(w, tk.Text) else w.var.get()
        except tk.TclError:
            return ""

    def mm_new_fields(self):
        """-> {"name", "steps", "tips", "risks", "source"} as typed now."""
        nw = self.mm_nw
        lines = lambda w: [x.strip() for x in self._mm_val(w).split("\n") if x.strip()]     # noqa: E731
        return {"name": self._mm_val(nw["name"]).strip(),
                "steps": [v.strip() for v in (self._mm_val(e) for e in nw["steps"]) if v.strip()],
                "tips": lines(nw["tips"]), "risks": lines(nw["risks"]),
                "source": self._mm_val(nw["source"]).strip()}

    def mm_new_loot_add(self, text=None):
        """Add an item… (Enter): a Loot to sell chip."""
        nw, d = self.mm_nw, self.mm_nd
        if text is None and fieldmark.reason(nw["loot"]):
            return None                                  # a no-links box: a link stays in it, its line says why
        text = (self._mm_val(nw["loot"]) if text is None else text).strip()
        if not text:
            return None
        for x in [x.strip() for x in text.replace(";", ",").split(",") if x.strip()]:
            if x not in d["loot"]:
                d["loot"].append(x)
        nw["loot"].var.set("")
        self.mm_new_cv.later(1)
        return d["loot"]

    def mm_new_loot_names(self):
        """r191 owner: Loot to sell offers the Currency Exchange items the app knows; any other name can be typed."""
        try:
            from .gamedata import load
            return SP.exchange_names(load().get("currency") or {})
        except Exception:
            buglog.caught()
            return []

    def mm_new_loot_remove(self, item):
        self.mm_nd["loot"] = [x for x in self.mm_nd["loot"] if x != item]
        self.mm_new_cv.later(1)

    # ------------------------------------------------------------------ what's picked
    def mm_new_leagues(self):
        """The leagues New strat offers: yours first, then this strat's own, then each league the trade site lists,
        one name for a league's trade, hardcore and SSF sides."""
        names = [MM.league_base(SETTINGS.get("league")), MM.league_base(self.mm_nd.get("league"))]
        names += [MM.league_base(x) for x in (getattr(self, "league_list", None) or [])]
        out = []
        for n in names:
            if n and n not in out:
                out.append(n)
        return out

    def mm_new_pick(self, what, value):
        """A chip or tile: cat (Mapping / Bossing), mech (several - the first is the main one), maptype, content,
        boss, effort, budget, play."""
        d = self.mm_nd
        if what == "cat":
            d["cat"] = value
        elif what == "league":
            d["league"] = value
        elif what == "mech":
            d["mechs"] = [m for m in d["mechs"] if m != value] + ([] if value in d["mechs"] else [value])
        elif what == "bosses":                           # r74 owner: one boss at a time - you can't run them all at the same time
            d["bosses"] = [] if d["bosses"] == [value] else [value]
        elif what in ("maptype", "content"):
            d[what] = [t for t in d[what] if t != value] + ([] if value in d[what] else [value])
            if what == "maptype" and value == "City":
                d["city_auto"] = False                   # (your pick: no longer the app's)
        elif what == "effort":
            d["effort"] = value
        elif what == "budget":
            d["budget"] = None if d["budget"] == value else value
        elif what == "play":
            d["play"] = [] if value is None else [t for t in d["play"] if t != value] + \
                ([] if value in d["play"] else [value])
        d["msg"] = None
        self.mm_new_cv.later(1)

    def mm_new_master(self, master, choice):
        """A choice tile: ticks it for that master. One master a strat - a choice of another master switches the
        strat to it (the old picks are cleared; the page said so above the tiles)."""
        d = self.mm_nd
        old = MM.master_of(d["masters"])
        d["no_master"] = False
        d["masters"], what = MM.master_pick(d["masters"], master, choice)
        d["mtab"] = master
        if what == "full":
            self._say(f"{master}: {MM.MASTER_PICKS} of {MM.MASTER_PICKS} used - untick one first.", 5)
        elif what == "switch":
            self._say(f"Atlas master: {master} now - your {len(old[1])} {old[0]} pick"
                      f"{'s' if len(old[1]) != 1 else ''} cleared.", 6)
        self.mm_new_cv.later(1)
        return what

    def mm_new_master_tab(self, master):
        self.mm_nd["mtab"] = master
        self.mm_new_cv.later(1)

    def mm_new_no_master(self):
        """'No atlas master needed': on clears the picks and folds the grid away; off brings it back."""
        d = self.mm_nd
        d["no_master"] = not d.get("no_master")
        if d["no_master"]:
            d["masters"] = {}
        self.mm_new_cv.later(1)

    def mm_new_masters_clear(self):
        self.mm_nd["masters"] = {}
        self.mm_new_cv.later(1)

    def mm_new_tick(self, which, line):
        """Tick / untick a copied item's mod (which: a tablet's index, or "way")."""
        d = self.mm_nd
        card = d["way"] if which == "way" else d["cards"][which]
        card["ticked"] = [m for m in card["ticked"] if m != line] + ([] if line in card["ticked"] else [line])
        self.mm_new_cv.later(1)

    def mm_new_select(self, which):
        """A slot clicked: its mods show under the slots to tick."""
        self.mm_nd["sel"] = which
        self.mm_new_cv.later(1)

    def _mm_new_selected(self):
        """-> (which, card) the mod card shows: the picked slot, else the last copied tablet, else the waystone."""
        d = self.mm_nd
        sel = d.get("sel")
        if sel == "way" and d["way"]:
            return "way", d["way"]
        if isinstance(sel, int) and 0 <= sel < len(d["cards"]):
            return sel, d["cards"][sel]
        if d["cards"]:
            return len(d["cards"]) - 1, d["cards"][-1]
        return ("way", d["way"]) if d["way"] else (None, None)

    def _mm_new_city(self):
        """A 4th tablet ticks City (only Cities have a 4th slot) - the app's tick (AUTO) goes again below 4."""
        d = self.mm_nd
        if len(d["cards"]) >= MM.TABLETS_MAX and "City" not in d["maptype"]:
            d["maptype"].insert(0, "City")
            d["city_auto"] = True
        elif len(d["cards"]) < MM.TABLETS_MAX and d.get("city_auto"):
            d["maptype"] = [t for t in d["maptype"] if t != "City"]
            d["city_auto"] = False

    def mm_new_remove(self, which):
        d = self.mm_nd
        if which == "way":
            d["way"] = None
        elif isinstance(which, int) and 0 <= which < len(d["cards"]):
            d["cards"].pop(which)
        d["sel"] = None
        self._mm_new_city()
        self.mm_new_cv.later(1)

    def mm_new_slot_menu(self, which, x, y):
        """Right-click a slot: remove it."""
        from .style import menu_popup
        m = menu_theme(self.root)
        m.add_command(label="Remove it", command=lambda: self.mm_new_remove(which))
        self.mm_last_menu = m
        try:
            menu_popup(m, x, y)
        except tk.TclError:
            pass
        return m

    # ------------------------------------------------------------------ a slot by hand (nothing to copy)
    def mm_new_hand_menu(self, tag=None, x=None, y=None):
        """Pick by hand ▾: the waystone, or the next tablet."""
        from .style import menu_popup
        d = self.mm_nd
        m = menu_theme(self.root)
        m.add_command(label="Waystone" + (" - replaces yours" if d["way"] else ""),
                      command=lambda: self.mm_new_hand_open("way"))
        m.add_command(label="Tablet", command=lambda: self.mm_new_hand_open(len(d["cards"])),
                      state="normal" if len(d["cards"]) < MM.TABLETS_MAX else "disabled")
        self.mm_last_menu = m
        if x is None and tag:
            x, y = self.mm_new_cv.at_root(tag)
        try:
            menu_popup(m, x or 0, y or 0)
        except tk.TclError:
            pass
        return m

    def mm_new_hand_open(self, which):
        """The picker for a slot (the approved mockup v3): "way", or a tablet slot (an empty one: the next free). A
        slot filled by hand opens with what it has. Nothing goes in the slot until Done."""
        d = self.mm_nd
        if which != "way":
            which = min(int(which), len(d["cards"]), MM.TABLETS_MAX - 1)
        c = d["way"] if which == "way" else (d["cards"][which] if which < len(d["cards"]) else None)
        st = dict((c or {}).get("hand_state") or {})
        d["hand"] = {"which": which, "kind": "waystone" if which == "way" else "tablet", "tier": st.get("tier"),
                     "ttype": st.get("ttype"), "unique": st.get("unique"), "open": None,
                     "rows": dict(st.get("rows") or {})}
        nw = self.mm_nw
        nw["hand_q"].var.set("")
        for r, e in nw["hand_rows"].items():
            e.var.set((st.get("mins") or {}).get(r, ""))
        for r, e in nw["hand_rows_max"].items():
            e.var.set((st.get("maxes") or {}).get(r, ""))
        for name, e in nw["hand_props"].items():
            e.var.set((st.get("props") or {}).get(name, ""))
        for name, e in nw["hand_props_max"].items():
            e.var.set((st.get("props_max") or {}).get(name, ""))
        self.mm_new_cv.later(1)
        return d["hand"]

    def mm_new_hand_close(self):
        """Cancel / ✕: the picker goes, nothing is added."""
        self.mm_nd["hand"] = None
        self.mm_new_cv.later(1)

    def mm_new_hand_set(self, field, value):
        """The waystone's tier; the tablet's type (its rows start empty - nothing is picked for you); a unique."""
        h = self.mm_nd["hand"]
        if field == "ttype":
            h.update(ttype=value, unique=None, rows={}, open=None)
            for e in list(self.mm_nw["hand_rows"].values()) + list(self.mm_nw["hand_rows_max"].values()):
                e.var.set("")
        elif field == "unique":
            h.update(unique=value, ttype=MM.unique_tablets().get(value) or h.get("ttype"), rows={}, open=None)
        else:
            h[field] = value
        self.mm_new_cv.later(1)

    def mm_new_hand_dropdown(self, row):
        """Open / close a row's list ("p1" ... "s2") or the uniques' ("unique"); its search starts empty."""
        h = self.mm_nd["hand"]
        h["open"] = None if h.get("open") == row else row
        self.mm_nw["hand_q"].var.set("")
        self.mm_new_cv.later(1)

    def mm_new_hand_choose(self, row, value):
        h = self.mm_nd["hand"]
        if row == "unique":
            self.mm_new_hand_set("unique", value)
            return h
        if value:
            h["rows"][row] = value
        else:
            h["rows"].pop(row, None)
        h["open"] = None
        self.mm_new_cv.later(1)
        return h

    def _mm_hand_options(self, row):
        """What a row's list shows: that tablet type's prefixes (or suffixes) - not the one the other row of the
        same kind has - or every unique tablet; the search narrows it."""
        h = self.mm_nd["hand"]
        q = self._mm_val(self.mm_nw["hand_q"]).strip().lower()
        if row == "unique":
            pool = list(MM.unique_tablets())
        else:
            pre, suf = MM.hand_tablet_affixes(h.get("ttype"))
            other = {"p1": "p2", "p2": "p1", "s1": "s2", "s2": "s1"}[row]
            pool = [m for m in (pre if row.startswith("p") else suf) if m != h["rows"].get(other)]
        return [m for m in pool if not q or q in m.lower()]

    def mm_new_hand_ready(self):
        h = self.mm_nd.get("hand")
        return bool(h and (h.get("tier") if h["kind"] == "waystone" else (h.get("ttype") or h.get("unique"))))

    def _mm_hand_values(self):
        """The typed numbers -> (waystone Min, row Min, waystone Max, row Max), each by its name or row."""
        nw = self.mm_nw
        num = lambda w: re.sub(r"[^\d.]", "", self._mm_val(w))       # noqa: E731
        return ({n: num(e) for n, e in nw["hand_props"].items() if num(e)},
                {r: num(e) for r, e in nw["hand_rows"].items() if num(e)},
                {n: num(e) for n, e in nw["hand_props_max"].items() if num(e)},
                {r: num(e) for r, e in nw["hand_rows_max"].items() if num(e)})

    def mm_new_hand_summary(self):
        """The picker's footer: what Done puts in the slot."""
        h = self.mm_nd.get("hand")
        if not h:
            return ""
        props, mins, props_max, _maxes = self._mm_hand_values()
        if h["kind"] == "waystone":
            if not h.get("tier"):
                return "Pick its tier."

            def bit(n):
                pc = "" if n.lower().startswith("revives") else "%"
                lo, hi = props.get(n), props_max.get(n)
                if lo and hi:
                    return f"{n} {lo} to {hi}{pc}"
                return f"{n} {lo}{pc} or more" if lo else f"{n} up to {hi}{pc}"
            bits = [bit(n) for n in MM.hand_props() if n in props or n in props_max]
            return f"Waystone (Tier {h['tier']})" + (" · " + ", ".join(bits) if bits else "")
        if h.get("unique"):
            return f"{h['unique']} · {h.get('ttype') or 'Tablet'} · unique"
        if not h.get("ttype"):
            return "Pick its type."
        n = sum(1 for v in h["rows"].values() if v and v != ANY)
        anyn = sum(1 for v in h["rows"].values() if v == ANY)
        return f"{h['ttype']} · 10 uses · {n} mod{'s' if n != 1 else ''}" + (f" · {anyn} any" if anyn else "")

    def mm_new_hand_done(self):
        """Done: the picked waystone / tablet goes in its slot (the picker closes)."""
        d = self.mm_nd
        h = d.get("hand")
        if not self.mm_new_hand_ready():
            return None
        props, mins, props_max, maxes = self._mm_hand_values()
        state = {"tier": h.get("tier"), "ttype": h.get("ttype"), "unique": h.get("unique"), "rows": dict(h["rows"]),
                 "mins": mins, "props": props, "maxes": maxes, "props_max": props_max}
        if h["kind"] == "waystone":
            card = MM.hand_card("waystone", tier=h["tier"], props=props, props_max=props_max)
        elif h.get("unique"):
            card = MM.unique_card(h["unique"], h.get("ttype"))
            card["hand"] = True
        else:
            card = MM.hand_card("tablet", base=h["ttype"],
                                mods=[(h["rows"][r], mins.get(r), maxes.get(r)) for r in ROWS
                                      if h["rows"].get(r) and h["rows"][r] != ANY])
        card["hand_state"] = state
        if h["kind"] == "waystone":
            d["way"] = card
        else:
            i = h["which"]
            if i < len(d["cards"]):
                d["cards"][i] = card
            elif len(d["cards"]) < MM.TABLETS_MAX:
                d["cards"].append(card)
                i = len(d["cards"]) - 1
            h["which"] = i
            self._mm_new_city()
        d["sel"] = h["which"]
        d["hand"] = None
        self.mm_new_cv.later(1)
        return card

    # ------------------------------------------------------------------ copies (whichever copy key, via clip_read_once)
    def mm_new_capturing(self):
        """While New strat is open (Farming Strategies › Find), a copied tablet or waystone goes to it - whichever
        copy key you press: Ctrl+Alt+C, Ctrl+C or the price check key. Attributes only: the key watcher's thread asks
        this too (clip_wanted)."""
        if not getattr(self, "mm_new_on", False):
            return False
        win = (getattr(getattr(self, "shell", None), "windows", None) or {}).get("money")
        if win is not None and getattr(win, "state_", "open") != "open":
            return False                                 # (another page shows)
        return getattr(getattr(self, "mm_page", None), "value", TAB_STRATS) == TAB_STRATS

    def mm_new_wants(self, text):
        """(the window thread) Is this copy one for New strat - open, and a tablet or waystone?"""
        return self.mm_new_capturing() and MM.copied_card(text) is not None

    def mm_new_take_clip(self, text):
        """One copy (the press's one read, done by clipread) -> the waystone slot, or the next tablet slot (up to 4);
        its mods show to tick."""
        d = self.mm_nd
        card = MM.copied_card(text)
        if card is None:
            self._say("New strat takes tablets and waystones - that copy was something else.", 6)
            return None
        card["copied"] = True
        if card["kind"] == "waystone":
            d["way"], d["sel"] = card, "way"
            self._say(f"New strat: your waystone - {card['base']}. Tick what matters.", 5)
        elif len(d["cards"]) >= MM.TABLETS_MAX:
            self._say(f"{MM.TABLETS_MAX} of {MM.TABLETS_MAX} tablets: right-click one to remove it first.", 6)
            return None
        else:
            d["cards"].append(card)
            d["sel"] = len(d["cards"]) - 1
            self._mm_new_city()
            self._say(f"New strat: tablet {len(d['cards'])} of {MM.TABLETS_MAX} - {card['name']}. Tick the mods that "
                      "matter.", 5)
        self.mm_new_cv.later(1)
        return card

    def mm_new_items(self):
        d = self.mm_nd
        return ([MM.card_item(d["way"])] if d["way"] else []) + [MM.card_item(c) for c in d["cards"]] + \
            [dict(i) for i in d["others"]]

    def mm_new_made(self, kind):
        """Made for you for the tablets / the waystone -> {"regex", "url", "caption", "ticked"}."""
        d = self.mm_nd
        cards = d["cards"] if kind == "tablet" else [d["way"]] if d["way"] else []
        table = getattr(getattr(self, "engine", None), "table", None)
        sid_of, uses = None, None
        if table:
            from .mods import find_stat
            from .trade import uses_stat_id

            def sid_of(line):
                return find_stat(line, (), table)[0] or MM.stat_id(line)
            uses = uses_stat_id(table)
        return MM.made_for_you(kind, cards, SETTINGS.get("league"), sid_of, uses)

    def mm_new_copy(self, kind):
        rx = self.mm_new_made(kind)["regex"]
        return self.mm_item_copy(rx, "your " + ("tablets" if kind == "tablet" else "waystone")) if rx else None

    def mm_new_trade(self, kind):
        url = self.mm_new_made(kind)["url"]
        if url:
            webbrowser.open(url)
        return url

    # ------------------------------------------------------------------ Cost per map (3.4.1: the author's prices)
    # 3.4.1 owner: the app searches nothing for a strat. The author types a price for each waystone, tablet and
    # fragment; each one has Regex (copies its stash search) and Trade site (opens its search in your browser).
    def mm_new_cost(self):
        """-> (run_cost dict or None, False) from the prices typed for the items as they are now."""
        d = self.mm_nd
        return MM.run_cost({"items": self.mm_new_items(),
                            "est_cost": SP.money_field((d.get("cost_run") or {}).get("est"), MM.div_value)}), False

    PRICE_UNITS = (("div", "Divine Orb"), ("chaos", "Chaos Orb"), ("ex", "Exalted Orb"), ("vaal", "Vaal Orb"),
                   ("annul", "Orb of Annulment"))     # r125 owner: these five, in this order
    PRICE_MAX = 9999

    def price_units(self):
        """-> [(unit, name)]: PRICE_UNITS. div, chaos and ex are the old units; vaal and annul are poe.ninja ids."""
        return list(self.PRICE_UNITS)

    @staticmethod
    def price_box_width(fr):
        """The two boxes' width from their fonts and settings: asking Tk for it mid-draw makes the page flicker."""
        import tkinter.font as tkfont
        try:
            f = tkfont.Font(font=fr.entry.cget("font"))
            m = f.measure("0")
            ew = int(fr.entry.cget("width")) * m + 2 * (7 + 1) + 4
            pw = int(fr.pick.cget("width")) * m + 2 * (8 + 1)
            return ew + 4 + pw
        except (tk.TclError, AttributeError, ValueError):
            return 190

    def mm_new_price_box(self, holder):
        """The price of one waystone, tablet or fragment: a number box (0 to 9999) and a currency box (r121 owner).
        Made once, kept while the item is there."""
        boxes = self.mm_nw.setdefault("prices", {})
        got = boxes.get(id(holder))
        if got is not None and got[1] is holder:
            return got[0]
        cv = self.mm_new_cv
        est = holder.get("est") if isinstance(holder.get("est"), dict) else {}
        fr = tk.Frame(cv, bg=cv["bg"])                   # r122: the page's own color, no box around the two
        amt = est.get("amount", est.get("low"))
        var = tk.StringVar(value=f"{amt:g}" if isinstance(amt, (int, float)) else "")
        units = self.price_units()
        names = [n for _u, n in units]
        unit = tk.StringVar(value=dict(units).get(est.get("unit", "div"), names[0]))

        def ok(text):                                    # digits and one point, at most PRICE_MAX
            if text == "":
                return True
            try:
                return text.count(".") <= 1 and 0 <= float(text) <= self.PRICE_MAX and len(text) <= 7
            except ValueError:
                return False
        look = dict(bg=C["odd"], fg=C["text"], relief="flat", highlightthickness=1, highlightbackground=C["line"],
                    highlightcolor=C["accent"], font=F10)  # r122 owner: the same look as the page's other fields
        e = fieldmark.nolinks(tk.Entry(fr, textvariable=var, width=6, justify="right", bd=7, insertbackground=C["text"],
                                       validate="key", validatecommand=(cv.register(ok), "%P"), **look))
        e.pack(side="left", fill="y")
        wide = max(len(n) for n in names) + 3            # r124 owner: one width, never resized by the name
        pick = tk.Label(fr, textvariable=unit, width=wide, anchor="w", padx=8, cursor="hand2", takefocus=1, **look)
        pick.pack(side="left", padx=(4, 0), fill="y")
        arrow = tk.Label(pick, text="▾", bg=C["odd"], fg=C["muted"], font=F10, cursor="hand2")
        arrow.place(relx=1.0, rely=0.5, x=-8, anchor="e")

        def drop(_e=None):
            from .style import menu_popup
            m = menu_theme(self.root)
            every = self.price_units()
            for i, (_u, n) in enumerate(every):
                if i == len(self.PRICE_UNITS) and len(every) > i:
                    m.add_separator()
                m.add_radiobutton(label=n, value=n, variable=unit)
            menu_popup(m, pick.winfo_rootx(), pick.winfo_rooty() + pick.winfo_height())
            return "break"

        def jump(ev):
            # r123 owner: every dropdown is typeable - a letter picks the next currency that starts with it
            ch = (ev.char or "").lower()
            if not ch.isalpha():
                return None
            every = [n for _u, n in self.price_units()]
            cur = unit.get()
            start = every.index(cur) + 1 if cur in every else 0
            hit = next((n for n in every[start:] + every[:start] if n.lower().startswith(ch)), None)
            if hit:
                unit.set(hit)
            return "break"
        for wdg in (pick, arrow):
            wdg.bind("<Button-1>", drop)
        pick.bind("<Return>", drop)
        pick.bind("<space>", drop)
        pick.bind("<Key>", jump, add="+")
        pick.bind("<FocusIn>", lambda _e: pick.config(highlightbackground=C["accent"]))
        pick.bind("<FocusOut>", lambda _e: pick.config(highlightbackground=C["line"]))

        def typed(*_a, h=holder):
            try:
                v = float(var.get())
            except ValueError:
                h.pop("est", None)
                return
            u = next((k for k, n in self.price_units() if n == unit.get()), "div")
            h["est"] = {"amount": v, "unit": u}
            self._mm_new_typed()
        var.trace_add("write", typed)
        unit.trace_add("write", typed)
        fr.var, fr.unit, fr.entry, fr.pick = var, unit, e, pick
        boxes[id(holder)] = (fr, holder)
        return fr

    def mm_new_prices_tidy(self, holders):
        """Drop the price boxes of items that were removed."""
        keep = {id(h) for h in holders}
        boxes = self.mm_nw.setdefault("prices", {})
        for k in [k for k in boxes if k not in keep]:
            try:
                boxes.pop(k)[0].destroy()
            except tk.TclError:
                pass

    def mm_new_price_rows(self):
        """-> [(holder, kind, name, sub)]: the waystone, each tablet, each fragment - in device order."""
        d = self.mm_nd
        rows = []
        if d["way"]:
            w = d["way"]
            rows.append((w, "waystone", f"Waystone (Tier {w['tier']})" if w.get("tier") else w["base"], "1 per map"))
        for c in d["cards"]:
            uses = c.get("uses")
            rows.append((c, "tablet", c["name"] if c.get("unique") else c["base"],
                         f"{uses} uses" if isinstance(uses, int) and uses > 1 else "1 per map"))
        for o in d["others"]:
            if o.get("kind") == "fragment":
                n = max(1, int(o.get("count") or 1))
                rows.append((o, "fragment", o["base"], f"{n} per map"))
        return rows

    def mm_new_links(self, holder, kind):
        """-> (stash search regex, trade site URL) for one item."""
        league = SETTINGS.get("league")
        if kind == "fragment":
            return MM.fragment_links(holder["base"], league)
        table = getattr(getattr(self, "engine", None), "table", None)
        sid_of, uses = None, None
        if table:
            from .mods import find_stat
            from .trade import uses_stat_id

            def sid_of(line):
                return find_stat(line, (), table)[0] or MM.stat_id(line)
            uses = uses_stat_id(table)
        made = MM.made_for_you(kind, [holder], league, sid_of, uses)
        if kind == "waystone" and not made.get("url"):
            made["url"] = MM.item_trade_link(league, MM.card_item(holder))
        return made.get("regex") or "", made.get("url")

    def mm_new_add_fragment(self, name):
        """+ Fragment: one more of it (a second pick of the same fragment counts 2)."""
        d = self.mm_nd
        got = next((o for o in d["others"] if o.get("kind") == "fragment" and o.get("base") == name), None)
        if got:
            got["count"] = max(1, int(got.get("count") or 1)) + 1
        else:
            d["others"].append({"kind": "fragment", "base": name, "count": 1})
        self.mm_new_cv.later(1)

    def mm_new_remove_fragment(self, holder):
        d = self.mm_nd
        if holder in d["others"]:
            d["others"].remove(holder)
        self.mm_new_cv.later(1)

    def mm_new_fragment_menu(self, tag=None):
        """+ Fragment ▾: the game's fragments under its own group titles. r193 owner: Ultimatum, then Pinnacle."""
        from .style import menu_popup
        m = menu_theme(self.root)
        for i, (title, names) in enumerate(MM.fragment_groups()):
            if i:
                m.add_separator()
            m.add_command(label=title, state="disabled")
            for name in names:
                m.add_command(label=name, command=lambda n=name: self.mm_new_add_fragment(n))
        self.mm_last_menu = m
        if tag:
            x, y = self.mm_new_cv.at_root(tag)
            try:
                menu_popup(m, x, y)
            except tk.TclError:
                pass
        return m

    # ------------------------------------------------------------------ Needs / Save

    # ------------------------------------------------------------------ Needs / Save
    def mm_new_missing(self):
        f, d = self.mm_new_fields(), self.mm_nd
        out = []
        if not f["name"]:
            out.append("a name")
        if d["cat"] == "Mapping" and not d["mechs"] and d["typ_keep"] not in MM.TAXONOMY["Mapping"]:
            out.append("a mechanic")
        if d["cat"] == "Bossing" and not d["bosses"] and d["typ_keep"] not in MM.TAXONOMY["Bossing"]:
            out.append("a boss")
        if not f["steps"]:
            out.append("one step")
        return out

    def mm_new_type(self):
        """The strat's type: Mapping - its main mechanic; Bossing - its first boss (Simulacrum, Map bosses, else
        Pinnacle bosses). An older strat's own type stays when nothing replaces it."""
        d = self.mm_nd
        if d["cat"] == "Mapping":
            if d["mechs"]:
                return d["mechs"][0]
            return d["typ_keep"] if d["typ_keep"] in MM.TAXONOMY["Mapping"] else None
        if d["bosses"]:
            return MM.BOSS_TYPE.get(d["bosses"][0], "Pinnacle bosses")
        return d["typ_keep"] if d["typ_keep"] in MM.TAXONOMY["Bossing"] else None

    def mm_new_build(self):
        """The strat as the page shows it now (not checked)."""
        from . import board as B
        d, f = self.mm_nd, self.mm_new_fields()
        base = d["base"]
        s = {k: v for k, v in base.items() if k not in ("origin", "_post")}
        typ = self.mm_new_type()
        s.update(name=f["name"], category=d["cat"], type=typ, steps=f["steps"], loot=list(d["loot"]),
                 tips=f["tips"], risks=f["risks"])
        if d["effort"] and (d["new"] or d["effort"] != d["effort0"]):
            s["thoughts_per_click"], s["clicks_per_hour"] = MM.EFFORTS[d["effort"]]
        s.setdefault("thoughts_per_click", 3)
        s.setdefault("clicks_per_hour", "Steady")
        also = [m for m in d["mechs"] if m != typ]
        s["tags"] = list(dict.fromkeys(([d["budget"]] if d["budget"] else []) + list(d["play"]) + also +
                                       list(d["maptype"]) + list(d["content"]) + list(d["bosses"]) +
                                       list(d["keep_tags"])))
        s["masters"] = {m: list(v) for m, v in d["masters"].items() if v}
        s["atlas_trees"] = {k: list(v) for k, v in d["trees"].items() if v}
        if d.get("genesis"):                             # n20261209g1: the Genesis Tree picks, a Breach strat's
            s["genesis_tree"] = list(d["genesis"])
        else:
            s.pop("genesis_tree", None)
        s["items"] = self.mm_new_items()
        for key, field in (("cost_run", "est_cost"), ("profit_hr", "est_profit")):
            est = d[key].get("est")
            if est is not None and est is base.get(field):
                continue                                 # untouched: an older strat's range stays as it was
            got = SP.money_field(est, MM.div_value)
            if got:
                s[field] = got
            else:
                s.pop(field, None)
        src = f["source"]
        if src:
            m = URL.search(src)
            title = re.sub(r"\s+", " ", URL.sub("", src)).strip(" -·,|") if m else ""
            s["sources"] = [{"title": title or m.group(0), "url": m.group(0)}] + list(base.get("sources") or [])[1:] \
                if m else list(base.get("sources") or [])
        else:
            s["sources"] = list(base.get("sources") or [])[1:]
        s["sources"] = [x for x in s["sources"] if not isinstance(x, dict) or SL.link_ok(x.get("url"))]
        s["summary"] = base.get("summary") or (f["steps"][0][:200] if f["steps"] else "")
        tablets_rx = self.mm_new_made("tablet")["regex"] if d["cards"] else ""
        s["regex"] = base.get("regex") or (tablets_rx if len(tablets_rx) <= 250 else "")
        if d["way"] and d["way"].get("tier"):
            s["waystone_tiers"] = {"min": d["way"]["tier"], "max": d["way"]["tier"]}
        if d["league"]:
            s["league"] = MM.league_base(d["league"])
        s["patch"] = (MM.league_version(s.get("league")) if d["new"] else None) or base.get("patch") or \
            MM.league_version(s.get("league")) or "?"
        s["updated"] = time.strftime("%Y-%m-%d")
        if d["new"]:
            s["author"] = (B.signed_in() or {}).get("name") or "me"
            sid = MM.slug("my-" + f["name"])
            have = {m["id"] for m in MM.mine()}
            n = 2
            while sid in have:
                sid, n = MM.slug(f"my-{f['name']}-{n}"), n + 1
            s["id"] = sid
        return MM.tidy(s)

    def mm_new_save(self):
        """Save strat: to Mine (yours), to the board (your Community post), or as a suggestion to its author."""
        from . import board as B
        d = self.mm_nd
        miss = self.mm_new_missing()
        if miss:
            d["msg"] = ("Needs: " + ", ".join(miss), "bad")
            self.mm_new_cv.later(1)
            return None
        src = self.mm_new_fields()["source"]
        if not SL.source_ok(src):                       # the Source line's own words first, then every other box
            d["msg"] = ("✕ " + SL.MESSAGE, "bad")
            self.mm_new_cv.later(1)
            return None
        if not fieldmark.ok_in(self.mm_new_cv):        # owner, 9 Dec: no links outside the Source field
            return None
        if src and not URL.search(src):
            d["msg"] = ("✕ Source: paste its link too, starting https://…", "bad")
            self.mm_new_cv.later(1)
            return None
        self.mm_new_loot_add()                          # (an item typed, not yet added)
        out = self.mm_new_build()
        probs = MM.validate(out)
        if probs:
            d["msg"] = ("✕ Not saved: " + probs[0], "bad")
            self.mm_new_cv.later(1)
            return None
        post, base = d.get("post"), d["base"]
        was = {x["url"] for x in MM.sources_of(base) if x["url"]}
        for x in MM.sources_of(out):                     # A34: a link typed here waits for the link safety scan
            if x["url"] and x["url"] not in was:
                LS.hold(x["url"])
        data = {k: v for k, v in out.items() if k not in ("id", "author")}
        if post and d["suggest"]:                        # 2.85.0: someone else's: a suggestion for its author
            from tkinter import simpledialog
            note = getattr(self, "mm_new_note", None) or simpledialog.askstring(
                "Suggest an edit", "What did you change, and why? The author reads this.", parent=self.root)
            if not note or len(note.strip()) < 3:
                d["msg"] = ("✕ Not sent: say in a few words what you changed and why.", "bad")
                self.mm_new_cv.later(1)
                return None
            ok, res = self.mm_board_send(lambda x: self.bm_send_suggestion(post, x, note.strip()), data)
            if not ok:
                d["msg"] = ("✕ Not sent: " + str(res), "bad")
                self.mm_new_cv.later(1)
                return None
            self.mm_new_close()
            return out
        if post:                                         # your Community post: saved on the board
            ok, res = self.mm_board_send(lambda x: B.update(post["id"], x), data)
            if not ok:
                d["msg"] = ("✕ Not saved: " + str(res), "bad")
                self.mm_new_cv.later(1)
                return None
            self.mm_new_close()
            if isinstance(res, dict) and res.get("pending"):
                self._say("Saved - it's a Built-in strat, so the change goes live once 2 reviewers approve it "
                          "(History shows it waiting).", 12)
            self.mm_board_fetch(keep=base.get("id", "") + "|board")
            return out
        MM.save_mine([m for m in MM.mine() if m["id"] not in (base.get("id"), out["id"])] + [out])
        self.mm_new_close()
        self.mm_show_mine(out["id"])
        return out


    # ================================================================== drawing (the approved mockup v2)
    def _mm_draw_new(self, cv):
        d = getattr(self, "mm_nd", None)
        if not d or not getattr(self, "mm_nw", None):
            return 40
        W = max(cv.winfo_width(), 300)
        narrow = self.mm_narrow(cv)
        pad = 16 if narrow else 24
        side = not narrow and W >= 1100
        SW = 320
        y = 14
        i = cv.text(pad, y, "‹ All Strats", F10, fill=cv.c("link"), tags=("back",))
        cv.acts["back"] = self.mm_new_close
        cv.lifts["back"] = [(i, {"fill": cv.c("link")}, {"fill": cv.c("accent")})]
        y += 32
        title = "Suggest an edit" if d["suggest"] else "New strat" if d["new"] else "Edit strat"
        cv.text(pad, y, title, ("Segoe UI", 18 if narrow else 20, "bold"), fill=cv.c("text_strong"))
        y += 36
        y = cv.bottom(cv.text(pad, y, "Pick what you farm, copy in your map device, say how it goes.", F10,
                              fill=cv.c("text_muted"), width=W - 2 * pad), y + 16) + 20
        mx0, mx1 = pad, (W - pad - SW - 20) if side else W - pad
        top = y
        card = cv.card(mx0, y, mx1, y + 10, None, lift=False)
        yy = y + 26
        parts = [getattr(self, "_nw_part_" + k) for k in SP.part_keys()]
        for n, part in enumerate(parts, 1):
            if n > 1:
                cv.create_line(mx0 + 24, yy, mx1 - 24, yy, fill=cv.c("border"))
                yy += 24
            yy = part(cv, d, mx0, mx1, yy, n) + 24
        yy = self._nw_bottom(cv, d, mx0, mx1, yy)
        cv.coords(card, *_rr_points(mx0, top, mx1, yy, R))
        if side:
            ys = self._nw_side(cv, d, mx1 + 20, W - pad, top, 1)
            return max(yy, ys) + pad
        ys = self._nw_side(cv, d, mx0, mx1, yy + 16, 2 if W >= 640 else 1)
        return ys + pad

    # ---- pieces
    def _nw_head(self, cv, n, done, title, x0, x1, y, info=None, note=None, tags=()):
        """A part's number (✓ when it's done) and title (and a muted note) -> x where they end. tags: on the mark
        only, so it can be drawn again on its own."""
        self._nw_mark(cv, n, done, x0 + 38, y + 12, tags)
        cy = y + 12
        t = cv.text(x0 + 72, cy, f"{n} · {title}", ("Segoe UI", 12, "bold"), fill=cv.c("text_strong"), anchor="w")
        x = cv.bbox(t)[2]
        if note:
            x = cv.bbox(cv.text(x + 8, cy + 1, note, F9, fill=cv.c("text_muted"), anchor="w"))[2]
        if info:
            x = cv.info(x + 8, cy, f"nw_i{n}", info)
        return x

    def _nw_mark(self, cv, n, done, cx, cy, tags=()):
        """A part's mark: ✓ in a green ring when it's done, else its number."""
        if done:
            col = cv.c("good")
            cv.create_oval(cx - 13, cy - 13, cx + 13, cy + 13, fill=TH.mix(cv.c("surface_raised"), col, .2),
                           outline=TH.mix(col, cv.c("surface_raised"), .3), tags=tags)
            cv.text(cx, cy, "✓", ("Segoe UI Symbol", 10, "bold"), fill=col, anchor="center", tags=tags)
        else:
            col = cv.c("accent")
            cv.create_oval(cx - 13, cy - 13, cx + 13, cy + 13, fill=cv.c("surface_high"), outline="", tags=tags)
            cv.text(cx, cy, str(n), ("Segoe UI", 9, "bold"), fill=col, anchor="center", tags=tags)

    def _nw_label(self, cv, x, y, text, info=None, tag=None, width=None):
        """A row's name (small capitals); a long one wraps onto a second line inside its column."""
        if width and cv.tw(text.upper(), FB) > width:
            t = cv.create_text(x, y + 6, text=text.upper(), font=FB, fill=cv.c("text_muted"), anchor="w",
                               width=width)
        else:
            t = cv.text(x, y, text.upper(), FB, fill=cv.c("text_muted"), anchor="w")
        if info:
            cv.info(cv.bbox(t)[2] + 5, y, tag, info)

    def _nw_chip(self, cv, x, y, text, tag, on, fn, role="accent", h=32, tip=None, badge=None):
        """A pill you click: picked = a ✓, the accent edge and a tint (never the color alone); badge: a small word
        in it (AUTO). -> its right edge."""
        label = ("✓ " if on else "") + text
        bw = cv.tw(label, F10) + 28 + (cv.tw(badge, FB) + 18 if badge else 0)
        col = cv.c(role)
        fill = TH.mix(cv.c("surface_raised"), col, .16) if on else cv.c("surface")
        line = col if on else cv.c("border_light")
        b = TH.round_rect(cv, x, y, x + bw, y + h, h // 2 - 1, fill=fill, outline=line, tags=(tag,))
        ink = cv.c("text_strong") if on else cv.c("text")
        t = cv.text(x + 14, y + h / 2, label, F10, fill=ink, anchor="w", tags=(tag,))
        if badge:
            bx = cv.bbox(t)[2] + 10
            g = cv.c("good")
            TH.round_rect(cv, bx, y + 8, bx + cv.tw(badge, FB) + 10, y + h - 8, 3,
                          fill=TH.mix(cv.c("surface_raised"), g, .15), outline=g, tags=(tag,))
            cv.text(bx + 5, y + h / 2, badge, FB, fill=g, anchor="w", tags=(tag,))
        cv.acts[tag] = fn
        cv.lifts[tag] = [(b, {"outline": line}, {"outline": col if on else cv.c("text_muted")})]
        if tip:
            cv.tips[tag] = tip
        return x + bw

    def _nw_chips(self, cv, x0, x1, y, chips, h=32):
        """A row of chips that wraps. chips: (text, tag, on, fn[, tip[, badge]]) -> y under them."""
        x = x0
        for c in chips:
            text, tag, on, fn = c[:4]
            badge = c[5] if len(c) > 5 else None
            w = cv.tw(("✓ " if on else "") + text, F10) + 28 + (cv.tw(badge, FB) + 18 if badge else 0)
            if x > x0 and x + w > x1:
                x, y = x0, y + h + 7
            x = self._nw_chip(cv, x, y, text, tag, on, fn, h=h, tip=c[4] if len(c) > 4 else None, badge=badge) + 7
        return y + h

    def _nw_cols(self, x0, x1):
        """(label x, input x, stacked?) - labels to the left, or above in a narrow card."""
        stacked = x1 - x0 < 480
        return x0, (x0 if stacked else x0 + 132), stacked

    def _nw_row(self, cv, x0, x1, y, label, draw, info=None, tag=None, mid=16):
        """One labeled row: draw(ix, y) -> y under it."""
        lx, ix, stacked = self._nw_cols(x0, x1)
        if stacked:
            self._nw_label(cv, lx, y + 6, label, info, tag)
            return draw(ix, y + 18)
        self._nw_label(cv, lx, y + mid, label, info, tag, width=None if info else ix - lx - 8)
        return draw(ix, y)

    def _nw_place(self, cv, w, x, y, width, height):
        cv.create_window(x, y, window=w, anchor="nw", width=max(40, int(width)), height=int(height))

    def _nw_dashed(self, cv, x0, y0, x1, y1, outline=None, tags=()):
        return TH.round_rect(cv, x0, y0, x1, y1, 8, fill=cv.c("surface_sunken"),
                             outline=outline or cv.c("border_light"), dash=(4, 3), tags=tags)

    # ---- 1 What you farm
    def _nw_part_what(self, cv, d, x0, x1, y, n):
        f = self.mm_new_fields()
        miss = self.mm_new_missing()
        done = bool(f["name"]) and not ({"a mechanic", "a boss"} & set(miss))
        self._nw_head(cv, n, done, "What you farm", x0, x1, y)
        cx, cr = x0 + 72, x1 - 24
        y += 42
        nw = self.mm_nw

        def name(ix, yy):
            self._nw_place(cv, nw["name"], ix, yy, cr - ix, 38)
            return yy + 38
        y = self._nw_row(cv, cx, cr, y, "Name", name, mid=19) + 16

        def leagues(ix, yy):                             # 3.4.6 owner, 3 Dec: the league it's for, yours first
            nw["league_var"].set(d["league"] or "")
            self._nw_place(cv, nw["league"], ix, yy, min(280, cr - ix), 30)
            return yy + 30
        y = self._nw_row(cv, cx, cr, y, "League", leagues) + 16

        def acts(ix, yy):
            return self._nw_chips(cv, ix, cr, yy, [(c, f"nw_cat_{c}", d["cat"] == c,
                                                    lambda c=c: self.mm_new_pick("cat", c)) for c in MM.CATEGORIES])
        y = self._nw_row(cv, cx, cr, y, "Activity", acts) + 16
        y = self._nw_row(cv, cx, cr, y, "Mechanics", lambda ix, yy: self._nw_mechs(cv, d, ix, cr, yy), mid=14,
                         tag="nw_mech_i", info="Pick one or more. The first is the main one.") + 18

        def maptype(ix, yy):
            chips = []
            for word, tag in MM.MAP_TYPE_CHIPS:
                on = tag in d["maptype"]
                chips.append((word, f"nw_mt_{tag}", on, lambda t=tag: self.mm_new_pick("maptype", t),
                              "Ticked for you: 4 tablets, only Cities have a 4th slot" if on and tag == "City"
                              and d.get("city_auto") else None,
                              "AUTO" if on and tag == "City" and d.get("city_auto") else None))
            return self._nw_chips(cv, ix, cr, yy, chips)
        y = self._nw_row(cv, cx, cr, y, "Map type", maptype) + 16

        def content(ix, yy):
            return self._nw_chips(cv, ix, cr, yy, [(t, f"nw_mc_{i}", t in d["content"],
                                                    lambda t=t: self.mm_new_pick("content", t))
                                                   for i, t in enumerate(_map_content())])
        y = self._nw_row(cv, cx, cr, y, "Map content", content) + 16

        def bosses(ix, yy):
            return self._nw_chips(cv, ix, cr, yy, [(w, f"nw_boss_{i}", t in d["bosses"],
                                                    lambda t=t: self.mm_new_pick("bosses", t), t if t != w else None)
                                                   for i, (w, t) in enumerate(MM.BOSS_CHIPS)])
        y = self._nw_row(cv, cx, cr, y, "Bosses", bosses) + 16

        def effort(ix, yy):
            return self._nw_chips(cv, ix, cr, yy, [(w, f"nw_eff_{w}", d["effort"] == w,
                                                    lambda w=w: self.mm_new_pick("effort", w)) for w in MM.EFFORTS])
        y = self._nw_row(cv, cx, cr, y, "Effort", effort, tag="nw_eff_i",
                         info="How much thinking and clicking a map takes.") + 16

        def budget(ix, yy):
            return self._nw_chips(cv, ix, cr, yy, [(w, f"nw_bud_{i}", d["budget"] == t,
                                                    lambda t=t: self.mm_new_pick("budget", t), t)
                                                   for i, (w, t) in enumerate(MM.BUDGET_CHIPS)])
        y = self._nw_row(cv, cx, cr, y, "Budget", budget) + 16

        def play(ix, yy):
            chips = [("Any", "nw_play_any", not d["play"], lambda: self.mm_new_pick("play", None))]
            chips += [(t, f"nw_play_{i}", t in d["play"], lambda t=t: self.mm_new_pick("play", t))
                      for i, t in enumerate(PLAY)]
            return self._nw_chips(cv, ix, cr, yy, chips)
        return self._nw_row(cv, cx, cr, y, "Play style", play)

    def _nw_mechs(self, cv, d, x0, x1, y):
        """The mechanics as tiles, several can be on: MAIN / ALSO over the tablet's picture (a dashed box when the
        app has none) and its word, ✓ when on."""
        w, h, gap = 94, 95, 6
        x = x0
        for i, t in enumerate(MECH_ORDER):
            if x > x0 and x + w > x1:
                x, y = x0, y + h + gap
            tag = f"nw_typ_{i}"
            on = t in d["mechs"]
            col = cv.c("accent")
            fill = TH.mix(cv.c("surface_raised"), col, .14) if on else cv.c("surface")
            line = col if on else cv.c("border")
            b = TH.round_rect(cv, x, y, x + w, y + h, 6, fill=fill, outline=line, tags=(tag,))
            if on:
                cv.text(x + w / 2, y + 15, "MAIN" if d["mechs"][0] == t else "ALSO", FB, fill=col, anchor="center",
                        tags=(tag,))
            base = MM.MECH_ICON.get(t)                  # 3.3.0 owner: the mechanic's own picture, not its tablet
            got = cv.icon(base, x + w / 2, y + 46, 32, anchor="center", tags=(tag,)) if base else None
            if got is None:
                TH.round_rect(cv, x + w / 2 - 17, y + 30, x + w / 2 + 17, y + 64, 5, fill="",
                              outline=cv.c("border_light"), dash=(3, 3), tags=(tag,))
            cv.text(x + w / 2, y + h - 16, cv.fit(("✓ " if on else "") + t, F9, w - 6), F9,
                    fill=cv.c("text_strong") if on else cv.c("text"), anchor="center", tags=(tag,))
            cv.acts[tag] = lambda t=t: self.mm_new_pick("mech", t)
            cv.lifts[tag] = [(b, {"outline": line}, {"outline": col if on else cv.c("text_muted")})]
            cv.tips[tag] = (f"{t}: the main one" if on and d["mechs"][0] == t else f"{t}: also used" if on
                            else t)
            x += w + gap
        return y + h

    # ---- 2 In your map device
    def _nw_keys_line(self, cv, x, y, before, after, x1):
        """"Hover ... press [Ctrl] [Alt] [C]. ..." - the keys as key caps."""
        x = cv.bbox(cv.text(x, y, before, F9, fill=cv.c("text_muted"), anchor="w"))[2] + 6
        for k in ("Ctrl", "Alt", "C"):
            kw = cv.tw(k, ("Segoe UI", 9)) + 12
            TH.round_rect(cv, x, y - 10, x + kw, y + 10, 3, fill=cv.c("surface_sunken"), outline=cv.c("border_light"))
            cv.text(x + kw / 2, y, k, ("Segoe UI", 9), fill=cv.c("text"), anchor="center")
            x += kw + 2
        cv.text(x + 2, y, cv.fit(after, F9, max(40, x1 - x - 2)), F9, fill=cv.c("text_muted"), anchor="w")

    def _nw_part_device(self, cv, d, x0, x1, y, n):
        cards, way = d["cards"], d["way"]
        self._nw_head(cv, n, bool(cards or way), "In your map device", x0, x1, y,
                      info="Each copy is read once, from your key press.")
        cx, cr = x0 + 72, x1 - 24
        y += 40
        self._nw_keys_line(cv, cx, y, "Hover a waystone or tablet in game, press",
                           ". It lands in the next slot - or pick by hand.", cr)
        y += 24
        y = self._nw_prices(cv, d, cx, cr, y) + 4         # r121 owner: Price each above the waystone and tablets
        sz, gap = 74, 30 if cr - cx > 520 else 18
        next_free = len(cards)
        x = cx
        slots = [("way", way)] + [(i, cards[i] if i < len(cards) else None) for i in range(MM.TABLETS_MAX)]
        for which, c in slots:
            if x + sz > cr:
                x, y = cx, y + sz + 54
            tag = f"nw_slot_{which}"
            kind = "Waystone" if which == "way" else "Tablet"
            if c is None:
                nxt = which == "way" or which == next_free
                self._nw_dashed(cv, x, y, x + sz, y + sz, outline=cv.c("accent") if nxt else None, tags=(tag,))
                cv.text(x + sz / 2, y + sz / 2, "+" if nxt else "", ("Segoe UI", 12), fill=cv.c("text_muted"),
                        anchor="center", tags=(tag,))
                sub = "copy one in" if nxt else "empty"
                if nxt:                                  # (nothing to copy: click it to pick by hand)
                    cv.acts[tag] = lambda w=which: self.mm_new_hand_open(w)
                cv.tips[tag] = f"{kind}: hover it in game and press Ctrl+Alt+C, or pick it by hand." if nxt else \
                    "Only Cities have a 4th tablet slot" if which == MM.TABLETS_MAX - 1 else f"{kind}: empty"
            else:
                b = TH.round_rect(cv, x, y, x + sz, y + sz, 6, fill=cv.c("surface_sunken"),
                                  outline=cv.c("border_light"), tags=(tag,))
                uniq = c.get("unique")                   # (a unique: its own picture, else its base's)
                pics = ([c.get("name")] if uniq else []) + [c["base"]] + \
                    ([MM.unique_tablets().get(c.get("name"))] if uniq else [])
                if not any(cv.icon(p_, x + sz / 2, y + sz / 2, 62, anchor="center", tags=(tag,)) is not None
                           for p_ in pics if p_):
                    cv.text(x + sz / 2, y + sz / 2, cv.fit(c["base"].split()[0], F9, sz - 8), F9,
                            fill=cv.c("text_muted"), anchor="center", tags=(tag,))
                if which == "way":
                    sub = (f"T{c['tier']}" if c.get("tier") else c["base"]) + (" · by hand" if c.get("hand") else "")
                else:
                    sub = c["name"] if uniq else \
                        " · ".join(x_ for x_ in (c["base"].replace(" Tablet", ""), "by hand" if c.get("hand") else
                                                   f"{c['uses']} uses" if c.get("uses") else "") if x_)
                cv.acts[tag] = (lambda w=which: self.mm_new_hand_open(w)) if c.get("hand") else \
                    (lambda w=which: self.mm_new_select(w))
                cv.menus[tag] = lambda X, Y, w=which: self.mm_new_slot_menu(w, X, Y)
                cv.lifts[tag] = [(b, {"outline": cv.c("border_light")}, {"outline": cv.c("text_muted")})]
                cv.tips[tag] = f"{c.get('name') or c['base']} - click: tick its mods · right-click: remove it"
            cv.text(x + sz / 2, y + sz + 14, "★ Unique" if c and c.get("unique") else kind, F9, fill=cv.c("text"),
                    anchor="center", tags=(tag,))
            cv.text(x + sz / 2, y + sz + 33, cv.fit(sub, F9, sz + gap + 10), F9, fill=cv.c("text_muted"),
                    anchor="center", tags=(tag,))
            x += sz + gap
        y += sz + 46
        full = d["way"] is not None and len(cards) >= MM.TABLETS_MAX
        _a, _b = cv.button(cx, y, "Pick by hand ▾", "nw_hand", lambda: self.mm_new_hand_menu("nw_hand"), h=32,
                           enabled=not full, tip="Pick a waystone or tablet by hand: its tier or type, "
                                                 "and its mods." if not full else "Every slot is filled")
        y += 44
        if d.get("city_auto") and "City" in d["maptype"]:
            g = cv.c("good")
            t1 = cv.text(cx, y + 8, f"✓ {MM.TABLETS_MAX} tablets: ", F9, fill=g, anchor="w")
            t2 = cv.text(cv.bbox(t1)[2], y + 8, "City", ("Segoe UI", 9, "bold"), fill=g, anchor="w")
            t3 = cv.text(cv.bbox(t2)[2] + 3, y + 8, "map type ticked for you", F9, fill=g, anchor="w")
            cv.text(cv.bbox(t3)[2] + 4, y + 8, "(only Cities have a 4th slot)", F9, fill=cv.c("text_muted"),
                    anchor="w")
            y += 26
        if d.get("hand"):                                # the by-hand picker, under the slots
            y = self._nw_hand_panel(cv, d, cx, min(cr, cx + HAND_W), y) + 12   # (left, at most 650 px: the mockup)
        which, c = self._mm_new_selected()
        if c is not None:
            if not d.get("hand"):
                y = self._nw_mods_card(cv, which, c, cx, cr, y) + 12
            y = self._nw_made(cv, "waystone" if which == "way" else "tablet", cx, cr, y)
        else:
            y -= 10
        return y

    def _nw_prices(self, cv, d, x0, x1, y):
        """3.4.1 owner: Price each - one row per waystone, tablet and fragment: its name, how many a map uses, the
        author's price, Regex and Trade site. + Fragment ▾ adds one. The app searches nothing."""
        rows = self.mm_new_price_rows()
        self.mm_new_prices_tidy([r[0] for r in rows] + [d["cost_run"], d["profit_hr"]])
        label_y, label_x = y + 8, None                   # r123 owner: the label sits over the price boxes
        y += 24
        for i, (h, kind, name, sub) in enumerate(rows):
            tag = f"nw_pr_{i}"
            got = cv.icon(name if kind == "fragment" else h.get("name") if h.get("unique") else h["base"], x0,
                          y + 19, 28, anchor="w", tags=(tag,))
            tx = x0 + (36 if got is not None else 0)
            bx = x1 + 8
            if kind != "fragment":                       # (r121 owner: fragments have no Regex or Trade site)
                rx, url = self.mm_new_links(h, kind)
                bx, _ = cv.button(x1, y + 2, "Trade site ↗", f"{tag}_t",
                                  lambda u=url: webbrowser.open(u) if u else None, enabled=bool(url), anchor="e",
                                  h=34, tip="Opens its search on the trade site in your browser.")
                bx, _ = cv.button(bx - 8, y + 2, "Regex", f"{tag}_r",
                                  lambda r=rx, n=name: self.mm_item_copy(r, n), enabled=bool(rx), anchor="e", h=34,
                                  tip="Copies its stash search. In game: Ctrl+V in the stash search.")
            box = self.mm_new_price_box(h)
            bw = self.price_box_width(box)               # r122 owner: no empty space beside the currency
            bx -= 8 + bw
            self._nw_place(cv, box, bx, y + 2, bw, 34)
            label_x = bx if label_x is None else min(label_x, bx)
            room = max(40, bx - tx - 12)
            cv.text(tx, y + 11, cv.fit(name, F10, room), F10, fill=cv.c("text"), anchor="w", tags=(tag,))
            cv.text(tx, y + 29, cv.fit(sub, F9, room), F9, fill=cv.c("text_muted"), anchor="w", tags=(tag,))
            if kind == "fragment":
                cv.menus[tag] = lambda X, Y, h=h: self._nw_fragment_menu(h, X, Y)
                cv.tips[tag] = f"{name} - right-click: remove it"
            y += 46
        self._nw_label(cv, x0 if label_x is None else label_x, label_y, "Price each",
                       "What you pay for one. Cost per map adds them up.", "nw_price_i")
        cv.button(x0, y, "+ Fragment ▾", "nw_frag", lambda: self.mm_new_fragment_menu("nw_frag"), h=32,
                  tip="Adds a fragment the strat uses, such as a Breachstone or a pinnacle key.")
        return y + 44

    def _nw_fragment_menu(self, h, x, y):
        from .style import menu_popup
        m = menu_theme(self.root)
        m.add_command(label="Remove it", command=lambda: self.mm_new_remove_fragment(h))
        self.mm_last_menu = m
        try:
            menu_popup(m, x, y)
        except tk.TclError:
            pass
        return m

    def _nw_hand_panel(self, cv, d, x0, x1, y):
        """The by-hand picker, the approved mockup v3: a card under the slots - its picture, title, one line of help
        and ✕; Waystone: TIER (16 squares) and WAYSTONE MODIFIERS · at least (one row each, as a waystone reads);
        Tablet: TYPE chips + ★ Unique ▾, then Prefix 1 / 2, Suffix 1 / 2 (each a list of what this type can roll, with
        its search first) and a min; a footer: what Done puts in, Cancel, Done (the page's one orange button now)."""
        h, nw = d["hand"], self.mm_nw
        way = h["kind"] == "waystone"
        acc = cv.c("accent")
        card = TH.round_rect(cv, x0, y, x1, y + 10, 10, fill=cv.c("surface_raised"), outline=cv.c("border_light"))
        pic = (f"Waystone (Tier {h['tier']})" if h.get("tier") else "Waystone") if way else \
            (h.get("unique") or h.get("ttype") or "Breach Tablet")
        got = cv.icon(pic, x0 + 18, y + 30, 40, anchor="w")
        if got is None and h.get("unique"):
            got = cv.icon(h.get("ttype"), x0 + 18, y + 30, 40, anchor="w")
        tx = x0 + 18 + (54 if got is not None else 0)
        cv.text(tx, y + 20, "Waystone by hand" if way else "Tablet by hand", ("Segoe UI", 12, "bold"),
                fill=cv.c("text_strong"), anchor="w")
        cv.text(tx, y + 40, cv.fit("Nothing to copy? Set the tier and the numbers you aim for." if way else
                                   "Pick the type, then up to 2 prefixes and 2 suffixes. Lists show only what this "
                                   "type can roll.", F9, x1 - tx - 70), F9, fill=cv.c("text_muted"), anchor="w")
        cv.button(x1 - 18, y + 14, "✕", "nw_hand_x", self.mm_new_hand_close, anchor="e", h=36, w=40,
                  tip="Close without adding")
        yy = y + 68
        lx = x0 + 18
        cr = x1 - 18

        def label(text, yy_, extra=None):
            t_ = cv.text(lx, yy_ + 6, text, FB, fill=cv.c("text_muted"), anchor="w")
            if extra:
                cv.text(cv.bbox(t_)[2] + 4, yy_ + 6, extra, F9, fill=cv.c("text_muted"), anchor="w")
            return yy_ + 18
        if way:
            yy = label("TIER", yy)
            sq, g = 32, 4
            x = lx
            for n in range(1, 17):
                if x + sq > cr:
                    x, yy = lx, yy + sq + g
                tag = f"nw_ht_{n}"
                on = h.get("tier") == n
                b = TH.round_rect(cv, x, yy, x + sq, yy + sq, 5, fill=TH.mix(cv.c("surface"), acc, .16) if on
                                  else cv.c("surface"), outline=acc if on else cv.c("border_light"), tags=(tag,))
                cv.text(x + sq / 2, yy + sq / 2, str(n), ("Segoe UI", 9, "bold") if on else F9,
                        fill=cv.c("text_strong") if on else cv.c("text"), anchor="center", tags=(tag,))
                cv.acts[tag] = lambda n=n: self.mm_new_hand_set("tier", n)
                cv.lifts[tag] = [(b, {"outline": acc if on else cv.c("border_light")},
                                  {"outline": acc if on else cv.c("text_muted")})]
                cv.tips[tag] = f"Tier {n}"
                x += sq + g
            yy += sq + 20
            yy = label("WAYSTONE MODIFIERS", yy, "· Min and Max, either can stay empty")
            yy += 4
            for name in MM.hand_props():
                pc = not name.lower().startswith("revives")
                cv.text(lx, yy + 16, f"{name}:", F10, fill=cv.c("text"), anchor="w")
                x = lx + 208
                for k, word in (("hand_props", "to"), ("hand_props_max", None)):
                    e = nw[k][name]
                    try:
                        e.configure(highlightbackground=C["accent"] if self._mm_val(e).strip() else C["line"])
                    except tk.TclError:
                        pass
                    self._nw_place(cv, e, x, yy, 72, 32)
                    x += 72 + 8
                    if pc:
                        cv.text(x, yy + 16, "%", F10, fill=cv.c("text_muted"), anchor="w")
                    x += 16                              # the Max boxes line up, with or without a %
                    if word:
                        cv.text(x, yy + 16, word, F9, fill=cv.c("text_muted"), anchor="w")
                        x += 24
                yy += 38
        else:
            yy = label("TYPE", yy)
            chips = [(b.replace(" Tablet", ""), f"nw_htt_{i}", h.get("ttype") == b and not h.get("unique"),
                      lambda b=b: self.mm_new_hand_set("ttype", b)) for i, b in enumerate(MM.hand_tablet_types())]
            chips.append((("★ " + h["unique"]) if h.get("unique") else "★ Unique ▾", "nw_huniq", bool(h.get("unique")),
                          lambda: self.mm_new_hand_dropdown("unique"),
                          "Every unique tablet, with its picture. A unique has fixed mods, so it's added by name - "
                          "no affix rows."))
            yy = self._nw_chips(cv, lx, cr, yy, chips) + 14
            if h.get("open") == "unique":
                yy = self._nw_hand_list(cv, "unique", lx, cr, yy) + 10
            if h.get("unique"):
                yy = cv.bottom(cv.text(lx, yy + 4, f"★ {h['unique']} · {h.get('ttype') or 'Tablet'} - a unique: its "
                                                   "mods are fixed, it goes in by name.", F9, fill=cv.c("text"),
                                       width=cr - lx), yy + 16) + 10
            elif h.get("ttype"):
                for r, lab in ROWS.items():
                    cv.text(lx, yy + 17, lab.upper(), FB, fill=cv.c("text_muted"), anchor="w")
                    bx0, bx1 = lx + 86, cr - 178
                    tag = f"nw_hrow_{r}"
                    val = h["rows"].get(r)
                    b = TH.round_rect(cv, bx0, yy, bx1, yy + 34, 4, fill=cv.c("surface_sunken"),
                                      outline=acc if h.get("open") == r else cv.c("border_light"), tags=(tag,))
                    shown = "Any - it doesn't matter" if val == ANY else val
                    cv.text(bx0 + 10, yy + 17, cv.fit(shown or ("Pick a prefix…" if r.startswith("p") else
                                                               "Pick a suffix…"), F10, bx1 - bx0 - 36), F10,
                            fill=cv.c("text") if val else cv.c("text_muted"), anchor="w", tags=(tag,))
                    cv.text(bx1 - 12, yy + 17, "▾", F9, fill=cv.c("text_muted"), anchor="center", tags=(tag,))
                    cv.acts[tag] = lambda r=r: self.mm_new_hand_dropdown(r)
                    cv.lifts[tag] = [(b, {"outline": acc if h.get("open") == r else cv.c("border_light")},
                                      {"outline": cv.c("text_muted")})]
                    cv.tips[tag] = val or ("This type's prefixes" if r.startswith("p") else "This type's suffixes")
                    for k, ex in (("hand_rows", cr - 168), ("hand_rows_max", cr - 80)):
                        e = nw[k][r]
                        try:
                            e.configure(highlightbackground=C["accent"] if self._mm_val(e).strip() else C["line"])
                        except tk.TclError:
                            pass
                        if val == ANY:                   # any mod: no number to search for
                            e.var.set("")
                        else:
                            self._nw_place(cv, e, ex, yy, 80, 34)
                    yy += 42
                    if h.get("open") == r:
                        yy = self._nw_hand_list(cv, r, bx0, bx1, yy) + 8
            yy += 4
        cv.create_line(lx, yy, cr, yy, fill=cv.c("border"))
        yy += 12
        ready = self.mm_new_hand_ready()
        d0, _d1 = cv.button(cr, yy, "Done", "nw_hand_done", self.mm_new_hand_done, kind="primary", enabled=bool(ready),
                            anchor="e", h=44, tip="Put it in the slot" if ready else
                            ("Pick its tier first" if way else "Pick its type first"))
        c0, _c1 = cv.button(d0 - 10, yy + 4, "Cancel", "nw_hand_cancel", self.mm_new_hand_close, anchor="e", h=36,
                            tip="Close without adding")
        st = cv.text(lx, yy + 22, self.mm_new_hand_summary(), F9, fill=cv.c("text_muted"), anchor="w",
                     width=max(120, c0 - lx - 24), tags=("nw_hand_sum",))
        yy = max(yy + 44, cv.bottom(st, yy + 30)) + 16
        cv.coords(card, *_rr_points(x0, y, x1, yy, 10))
        return yy

    def _nw_hand_list(self, cv, row, x0, x1, y):
        """A searchable list (its search box first): a row's mods, or every unique tablet with its picture."""
        nw = self.mm_nw
        box = TH.round_rect(cv, x0, y, x1, y + 10, 6, fill=cv.c("surface"), outline=cv.c("border_light"))
        self._nw_place(cv, nw["hand_q"], x0 + 8, y + 8, min(320, x1 - x0 - 16), 32)
        yy = y + 46
        opts = self._mm_hand_options(row)
        uniq = row == "unique"
        if not uniq:
            q = self._mm_val(nw["hand_q"]).strip().lower()
            opts = ([ANY] if not q or q in ANY.lower() else []) + [m for m in opts if m != ANY]
            if self.mm_nd["hand"]["rows"].get(row):
                opts = [""] + opts                           # (none: empties the row)
        tablets = MM.unique_tablets() if uniq else {}
        for i, m in enumerate(opts):                     # (every one: Visions of Paradise was past the 8th)
            tag = f"nw_hopt_{row}_{i}"
            b = TH.round_rect(cv, x0 + 6, yy, x1 - 6, yy + (32 if uniq else 28), 4, fill=cv.c("surface_raised"),
                              outline="", tags=(tag,))
            tx = x0 + 16
            if uniq:
                if cv.icon(m, tx, yy + 16, 24, anchor="w", tags=(tag,)) is not None or \
                        cv.icon(tablets.get(m), tx, yy + 16, 24, anchor="w", tags=(tag,)) is not None:
                    tx += 32
                t_ = cv.text(tx, yy + 16, m, F10, fill=cv.c("text"), anchor="w", tags=(tag,))
                cv.text(cv.bbox(t_)[2] + 8, yy + 16, tablets.get(m, ""), F9, fill=cv.c("text_muted"), anchor="w",
                        tags=(tag,))
            else:
                word = "Any - it doesn't matter" if m == ANY else (m or "- none -")
                cv.text(tx, yy + 14, cv.fit(word, F9, x1 - x0 - 40), F9,
                        fill=cv.c("text") if m else cv.c("text_muted"), anchor="w", tags=(tag,))
            cv.acts[tag] = lambda m=m: self.mm_new_hand_choose(row, m)
            cv.lifts[tag] = [(b, {"outline": ""}, {"outline": cv.c("text_muted")})]
            cv.tips[tag] = ("Any mod can be here - it isn't searched for" if m == ANY else m or "Empty this row")
            yy += (35 if uniq else 31)
        if not opts:
            yy = cv.bottom(cv.text(x0 + 12, yy + 2, "Nothing matches.", F9, fill=cv.c("text_muted")), yy + 14) + 6
        yy += 6
        cv.coords(box, *_rr_points(x0, y, x1, yy, 6))
        return yy

    def _nw_mods_card(self, cv, which, c, x0, x1, y):
        """The picked copy: its picture and name, and its mods as toggles - tick the ones that matter."""
        card = TH.round_rect(cv, x0, y, x1, y + 10, 8, fill=cv.c("surface"), outline=cv.c("border"))
        uniq = c.get("unique")
        got = (cv.icon(c.get("name"), x0 + 16, y + 26, 26, anchor="w") if uniq else None)
        if got is None:
            got = cv.icon(c["base"], x0 + 16, y + 26, 26, anchor="w")
        tx = x0 + 16 + (36 if got is not None else 0)
        t = cv.text(tx, y + 26, c.get("name") or c["base"], ("Segoe UI", 10, "bold"), fill=cv.c("text_strong"),
                    anchor="w")
        cv.text(cv.bbox(t)[2] + 4, y + 26, f"· ★ unique {c['base']}" if uniq else "· tick the mods that matter", F9,
                fill=cv.c("text_muted"), anchor="w")
        yy = y + 46
        if uniq:
            yy = cv.bottom(cv.text(x0 + 16, yy, "A unique: its mods are fixed - searched by its name.", F9,
                                   fill=cv.c("text_muted")), yy + 14) + 12
        elif not c["mods"]:
            yy = cv.bottom(cv.text(x0 + 16, yy, f"No mods - a white {c['kind']}: searched by its base.", F9,
                                   fill=cv.c("text_muted")), yy + 14) + 12
        else:
            chips = [(cv.fit(m, F10, x1 - x0 - 80), f"nw_m_{which}_{i}", m in c["ticked"],
                      lambda m=m: self.mm_new_tick(which, m), m) for i, m in enumerate(c["mods"])]
            yy = self._nw_chips(cv, x0 + 16, x1 - 16, yy, chips) + 14
        cv.coords(card, *_rr_points(x0, y, x1, yy, 8))
        return yy

    def _nw_made(self, cv, kind, x0, x1, y):
        """Made for you: the stash regex (Copy regex) and the Trade Site search for the ticked mods."""
        m = self.mm_new_made(kind)
        box = self._nw_dashed(cv, x0, y, x1, y + 10)
        yy = y + 12
        lab = cv.text(x0 + 12, yy + 18, "MADE FOR YOU", FB, fill=cv.c("text_muted"), anchor="w")
        rx0 = cv.bbox(lab)[2] + 10
        b1 = cv.tw("Copy regex", F10) + 32
        b2 = cv.tw("Trade Site ↗", F10) + 32
        room = x1 - 12 - rx0 - b1 - b2 - 16
        text = m["regex"] or ("tick a mod above" if (self.mm_nd["cards"] if kind == "tablet" else self.mm_nd["way"])
                              else "copy one first")
        font = ("Consolas", 9) if m["regex"] else F9
        rw = min(max(80, room), cv.tw(text, font) + 18)
        if room < 80:                                    # (narrow: the buttons go under it)
            rw = x1 - 12 - rx0
        TH.round_rect(cv, rx0, yy + 4, rx0 + rw, yy + 32, 4, fill=cv.c("surface_raised"), outline="")
        cv.text(rx0 + 9, yy + 18, cv.fit(text, font, rw - 18), font,
                fill=cv.c("text") if m["regex"] else cv.c("text_muted"), anchor="w", tags=(f"nw_rx_{kind}",))
        if m["regex"]:
            cv.tips[f"nw_rx_{kind}"] = m["regex"]
        if room < 80:
            yy += 42
            bx = x0 + 12
        else:
            bx = rx0 + rw + 8
        _a, bx = cv.button(bx, yy, "Copy regex", f"nw_copy_{kind}", lambda: self.mm_new_copy(kind),
                           enabled=bool(m["regex"]), h=36,
                           tip="Copy the stash search. In game: Ctrl+V in the stash search." if m["regex"]
                           else "Tick a mod first")
        cv.button(bx + 8, yy, "Trade Site ↗", f"nw_trade_{kind}", lambda: self.mm_new_trade(kind),
                  enabled=bool(m["url"]), h=36,
                  tip="Opens the trade site in your browser: " + (m["caption"] or "copy one first"))
        yy += 36 + 12
        cv.coords(box, *_rr_points(x0, y, x1, yy, 8))
        return yy

    # ---- 3 Atlas master (one master at a time, its 12 choices in the game's 3 × 4 grid)
    def _nw_part_masters(self, cv, d, x0, x1, y, n):
        """3 · Atlas master: the master list, its 12 choices as squares in the game's grid, the picks (mockup v3)."""
        cur, picks = MM.master_of(d["masters"])
        none = bool(d.get("no_master"))
        self._nw_head(cv, n, bool(picks) or none, "Atlas master", x0, x1, y,
                      note=f"optional · one master, up to {MM.MASTER_PICKS} picks")
        cx, cr = x0 + 72, x1 - 24
        px0 = x0 + 24                                    # (the panel spans the part, as the mockup: list | grid | details)
        y += 42
        y = self._nw_chips(cv, cx, cr, y, [("No atlas master needed", "nw_nomaster", none, self.mm_new_no_master,
                                            "This strat works with any master, or none" if not none else
                                            "Show the masters again")]) + 12
        if none:
            return cv.bottom(cv.text(cx, y, "This strat works without an atlas master.", F9,
                                     fill=cv.c("text_muted")), y + 14) + 8
        tab = d.get("mtab") or cur or next(iter(MM.MASTERS))
        if cur and cur != tab and picks:                 # ticking here switches the strat's master: said first
            note = (f"Your strat uses {cur} ({len(picks)} pick{'s' if len(picks) != 1 else ''}). Ticking one here "
                    f"switches it to {tab} and clears those.")
            y = cv.bottom(cv.text(cx, y, "! " + note, F9, fill=cv.c("warn", "text"), width=cr - cx,
                                  tags=("nw_mswitch",)), y + 16) + 10
        return self._mm_atlas_panel(cv, px0, cr, y, cur, picks, tab,
                                    {"tab": self.mm_new_master_tab, "pick": self.mm_new_master,
                                     "clear": self.mm_new_masters_clear})

    def _nw_part_trees(self, cv, d, x0, x1, y, n):
        """Atlas Tree: every mechanic tree, the strat's own first; a click takes or drops a node, in place."""
        from .ui import atlastree as AV
        self._nw_tree_mark = (n, x0 + 38, y + 12)
        self._nw_head(cv, n, any(d["trees"].values()), AV.TITLE, x0, x1, y, note="optional", tags=("nw_tree_mark",))
        self._nw_genesis_button(cv, d, x1 - 24, y)
        return AV.tree_panel(cv, x0 + 24, x1 - 24, y + 42, AT.editor_keys(d["mechs"]), d["trees"], d["ttab"],
                             self.mm_new_tree_tab, pick=self.mm_new_tree_pick, tag="nwt",
                             clear=self.mm_new_tree_clear, changed=lambda: self.mm_new_tree_changed(cv))

    def _nw_genesis_button(self, cv, d, x1, y):
        """A Breach strat: Genesis Tree at the part's right, opening its window for picking."""
        from .core import genesistree as GT
        from .ui import genesis_window as GW
        if not GT.farms_it(d["mechs"]) and not d.get("genesis"):
            return
        cv.button(x1, y - 6, GW.TITLE, "nw_genesis", lambda: self.mm_new_genesis_open(cv), h=36, anchor="e",
                  tip=GW.BUTTON_TIP, icon="tree")                 # r191 owner: more obvious

    def mm_new_genesis_open(self, cv):
        """The Genesis Tree window for picking; its picks go on the strat being made."""
        from .core import genesistree as GT
        from .ui import genesis_window as GW
        d = self.mm_nd
        tree = GT.load()

        def pick(nid):
            ids, taken = GT.toggle(d.get("genesis") or [], nid, tree)
            if taken is None:
                return None
            d["genesis"] = ids
            return ids

        def changed(ids):
            d["genesis"] = list(ids)
        self.mm_genesis_win = GW.open_window(self, cv, d.get("genesis") or [], pick=pick, changed=changed)
        return self.mm_genesis_win

    def mm_new_tree_tab(self, key):
        self.mm_nd["ttab"] = key

    def mm_new_tree_clear(self, key):
        """Clear picks on one tree. -> the node ids it dropped."""
        d = self.mm_nd
        dropped = list(d["trees"].get(key) or [])
        d["trees"] = {k: v for k, v in d["trees"].items() if k != key}
        return dropped

    def _nw_tree_parts_line(self):
        d = self.mm_nd
        n = sum(len(v) for v in d["trees"].values())
        return n > 0, f"Atlas Tree · {n} node{'s' if n != 1 else ''} · optional"

    def mm_new_tree_changed(self, cv):
        """After a pick or Clear picks: the part's mark and its Parts line, in place."""
        n, cx, cy = self._nw_tree_mark
        cv.delete("nw_tree_mark")
        done, word = self._nw_tree_parts_line()
        self._nw_mark(cv, n, done, cx, cy, ("nw_tree_mark",))
        for i in cv.find_withtag("nw_parts_tree"):
            cv.itemconfigure(i, text=("✓ " if done else "○ ") + word, fill=cv.c("good") if done else cv.c("text_muted"))

    def mm_new_tree_pick(self, key, nid):
        """Take or drop one node of a tree. -> that tree's ids now, or None when nothing changed."""
        d = self.mm_nd
        tree = AT.load(key)
        if tree is None:
            return None
        d["trees"], taken = AT.toggle(d["trees"], key, nid, tree)
        d["ttab"] = key
        return None if taken is None else list(d["trees"].get(key) or [])

    # ---- 4 How it goes
    def _nw_part_how(self, cv, d, x0, x1, y, n):
        f = self.mm_new_fields()
        self._nw_head(cv, n, bool(f["steps"]), "How it goes", x0, x1, y)
        cx, cr = x0 + 72, x1 - 24
        y += 42
        steps = self.mm_nw["steps"]
        for i, e in enumerate(steps, 1):
            ccx = cx + 10
            if i < len(steps):
                cv.create_line(ccx, y + 18, ccx, y + 54, fill=cv.c("border"))
            cv.create_oval(ccx - 9, y + 1, ccx + 9, y + 19, fill=cv.c("surface_high"), outline="")
            cv.text(ccx, y + 10, str(i), ("Segoe UI", 8), fill=cv.c("text_muted"), anchor="center")  # token-ok
            self._nw_place(cv, e, cx + 30, y, cr - cx - 30, 38)
            y += 54
        y += 10

        def loot(ix, yy):
            x, h = ix, 38
            for i, item in enumerate(d["loot"]):
                w = 34 + cv.tw(item + " ✕", F10) + 14
                if x > ix and x + w > cr:
                    x, yy = ix, yy + h + 7
                tag = f"nw_loot_{i}"
                b = TH.round_rect(cv, x, yy, x + w, yy + h, h // 2 - 1, fill=cv.c("surface"),
                                  outline=cv.c("border_light"), tags=(tag,))
                if cv.icon(item, x + 8, yy + h / 2, 20, anchor="w", tags=(tag,)) is None:
                    cv.create_oval(x + 7, yy + 9, x + 27, yy + 29, fill=cv.c("surface_high"), outline="", tags=(tag,))
                cv.text(x + 34, yy + h / 2, item + " ✕", F10, fill=cv.c("text"), anchor="w", tags=(tag,))
                cv.acts[tag] = lambda it=item: self.mm_new_loot_remove(it)
                cv.lifts[tag] = [(b, {"outline": cv.c("border_light")}, {"outline": cv.c("text_muted")})]
                cv.tips[tag] = f"Remove {item}"
                x += w + 7
            if x > ix and x + 200 > cr:
                x, yy = ix, yy + h + 7
            self._nw_place(cv, self.mm_nw["loot"], x, yy, min(200, cr - x), h)
            return yy + h
        return self._nw_row(cv, cx, cr, y, "Loot to sell", loot, mid=19)

    # ---- 5 Notes
    def _nw_part_notes(self, cv, d, x0, x1, y, n):
        f = self.mm_new_fields()
        self._nw_head(cv, n, bool(f["tips"] or f["risks"] or f["source"]), "Notes", x0, x1, y, note="optional")
        cx, cr = x0 + 72, x1 - 24
        y += 42
        nw = self.mm_nw
        for key, label in (("tips", "Tips"), ("risks", "Risks"), ("source", "Source")):
            w = nw[key]
            rows = max(1, min(4, len(self._mm_val(w).split("\n")))) if isinstance(w, tk.Text) else 1
            h = 38 if rows == 1 else 20 * rows + 18
            if isinstance(w, tk.Text):
                try:
                    w.configure(height=rows)
                except tk.TclError:
                    pass

            def put(ix, yy, w=w, h=h):
                self._nw_place(cv, w, ix, yy, cr - ix, h)
                return yy + h
            y = self._nw_row(cv, cx, cr, y, label, put, mid=19) + 16
            if key == "source" and not SL.source_ok(self._mm_val(w)):
                y = cv.bottom(cv.text(self._nw_cols(cx, cr)[1], y - 10, SL.MESSAGE, F9, fill=cv.c("bad"), anchor="nw",
                                      tags=("nw_src_bad",)), y) + 14
        return y - 16

    # ---- 7 Cost per run: r191 owner, for content that takes no waystone or tablet, and the author's Profit Per Hour
    def _nw_part_cost(self, cv, d, x0, x1, y, n):
        done, _w = self._nw_line_cost()
        self._nw_head(cv, n, done, "Cost per run", x0, x1, y, note="optional")
        cx, cr = x0 + 72, x1 - 24
        y += 42
        for key, label in (("cost_run", "Cost per run"), ("profit_hr", MM.PROFIT_PER_HOUR)):
            box = self.mm_new_price_box(d[key])
            bw = self.price_box_width(box)

            def put(ix, yy, box=box, bw=bw):
                self._nw_place(cv, box, ix, yy, bw, 34)
                return yy + 34
            y = self._nw_row(cv, cx, cr, y, label, put, mid=17) + 16
        return y - 16

    # ---- the bottom: Cancel · Needs · Save strat
    def _nw_bottom(self, cv, d, x0, x1, y):
        cv.create_line(x0 + 24, y, x1 - 24, y, fill=cv.c("border"))
        y += 20
        miss = self.mm_new_missing()
        busy = bool(d.get("hand"))                       # (a picker is open: its Done is the orange button)
        label = "Send suggestion" if d["suggest"] else "Save strat"
        cv.button(x0 + 24, y + 4, "Cancel", "nw_cancel", self.mm_new_close, h=38, tip="Back without saving")
        sx0, _sx1 = cv.button(x1 - 24, y, label, "nw_save", self.mm_new_save, kind="primary",
                              enabled=not miss and not busy, anchor="e", h=44,
                              tip=PICKER_BUSY if busy else ("Needs: " + ", ".join(miss)) if miss else
                              ("Saves it to Mine, on this PC until you post it" if not d.get("post") else
                               "Saves it on the community board"))
        msg = d.get("msg")
        if busy:
            text, role = PICKER_BUSY, "text_muted"
        elif msg:
            text, role = msg
        elif miss:
            text, role = "Needs: " + ", ".join(miss), "text_muted"
        else:
            text, role = "✓ Ready", "good"
        cv.text(sx0 - 12, y + 22, cv.fit(text, F9, max(60, sx0 - x0 - 140)), F9, fill=cv.c(role), anchor="e",
                tags=("nw_needs",))
        return y + 44 + 22

    # ---- each part's line in Parts: (done?, words)
    def _nw_line_what(self):
        f, miss = self.mm_new_fields(), self.mm_new_missing()
        return bool(f["name"]) and not ({"a mechanic", "a boss"} & set(miss)), "What you farm"

    def _nw_line_device(self):
        d = self.mm_nd
        n_t = len(d["cards"])
        return bool(d["cards"] or d["way"]), f"Map device · {n_t} tablet{'s' if n_t != 1 else ''}"

    def _nw_line_masters(self):
        d = self.mm_nd
        _cur, picks = MM.master_of(d["masters"])
        return (bool(picks) or bool(d.get("no_master")), "Atlas master · none needed" if d.get("no_master") else
                f"Atlas master · {len(picks)} of {MM.MASTER_PICKS} (optional)")

    def _nw_line_trees(self):
        return self._nw_tree_parts_line()

    def _nw_line_how(self):
        f = self.mm_new_fields()
        return bool(f["steps"]), f"How it goes · {len(f['steps'])} step{'s' if len(f['steps']) != 1 else ''}"

    def _nw_line_notes(self):
        f = self.mm_new_fields()
        return bool(f["tips"] or f["risks"] or f["source"]), "Notes (optional)"

    def _nw_line_cost(self):
        d = self.mm_nd
        ok = bool((d.get("cost_run") or {}).get("est") or (d.get("profit_hr") or {}).get("est"))
        return ok, "Cost per run · optional"

    # ---- the side panel: How it shows in Find, Cost per map, Parts
    def _nw_side(self, cv, d, x0, x1, y, cols=1):
        parts = (self._nw_side_find, self._nw_side_cost, self._nw_side_check)
        if cols == 1:
            for p in parts:
                y = p(cv, d, x0, x1, y) + 12
            return y - 12
        gap = 12
        cw = (x1 - x0 - gap) / 2
        for r in range(0, len(parts), 2):
            ys = [p(cv, d, x0 + j * (cw + gap), x0 + j * (cw + gap) + cw, y) for j, p in enumerate(parts[r:r + 2])]
            y = max(ys) + gap
        return y - gap

    def _nw_side_box(self, cv, x0, x1, y, title, info=None, tag=None):
        card = cv.card(x0, y, x1, y + 10, None, lift=False)
        t = cv.text(x0 + 16, y + 22, title.upper(), FB, fill=cv.c("text_muted"), anchor="w")
        if info:
            cv.info(cv.bbox(t)[2] + 6, y + 22, tag, info)
        return card, y + 40

    def _nw_side_find(self, cv, d, x0, x1, y):
        card, yy = self._nw_side_box(cv, x0, x1, y, "How it shows in Find")
        f = self.mm_new_fields()
        typ = self.mm_new_type()
        s = {"type": typ or "", "category": d["cat"], "tags": ([d["budget"]] if d["budget"] else []) + d["mechs"]}
        TH.round_rect(cv, x0 + 12, yy, x1 - 12, yy + 62, 6, fill=cv.c("surface_raised"), outline="")
        got = cv.icon(MM.tablet_of(s), x0 + 24, yy + 31, 34, anchor="w")
        tx = x0 + 24 + (44 if got is not None else 0)
        room = x1 - 22 - tx
        cv.text(tx, yy + 19, cv.fit(f["name"] or "Your strat's name", ("Segoe UI", 10, "bold"), room),
                ("Segoe UI", 10, "bold"), fill=cv.c("text_strong") if f["name"] else cv.c("text_muted"), anchor="w")
        x = tx
        main = d["mechs"][0] if d["mechs"] else (typ if typ else None)
        if main:
            x = self._mm_mech_chip(cv, tx, yy + 31, {"type": main, "category": d["cat"], "tags": d["mechs"]}) \
                if cv.tw(main, F9) + 40 < room else x
        b = d["budget"]
        if b and x + cv.tw(b, F9) + 24 < tx + room:
            cv.chip(x + 6, yy + 31, b)
        yy += 62 + 14
        cv.coords(card, *_rr_points(x0, y, x1, yy, R))
        return yy

    def _nw_side_cost(self, cv, d, x0, x1, y):
        cost, _busy = self.mm_new_cost()
        how = cost["how"] if cost else "The prices you type under Price each, added up for one map."
        card, yy = self._nw_side_box(cv, x0, x1, y, "Cost per map", how, "nw_cost_i")
        num = (TH.head_font(None, "num"), 20)
        cv.text(x0 + 16, yy - 2, f"{MM.short_div(cost['value'])} div" if cost else "—", num, fill=cv.c("text_strong"),
                tags=("nw_cost",))
        yy += 38
        if cost:
            line = cost["sum"]
            cv.tips["nw_cost"] = cost["how"]
        else:
            line = "Type a price for each item under Price each."
        yy = cv.bottom(cv.text(x0 + 16, yy, line, F9, fill=cv.c("text_muted"), width=x1 - x0 - 32), yy + 14) + 8
        yy += 8
        cv.coords(card, *_rr_points(x0, y, x1, yy, R))
        return yy

    def _nw_side_check(self, cv, d, x0, x1, y):
        card, yy = self._nw_side_box(cv, x0, x1, y, "Parts")
        rows = [getattr(self, "_nw_line_" + k)() for k in SP.part_keys()]
        for ok, word in rows:
            cv.text(x0 + 16, yy + 6, ("✓ " if ok else "○ ") + word, F9,
                    fill=cv.c("good") if ok else cv.c("text") if "optional" not in word else cv.c("text_muted"),
                    anchor="w", tags=("nw_parts_tree",) if word.startswith("Atlas Tree") else ())
            yy += 24
        yy += 6
        cv.coords(card, *_rr_points(x0, y, x1, yy, R))
        return yy
