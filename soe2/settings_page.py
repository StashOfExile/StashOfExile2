"""Settings (2.117.0: out of app.py - the window, its tabs and every switch on them; split as the app grew).

The App mixes this in (app.py: class App(..., SettingsPage)). Methods only - state lives on the App.
Part of StashOfExile2 (see the launcher's VERSION HISTORY)."""
import os
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import ttk
from .overlaywin import OPACITY_DEFAULT
from . import buglog
from .config import (
    AGE_OPTIONS, APP_VERSION, pretty_version, DATA_DIR, load_json, P,
    save_json, SETTINGS, STATUS_OPTIONS, DEFAULTS,
)
from .inplace import set_cfg
from .style import C, MONO, SegBook, KeyCapture, Tooltip, autowrap, shown_while
from .ui.dropdown import dropdown
from .ui.sortable import sortable
from .chrome import section as chrome_section
from .ui import fieldmark


# 2.125.5: two choices, as on Price Checks. Drawer build: each names one place - "In the app" (the Drawer or your full
# window opens quietly on Price Checks) or "Price check overlay" (the card over the game). Stored as before.
UNMATCHED_NOT_LISTED = "Not on the trade site's filter list"      # 3.4.0: Unmatched mods, no exact match
UNMATCHED_SHARED = "Shared"                                 # r188 owner: safe to clear, the board has it
UNMATCHED_WAITING = "Not shared yet"                         # sharing is on: it goes with the next hourly batch
UNMATCHED_NOT_SHARED = "Not shared"                          # sharing is off, or the line has nothing to share
PC_SHOW = {"both": "Price check overlay", "front": "In the app only"}




def hk_clash_text(what, clash):
    """A key row's words: a clash gets a mark and a word as well as the red (never color alone)."""
    return f"⚠ {what} - same key as another" if clash else what

class SettingsPage:
    """Settings › every tab, and their handlers."""

    def build_pc_settings(self, section):
        """2.59.0: every price check setting in one place (it was spread over the Price checks toolbar, General, the
        Stash tab row and Wealth). Changes save immediately."""
        from .pricefmt import PRICE_UNITS
        P2 = C["panel2"]
        self.pc_vars()
        lab = dict(bg=P2, fg=C["text"])

        def combo(row, var, values, cmd, width):
            return dropdown(row, var, values, width=width,
                            on_pick=lambda _v: (cmd(), self.root.after(20, self.root.focus_set)))

        # 2.123.0 (UX pass 3, p1, feedback: separate the settings that apply to all price checks, to bulk price
        # checks and to regular price checks): three groups, each saying which pages it changes.
        # What isn't price checking moved out (Account -> General; Fine tuning's rows went to their group).
        PC, BP, CARD = "Price Checks", "Bulk Pricing", "Overlay"      # (2.125.5: was "Card over the game")
        self.set_anchors["pc_all"] = self.settings_group("Price checking", "ALL PRICE CHECKS", top=True,
                                                         used=(PC, BP, CARD))
        row = section("Price checking", "Listings to price from", "Which trade listings count. Older listings are often "
                                                                   "stale or from players who are gone. New items use a "
                                                                   "change immediately; Search again refreshes one.")
        tk.Label(row, text="Listings", **lab).pack(side="left", padx=(0, 8))
        combo(row, self.status_var, [l for l, _ in STATUS_OPTIONS], self.on_listing_rules, 22).pack(side="left")
        tk.Label(row, text="Listed within", **lab).pack(side="left", padx=(16, 8))
        combo(row, self.age_var, [a[0] for a in AGE_OPTIONS], self.on_listing_rules, 10).pack(side="left")
        # 2.125.5 (feedback: they added nothing): no Valuable mods amount - the app's own (GOOD_DIV)
        # 2.125.6 (feedback): Prices in joins "How searches are made", now called Search Options; the Mod Book's
        # re-check and background learning rows are gone from Settings (the app's own behavior - players would not
        # know what they mean)
        row = section("Price checking", "Search Options", "The currency prices show in, how close to your item's "
                                                          "rolls a search asks for, and how many listings a price "
                                                          "needs.")
        pr = tk.Frame(row, bg=P2)
        pr.pack(fill="x", pady=(0, 8))
        tk.Label(pr, text="Prices in", **lab).pack(side="left", padx=(0, 8))
        combo(pr, self.unit_var, [t for _k, t in PRICE_UNITS], self.on_price_unit, 22).pack(side="left")
        tk.Label(pr, text="Price Checks, Bulk Pricing, Wealth, Market Insights, the timer", bg=P2, fg=C["muted"],
                 font=("Segoe UI", 9)).pack(side="left", padx=(12, 0))
        self.build_fine_tuning(row, keys=("range_factor", "min_results", "spread_warn"))

        from .overlay import key_label
        pck = key_label(SETTINGS.get("pc_key") or "Ctrl+D")
        self.set_anchors["pc_single"] = self.settings_group("Price checking", f"SINGLE PRICE CHECKS · {pck.upper()}",
                                                            used=(PC, CARD))
        row = section("Price checking", "Where the price shows", "Hover an item in game and press your price check "
                                                                  "key. In the app only: the Drawer opens on Price Checks, "
                                                                  "the game keeps the keyboard. Price check overlay: a "
                                                                  "card on the Overlay.")
        self.pc_set_vars = getattr(self, "pc_set_vars", None) or {}
        self.pc_set_vars["pc_popup"] = self.pc_pop_var()
        tk.Label(row, text=f"{pck} shows it", **lab).pack(side="left", padx=(0, 8))
        from .style import SegBar
        self.pc_show_var = tk.StringVar(value=PC_SHOW.get(self.pc_show_get(), "In the app only"))
        self.pc_show_seg = SegBar(row, list(self.PC_WHERE), value=self.pc_show_var.get(), size=9, pad=(12, 4),
                                  command=lambda v: (self.pc_show_var.set(v), self._pc_where_pick(v)))
        self.pc_show_seg.pack(side="left")
        self.pc_set_vars["pc_show"] = self.pc_show_var

        def follow():                                     # (Price Checks' own switch and the overlay's ⚙ set it too)
            v = PC_SHOW.get(self.pc_show_get(), "In the app only")
            try:
                self.pc_show_var.set(v)
                self.pc_show_seg.pick(v, notify=False)
            except (tk.TclError, AttributeError):
                pass
        self.pc_pop_var().trace_add("write", lambda *_a: self.root.after_idle(follow))
        v = tk.BooleanVar(value=bool(SETTINGS.get("pc_art", True)))
        self.pc_set_vars["pc_art"] = v
        ttk.Checkbutton(row, text="Show the items' pictures", variable=v, style="Card.TCheckbutton",
                        command=lambda: (SETTINGS.__setitem__("pc_art", bool(v.get())),
                                         save_json("settings.json", SETTINGS))).pack(side="left", padx=(16, 0))
        v2 = tk.BooleanVar(value=bool(SETTINGS.get("pc_sound", True)))
        self.pc_set_vars["pc_sound"] = v2
        ttk.Checkbutton(row, text="Play a sound when a price check finishes", variable=v2, style="Card.TCheckbutton",
                        command=lambda: (SETTINGS.__setitem__("pc_sound", bool(v2.get())),
                                         save_json("settings.json", SETTINGS))).pack(side="left", padx=(16, 0))
        from .style import flowify
        flowify(row)                                      # i0502: the tick boxes wrap in the Drawer, never cut off
        # 2.125.5 (feedback): the overlay's close key lives on Keys only (it was shown here too)
        # 2.131.2 (feedback: asking to rate mods needs an opt-in): off until you say
        row = section("Price checking", "Mods you haven't rated", "Your ratings tune every price check of items like "
                                                                  "it. Off until you turn it on.")
        self.ask_unrated_var = getattr(self, "ask_unrated_var", None) or tk.BooleanVar(
            value=bool(SETTINGS.get("ask_unrated")))
        ttk.Checkbutton(row, text="Ask me about mods I haven't rated", variable=self.ask_unrated_var,
                        style="Card.TCheckbutton",
                        command=lambda: self.ask_unrated_set(bool(self.ask_unrated_var.get()))).pack(side="left")
        tk.Label(row, text="A price check asks you to grade one such mod, S to F, as in Mod Lab.", bg=P2,
                 fg=C["muted"], font=("Segoe UI", 9)).pack(side="left", padx=(12, 0))

        self.set_anchors["pc_bulk"] = self.settings_group("Price checking", "BULK PRICING · CTRL+ALT+C", used=(BP,))
        # 2.125.5 (feedback: they added nothing or did not work): no Skip cheap items - every item is searched
        row = section("Price checking", "The list", "What happens in Bulk Pricing's list as items are priced.")
        ttk.Checkbutton(row, text="Play a sound when Bulk Pricing finishes", variable=self.snd_var,
                        command=self.on_toggles).pack(side="left")
        ttk.Checkbutton(row, text="Copy an item's name when I click it", variable=self.copy_var,
                        command=self.on_toggles).pack(side="left", padx=(16, 0))
        row = section("Price checking", "Copy marker", "After Ctrl+Alt+C, a small + shows where your mouse was, so you "
                                                       "can see which items you've already copied. It only draws on the "
                                                       "screen: nothing is sent to the game.")
        self.mark_var = tk.BooleanVar(value=SETTINGS.get("copy_marker", True))
        ttk.Checkbutton(row, text="Mark where I pressed Ctrl+Alt+C", variable=self.mark_var,
                        command=self.on_copy_marker).pack(side="left")
        mf = self.mark_more = tk.Frame(row, bg=P2)
        mf.pack(side="left")
        tk.Label(mf, text="for", **lab).pack(side="left", padx=(16, 4))
        self.mark_secs = tk.StringVar(value=str(SETTINGS.get("copy_marker_secs", 10)))
        sp = fieldmark.nolinks(
            ttk.Spinbox(mf, from_=1, to=600, textvariable=self.mark_secs, width=5, command=self.on_copy_marker))
        sp.pack(side="left")
        sp.bind("<FocusOut>", lambda e: self.on_copy_marker())
        tk.Label(mf, text="seconds", **lab).pack(side="left", padx=(4, 16))
        self.mark_hold = tk.BooleanVar(value=bool(SETTINGS.get("copy_marker_hold")))
        ttk.Checkbutton(mf, text="Keep them until I double-tap Esc", variable=self.mark_hold,
                        command=self.on_copy_marker).pack(side="left")
        shown_while(self.mark_var, mf)
        # 2.125.6 (feedback): no Shortcuts (skip a search the Mod Book agrees on / the model prices by itself) - off

    def settings_group(self, page, text, top=False, used=()):
        """2.120.0 (UX pass 2: hierarchy): a group title over the sections that belong together - brighter and bigger
        than a section's note, with a rule to the edge, so a long tab reads as a few groups. -> the frame.
        used (2.123.0): the pages its settings change, as chips after the title ("Changes: Price Checks · ...")."""
        f = tk.Frame(self.settings_pages[page][1], bg=C["panel"], highlightthickness=1,
                     highlightbackground=C["panel"])
        f.pack(fill="x", pady=((2 if top else 14), 6))
        tk.Label(f, text=text, bg=C["panel"], fg=C["text"], font=("Segoe UI", 10, "bold"), anchor="w").pack(side="left")
        if used:
            tk.Label(f, text="changes", bg=C["panel"], fg=C["muted"], font=("Segoe UI", 9)).pack(side="left", padx=(12, 4))
            for u in used:
                tk.Label(f, text=u, bg=C["panel2"], fg=C["text"], font=("Segoe UI", 9), padx=8, pady=1,
                         highlightthickness=1, highlightbackground=C["line"]).pack(side="left", padx=(0, 4))
        tk.Frame(f, bg=C["line"], height=1).pack(side="left", fill="x", expand=True, padx=(8, 0))
        f.section_title = text                              # (settings_open lights the group's title row)
        return f

    def pc_show_get(self):
        """Where your price check key shows the price: over / front / behind / off (from the three old switches)."""
        if not SETTINGS.get("pc_ctrl_c", True):
            return "off"
        if SETTINGS.get("pc_popup", False):
            return "both"                                  # 2.123.3: the card always comes with the app
        return "front"                                     # (2.125.5: "behind the game" is gone)

    def on_pc_show(self):
        self.pc_show_set(next((k for k, t in PC_SHOW.items() if t == self.pc_show_var.get()), "front"))

    def pc_show_set(self, k):
        """Where your price check key shows the price (over / front / behind / off) - one setting; Settings, the
        Price Checks row and the card's ⚙ all set it here and follow it."""
        SETTINGS["pc_ctrl_c"] = k != "off"
        if k != "off":
            SETTINGS["pc_popup"] = k in ("over", "both")
            SETTINGS["pc_both"] = SETTINGS["pc_popup"]       # 2.123.3: the mirror (the Price check overlay)
            if k not in ("over", "both"):
                SETTINGS["pc_front"] = k == "front"
        save_json("settings.json", SETTINGS)
        if bool(self.pc_pop_var().get()) != bool(SETTINGS.get("pc_popup")):
            self.pc_pop_var().set(bool(SETTINGS.get("pc_popup")))
        if not SETTINGS.get("pc_popup"):
            self.pcpop_close()
        var = getattr(self, "pc_show_var", None)
        if var is not None and var.get() != PC_SHOW.get(self.pc_show_get(), "In the app only"):
            var.set(PC_SHOW.get(self.pc_show_get(), "In the app only"))
        self.pc_where_paint()

    def greet_switch(self):
        SETTINGS["greet_playful"] = bool(self.greet_var.get())
        save_json("settings.json", SETTINGS)

    def patch_alert_switch(self):
        SETTINGS["patch_alert_off"] = not self.patch_alert_var.get()
        save_json("settings.json", SETTINGS)
        dash = getattr(getattr(self, "shell", None), "modules", {}).get("dashboard")
        if getattr(dash, "page", None) is not None:
            dash.page.later()

    def dash_worth_switch(self):
        SETTINGS["dash_worth_off"] = not self.dash_worth_var.get()
        save_json("settings.json", SETTINGS)             # (the Dashboard draws itself each time it is opened)

    def build_fine_tuning(self, row, keys=None, defaults=True):
        """The fine-tuning rows for `keys` (all when None); defaults: the Defaults button (for those rows)."""
        P2 = C["panel2"]
        g = tk.Frame(row, bg=P2)
        g.pack(fill="x")
        self.fine_vars = getattr(self, "fine_vars", None) or {}
        spec = [f for f in self.FINE if keys is None or f[0] in keys]
        for r, (key, name, kind, lo, hi, step, note) in enumerate(spec):
            if kind in ("bool", "switch"):              # 3.0.6 (owner): every ON | OFF first, then its words
                v = tk.BooleanVar(value=self._fine_on(kind, lo, SETTINGS.get(key, DEFAULTS[key])))
                ttk.Checkbutton(g, text=name, variable=v, command=lambda k=key: self.on_fine(k)).grid(
                    row=r, column=0, columnspan=2, sticky="w", pady=2)
            else:
                tk.Label(g, text=name, bg=P2, fg=C["text"], anchor="w").grid(row=r, column=0, sticky="w", padx=(0, 12),
                                                                           pady=2)
            if kind == "below":                       # 2.123.1: "10% below" (like other price checkers)
                v = tk.StringVar(value=self._below_text(SETTINGS.get(key, DEFAULTS[key])))
                cb = dropdown(g, v, [self._below_text(1 - p / 100) for p in range(lo, hi + 1, step)], width=12,
                              on_pick=lambda _v, k=key: (self.on_fine(k), self.root.after(20, self.root.focus_set)))
                cb.grid(row=r, column=1, sticky="w")
            elif kind not in ("bool", "switch"):
                cur = SETTINGS.get(key, DEFAULTS[key])
                v = tk.StringVar(value=str(round(float(cur) * 100)) if kind == "pct" else str(cur))
                sp = fieldmark.nolinks(ttk.Spinbox(g, from_=lo, to=hi, increment=step, width=6, textvariable=v,
                                                   command=lambda k=key: self.on_fine(k)))
                sp.grid(row=r, column=1, sticky="w")
                sp.bind("<FocusOut>", lambda e, k=key: self.on_fine(k))
                sp.bind("<Return>", lambda e, k=key: self.on_fine(k))
            if note:                                  # (owner: no words after a setting that needs none)
                tk.Label(g, text=note, bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w").grid(
                    row=r, column=2, sticky="w", padx=(8, 0))
            self.fine_vars[key] = v
        if defaults:
            ttk.Button(row.master, text="Defaults", style="Quiet.TButton",
                       command=lambda: self.fine_defaults([f[0] for f in spec])).pack(anchor="w", pady=(8, 0))

    @staticmethod
    def _fine_on(kind, lo, value):
        """Is this ON | OFF row on? A "switch" saves one of two values, lo = (OFF value, ON value)."""
        return value == lo[1] if kind == "switch" else bool(value)

    @staticmethod
    def _below_text(factor):
        """range_factor 0.9 -> "10% below"; 1.0 -> "0% (exact)"."""
        try:
            p = int(round((1 - float(factor)) * 100))
        except (TypeError, ValueError):
            p = 10
        return "0% - exact" if p <= 0 else f"{p}% below"

    def on_fine(self, key):
        spec = next(f for f in self.FINE if f[0] == key)
        _k, _n, kind, lo, hi, _s, _w = spec
        v = self.fine_vars[key]
        if kind == "bool":
            SETTINGS[key] = bool(v.get())
        elif kind == "switch":
            SETTINGS[key] = lo[1] if v.get() else lo[0]
        elif kind == "below":
            import re as _re
            m = _re.match(r"\s*(\d+)", str(v.get()))
            p = max(lo, min(hi, int(m.group(1)) if m else 10))
            SETTINGS[key] = round(1 - p / 100, 2)
        else:
            try:
                n = max(lo, min(hi, float(v.get())))
            except ValueError:
                return
            SETTINGS[key] = round(n / 100, 2) if kind == "pct" else int(n)
            v.set(str(int(n)))
        save_json("settings.json", SETTINGS)

    def fine_defaults(self, keys=None):
        for key, _n, kind, lo, *_r in self.FINE:
            if keys is not None and key not in keys:
                continue
            d = DEFAULTS[key]
            self.fine_vars[key].set(self._fine_on(kind, lo, d) if kind in ("bool", "switch") else
                                    str(round(d * 100)) if kind == "pct" else
                                    self._below_text(d) if kind == "below" else str(d))
            SETTINGS[key] = d
        save_json("settings.json", SETTINGS)

    # ---------------- the Settings window (League and Pace moved here from the old header bars)
    def build_settings(self, body):
        """2.0 beta 21: tabs - General, Appearance (the look of everything), Hotkeys, Advanced (the parts most people
        never need: the Mod book, Under the hood, the data folder)."""
        P1, P2 = C["panel"], C["panel2"]
        from .style import ScrollArea
        # 2.59.0: search every setting by its name and plain words
        srow = tk.Frame(body, bg=C["panel"])
        srow.pack(fill="x", padx=12, pady=(8, 0))
        tk.Label(srow, text="Search settings", bg=C["panel"], fg=C["muted"]).pack(side="left", padx=(0, 8))
        self.set_q = tk.StringVar()
        se = fieldmark.nolinks(ttk.Entry(srow, textvariable=self.set_q, width=40))
        se.pack(side="left")
        se.bind("<Return>", lambda e: self.settings_search(go=True))
        se.bind("<Escape>", lambda e: self.set_q.set(""))
        self.set_q.trace_add("write", lambda *_a: self.settings_search())
        self.set_hits = tk.Frame(body, bg=C["panel"])
        self.set_index = None
        self.set_nb = SegBook(body)
        self.set_nb.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        pages = {}
        # (2.98.3: no Tools tab - its one switch is on Exchange rates; 2.116.0, P10: Hotkeys + Chat commands = Keys)
        for name in ("General", "Features", "Appearance", "Keybinds", "Price checking", "Privacy & community", "Advanced",
                     "About"):
            sa = ScrollArea(self.set_nb, P1)
            wrap = tk.Frame(sa.inner, bg=P1, padx=8, pady=4)
            wrap.pack(fill="both", expand=True)
            self.set_nb.add(sa, text=name)
            pages[name] = (sa, wrap)
        self.settings_scroll = pages["General"][0]                # 2.0 beta 14: scrolls when the window is small
        self.settings_pages = pages

        def section(page, title, note="", more=""):
            outer, f = chrome_section(pages[page][1], title, note, more=more)    # 2.69.0: header strip + sunken frame
            outer.pack(fill="x", pady=(0, 8))
            row = tk.Frame(f, bg=P2)
            row.pack(fill="x")
            return row

        self.build_about(pages["About"][1])                      # 2.10.0
        self.set_anchors = {}
        self.build_pc_settings(section)                          # 2.59.0: Settings › Price checking
        # (2.98.3, feedback: Settings › Tools › Exchange rates is gone - "Check for new rates every hour" sits on the
        # Exchange rates page, by Refresh now)
        # (2.58.0: its color follows the overlay style - Settings › Appearance; it had its own color box here)

        # ======== General
        row = section("General", "League", "The league is used everywhere: Price Checks, Bulk Pricing, Wealth and "
                                           "the Session timer.")
        self.set_anchors["league"] = row.master
        tk.Label(row, text="League", bg=P2, fg=C["text"]).pack(side="left", padx=(0, 8))
        self.league_box = self.league_combo(row)          # 3.4.0 owner: the same box as Setup's
        self.league_box.pack(side="left")
        self.league_box.bind("<<ComboboxSelected>>", lambda e: self.root.after(20, self.root.focus_set), add="+")

        # (2.120.0, UX pass 2: Game window title is in Settings › Advanced › Over the game)

        # 2.31.0 / 2.69.1: Community data sharing - 2.94.0: on its own page with your community name
        self.build_privacy_community(section)
        # drawer build: the Window section - the Drawer or a Full window (drawer_page.drawer_settings_rows)
        row = section("General", "Window", "How the app sits with the game: the Drawer over its side, or a full "
                                           "window.")
        self.set_anchors["window"] = row.master
        wbox = tk.Frame(row, bg=P2)
        wbox.pack(side="left", fill="x", expand=True)
        self.drawer_settings_rows(wbox, P2)
        trow = tk.Frame(row.master, bg=P2)
        trow.pack(fill="x", pady=(8, 0))
        self.top_btn = ttk.Checkbutton(trow, text="Always on top", variable=self.top_var,      # r185 owner: both shapes
                                       command=self.on_top_toggle)
        self.top_btn.pack(side="left")
        from .style import flowify
        flowify(trow)                                   # D3: wraps at Drawer width
        drow = tk.Frame(row.master, bg=P2)              # 3.3.0 owner: the Dashboard's Feature Spotlight card
        drow.pack(fill="x", pady=(8, 0))
        self.dash_worth_var = tk.BooleanVar(value=not SETTINGS.get("dash_worth_off"))
        ttk.Checkbutton(drow, text="Show Feature Spotlight on the Dashboard", variable=self.dash_worth_var,
                        command=self.dash_worth_switch).pack(side="left")
        tk.Label(drow, text="Features you have off, or may not know.", bg=P2, fg=C["muted"],
                 font=("Segoe UI", 9)).pack(side="left", padx=(8, 0))
        grow = tk.Frame(row.master, bg=P2)              # 3.3.0 owner: the Dashboard's greeting
        grow.pack(fill="x", pady=(8, 0))
        self.greet_var = tk.BooleanVar(value=SETTINGS.get("greet_playful", True) is not False)
        ttk.Checkbutton(grow, text="Playful greetings on the Dashboard", variable=self.greet_var,
                        command=self.greet_switch).pack(side="left")
        tk.Label(grow, text="Off: Good morning, Good afternoon or Good evening.", bg=P2, fg=C["muted"],
                 font=("Segoe UI", 9)).pack(side="left", padx=(8, 0))
        prow = tk.Frame(row.master, bg=P2)              # n20261130y owner: the one switch for new patch notes
        prow.pack(fill="x", pady=(8, 0))
        self.patch_alert_var = tk.BooleanVar(value=not SETTINGS.get("patch_alert_off"))
        ttk.Checkbutton(prow, text="Alert me to new patch notes", variable=self.patch_alert_var,
                        style="Card.TCheckbutton", command=self.patch_alert_switch).pack(side="left")
        tk.Label(prow, text="A badge on the Dashboard, and a tray note while the app is in the tray.", bg=P2,
                 fg=C["muted"], font=("Segoe UI", 9)).pack(side="left", padx=(8, 0))
        wrow = tk.Frame(row.master, bg=P2)              # 2.116.0 (P10): from Price checking › Advanced fine tuning -
        wrow.pack(fill="x", pady=(8, 0))                # they're about the app's windows, not prices
        self.build_fine_tuning(wrow, keys=self.FINE_WINDOW, defaults=False)

        # owner, 8 Dec 2026: Features is its own tab - one switch per page, grouped like the sidebar
        self.features_tab(pages["Features"][1], P1)

        row = section("General", "Updates", f"You have {pretty_version()}. From GitHub; your settings and data are "
                                            "kept.")
        ttk.Button(row, text="Check for updates", command=self.check_updates).pack(side="left")
        row2 = tk.Frame(row.master, bg=P2)
        row2.pack(fill="x", pady=(8, 0))
        self.auto_check_var = tk.BooleanVar(value=bool(SETTINGS.get("auto_check_updates")))
        self.auto_update_var = tk.BooleanVar(value=bool(SETTINGS.get("auto_update")))
        ttk.Checkbutton(row2, text="Check when the app starts",
                        variable=self.auto_check_var, command=lambda: self.on_update_options("check")).pack(anchor="w")
        ttk.Checkbutton(row2, text="Install by itself when the app starts",
                        variable=self.auto_update_var, command=lambda: self.on_update_options("update")).pack(anchor="w")

        # ======== Appearance
        self.settings_group("Appearance", "THE APP", top=True)
        self.launcher_var = tk.StringVar(value=dict(self.shell.LAUNCHERS).get(self.shell.cfg.get("launcher", "dock")))
        self.icons_var = tk.BooleanVar(value=bool(self.shell.cfg.get("desktop_icons")))     # (older code / tests)
        from .shell import windows_24h
        row = section("Appearance", "Clock", "How every clock reads - the one at the bottom right and the one on the "
                                             "overlay's bar. It starts out the way your Windows clock is set.")
        fmt = SETTINGS.get("clock_format", "auto")
        if fmt not in ("12", "24"):
            fmt = "24" if windows_24h() else "12"
        self.clock_var = tk.StringVar(value={"12": "12-hour, 3:45 PM", "24": "24-hour, 15:45"}[fmt])
        cb = dropdown(row, self.clock_var, ["12-hour, 3:45 PM", "24-hour, 15:45"], width=20,
                      on_pick=lambda _v: self.on_clock())
        cb.pack(side="left")
        # (2.120.0: the clock on the overlay's bar is switched in Overlay › On the Overlay, with the other
        # parts; this is the one place for how every clock reads)


        from .style import THEMES
        from . import themes as _th
        row = section("Appearance", "Theme", "The look of every window. Point at one to see it; click it and the "
                                             "app changes immediately, nothing restarts. Your own: put a .json file in the "
                                             "themes folder of your Data folder. Open it from Settings › Advanced › Data folder.")
        self.set_anchors["theme"] = row.master
        self.look_vars = {"theme": tk.StringVar(value=THEMES.get(SETTINGS.get("theme"), (_th.DEFAULT,))[0])}
        # 2.118.0 (feedback): names beside a big live preview, like the overlay styles (themepick.py) - were cards
        from .themepick import ThemePicker
        self.theme_pick = ThemePicker(row, _th.pick_id(SETTINGS.get("theme")), lambda tid: self.pick_theme(tid, wait=True),
                                      shape=lambda: "drawer" if getattr(self, "drawer_look_on", lambda: False)() else "full")
        tp = self.theme_pick                     # Round 18: the preview follows the window's shape (Drawer / Full)
        self._drawer_look_hooks = getattr(self, "_drawer_look_hooks", []) + [
            lambda on: tp.reshape() if tp.winfo_exists() else None]
        self.theme_pick.pack(fill="x", anchor="w")
        self._paint_look_cards()
        # 2.119.0 (UX pass): Accent color, Text size and the start-up screen switch are gone - a theme keeps its
        # own colors and the start-up screen always shows

        # 2.58.0 - 2.143.0: the overlay's look was here too. Nav phase 2: it lives on Overlay › Appearance (one place);
        # Appearance is the app's own look - this line points the way
        self.ov_look_top = self.settings_group("Appearance", "OVERLAY")
        row = section("Appearance", "Overlay", "The overlay's Layout, Style and Opacity are on Overlay › Layout and Style.")
        ttk.Button(row, text="Open Overlay › Layout and Style", command=lambda: self.ovh_open("Layout and Style")).pack(side="left")

        # ======== Keys (2.116.0, P10: Hotkeys and Chat commands on one tab)
        row = section("Keybinds", "Hotkeys", "Every key the app listens for. Click a box and press the key, with Ctrl, "
                                         "Alt, Shift or a mouse button. It saves immediately. Esc keeps the old key, "
                                         "Backspace or right-click clears it. Two things on one key are shown in red.")
        self.hk_frame = row
        self.hk_vars = {}
        row2 = tk.Frame(row.master, bg=P2)
        row2.pack(fill="x", pady=(8, 0))
        self.hk_defaults_btn = ttk.Button(row2, text="↺ Defaults", command=self.hotkeys_defaults)   # 2.127.0
        self.hk_defaults_btn.pack(side="left", padx=8)
        Tooltip(self.hk_defaults_btn, "Every keybind back to how the app comes. Your chat command keys stay.")
        self.hk_msg = tk.Label(row2, text="", bg=P2, fg=C["muted"], anchor="w", justify="left")
        self.hk_msg.pack(side="left", padx=8)
        self.fill_hotkeys()
        outer, chat = chrome_section(pages["Keybinds"][1], "Chat commands",
                                     "Keys that type a chat command into the game - only while it's the window in "
                                     "front. Close any AutoHotkey script that types the same ones.")
        outer.pack(fill="x", pady=(0, 8))
        self.build_chat_window(chat)                             # 2.27.0: was its own window; 2.116.0: on Keys
        # (2.98.3, feedback: "Other ways of copying" was a dead switch - Bulk Pricing adds only what you copy with
        # Ctrl+Alt+C, always)

        # ======== Advanced
        # 2.59.0: settings that had no place in the app (only in settings.json)
        # 2.120.0 (UX pass 2: settings most players never need, in one place): the game's window title (was General ›
        # Game) (2.132.0: Hide the overlay from screen captures went back to Overlay › Options)
        row = section("Advanced", "Game window", "The overlay and the in-game keys work only while the game's window "
                                                   "is in front. With the game open, Detect finds its window. You can "
                                                   "also pick any open window from the list.")
        g = tk.Frame(row, bg=P2)
        g.pack(fill="x")
        tk.Label(g, text="Game window title", bg=P2, fg=C["text"]).grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.ov_vars = getattr(self, "ov_vars", None) or {}          # (2.116.0: Keys - and chat - are built later)
        if "poe_title" not in self.ov_vars:
            self.ov_vars["poe_title"] = tk.StringVar(value=self._ensure_overlay().cfg.get("poe_title", "") or
                                                     "Path of Exile 2")
        # 3.3.0 owner: a box to type a window's title in was no way to find it. A list of the open windows, the
        # game's first, and Detect, which finds the game by its window class
        from . import gamewin
        te = dropdown(g, self.ov_vars["poe_title"], [], width=30,
                      on_pick=lambda _v: (self.ov_save(), self.game_title_say("✓ Saved.")),
                      postcommand=lambda: te.configure(values=gamewin.titles() or [self.ov_vars["poe_title"].get()]))
        te.grid(row=0, column=1, sticky="w")
        self.game_title_box = te
        db = ttk.Button(g, text="Detect", width=0, command=self.game_title_detect)
        db.grid(row=0, column=2, sticky="w", padx=(8, 0))
        Tooltip(db, "Finds the game's window while the game is open, and uses its title")
        self.game_title_msg = tk.Label(g, text="", bg=P2, fg=C["muted"], anchor="w")
        self.game_title_msg.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        # (2.132.0, feedback: it was in the wrong place: Hide the overlay from screen captures is
        # in Overlay › Options now, beside Lock position and Click-through)
        # 2.74.0: Under the hood (with the Mod book inside it) is hidden unless you want it - both keep working
        row = section("Advanced", "Under the Hood", "How the price checker reads an item, and what the Mod Book has learned. "
                                                    "It covers the item's base, which bases it is compared with, and "
                                                    "which trade-site search each mod becomes. The Mod Book holds what "
                                                    "the app learned about each mod from real listings, and the rules "
                                                    "for which tablet or jewel mods count. Both work on their own "
                                                    "whether they're shown or not. Learning, Community data sharing "
                                                    "and Regex's ratings carry on.")
        self.adv_var = tk.BooleanVar(value=self.shell.advanced_on())
        cb = ttk.Checkbutton(row, text="Show advanced tools - Codex ↳ Under the Hood ↳ Mod Book",
                             variable=self.adv_var, command=self.advanced_switch, style="Card.TCheckbutton")
        cb.pack(side="left")
        self.adv_switch = cb
        # 2.116.0 (P10): Problems - Report a bug (it's on the bottom bar too), the app's log, what it holds.
        # (Owner: Developer options and its Show developer options switch are gone - Debug mode and Unmatched mods
        # sit here, with the rest of finding out what went wrong.)
        row = section("Advanced", "Problems", "Find out what went wrong: the app's log, a bug report, Debug mode and "
                                              "mods the trade site didn't know. The log holds where in the app's code "
                                              "it went wrong - nothing about you. Report a bug can send it.")
        top_ = tk.Frame(row, bg=P2)
        top_.pack(fill="x")
        self.adv_log_lbl = tk.Label(top_, text="", bg=P2, fg=C["text"], anchor="w")
        self.adv_log_lbl.pack(side="left", padx=(0, 16))
        ttk.Button(top_, text="🐞 Report a bug…", command=self.bug_report_open).pack(side="left")
        ttk.Button(top_, text="Open the app's log", style="Quiet.TButton",
                   command=lambda: self.open_path(P("app_log.txt")) if os.path.exists(P("app_log.txt")) else
                   self._say("Nothing logged yet - no errors, crashes or freezes.", 6)).pack(side="left", padx=(8, 0))
        self.adv_log_paint()
        self.debug_var = tk.BooleanVar(value=bool(SETTINGS.get("debug_mode")))
        # A ttk tick box can't wrap: the name is the tick box, the rest of the line a label that wraps beside it
        dbg = tk.Frame(row, bg=P2)
        dbg.pack(fill="x", pady=(8, 0))
        dbg_cb = ttk.Checkbutton(dbg, text="Debug mode", variable=self.debug_var, command=self.dev_paint,
                                 style="Card.TCheckbutton")
        dbg_cb.pack(side="left", anchor="n")
        dbg_more = autowrap(tk.Label(dbg, text="- every trade-site request, with its answer and time, in the app's "
                                               "log, and a debug line in the status bar", bg=P2, fg=C["text"],
                                     anchor="w", font=("Segoe UI", 10)))
        dbg_more.pack(side="left", fill="x", expand=True, anchor="n", padx=(4, 0), pady=(1, 0))
        dbg_more.bind("<Button-1>", lambda e: dbg_cb.invoke())
        ur = tk.Frame(row, bg=P2)
        ur.pack(fill="x", pady=(8, 0))
        ttk.Button(ur, text="Unmatched mods…", command=self.unmatched_open).pack(side="left")
        self.dev_unm_lbl = tk.Label(ur, text="", bg=P2, fg=C["muted"], font=("Segoe UI", 9))
        self.dev_unm_lbl.pack(side="left", padx=(8, 0))
        self.dev_paint(save=False)
        row = section("Advanced", "Recent messages", "The last 20 messages the app showed you. They go away "
                                                     "by themselves, so they're kept here. Hover one to keep it up.")
        self.build_toast_log(row)
        row = section("Advanced", "Data folder", "Settings, price-check lists, the Mod Book, Wealth and sessions are "
                                               "kept here, shared by every version of the app.")
        tk.Label(row, text=self.data_dir_shown(), bg=P2, fg=C["text"], font=(MONO, 9)).pack(side="left")
        ttk.Button(row, text="Open folder", command=lambda: self.open_path(DATA_DIR), style="Quiet.TButton").pack(side="left", padx=8)
        ch = ttk.Button(row, text="Change…", command=self.data_dir_change, style="Quiet.TButton")   # 2.131.0: portable
        ch.pack(side="left")
        Tooltip(ch, "Moves your data to another folder, like a USB stick; the old folder is kept.")
        row = section("Advanced", "Settings backup", "A copy of your settings each day; the last 7 are kept.")
        from .pages import settings_backup
        self.setbak_parts = settings_backup.build(self, row, P2)
        # 2.59.0: the game's log file. UI overhaul (owner): beside Data folder - both are where files live - and one line
        row = section("Advanced", "Game log", "The app reads the game's log, Client.txt, for zone changes, whispers, "
                                             "deaths and run times. It never changes the file.")
        self.set_anchors["game"] = row.master
        self.log_path_lbl = tk.Label(row, text="", bg=P2, fg=C["text"], anchor="w")
        self.log_path_lbl.pack(side="left")
        self.log_path_tip = Tooltip(self.log_path_lbl, "")
        ttk.Button(row, text="Change…", command=self.tracker_pick_log, style="Quiet.TButton").pack(side="left", padx=8)
        ttk.Button(row, text="Find", style="Quiet.TButton",
                   command=lambda: self.tracker_set_log("")).pack(side="left")
        self.game_log_text()
        if sys.platform.startswith("linux"):                     # Linux build: the Linux check (lincheck.py)
            from . import lincheck
            lincheck.build(self, section)
        # 2.131.0: Settings opens on the tab you left it on
        try:
            self.set_nb.select(self.set_nb.titles.index(SETTINGS.get("settings_tab") or "General"))
        except (ValueError, tk.TclError):
            pass
        self.set_nb.bind("<<NotebookTabChanged>>", lambda e: self.settings_tab_saved(), add="+")

    def settings_tab_saved(self):
        try:
            t = self.set_nb.titles[self.set_nb.cur]
        except (TypeError, IndexError):
            return
        self.shell.new_where()                                   # 3.0.0: a NEW chip on this tab counts as opened
        if SETTINGS.get("settings_tab") != t:
            SETTINGS["settings_tab"] = t
            save_json("settings.json", SETTINGS)

    @staticmethod
    def data_dir_shown():
        """2.116.0 (P10): the data folder without your Windows user name on screen (%APPDATA%\\StashOfExile2)."""
        d = str(DATA_DIR)
        for env in ("APPDATA", "LOCALAPPDATA"):
            v = os.environ.get(env)
            if v and d.lower().startswith(v.lower()):
                return f"%{env}%" + d[len(v):]
        home = os.path.expanduser("~")
        return "~" + d[len(home):] if home and d.startswith(home) else d

    def adv_log_paint(self):
        """Settings › Advanced › Problems: what the log holds this week."""
        from . import buglog
        n = buglog.counts()
        words = {"error": "error", "crash": "crash", "freeze": "freeze", "slow": "slow spot", "net": "refused request",
                 "debug": "debug note"}
        bits = [f"{v} {words.get(k, k)}{'es' if k == 'crash' and v != 1 else 's' if v != 1 else ''}"
                for k, v in sorted(n.items()) if v and k != "debug"]
        try:
            self.adv_log_lbl.config(text="This week: " + (", ".join(bits) if bits else "nothing went wrong") + ".")
        except (AttributeError, tk.TclError):
            pass

    def dev_paint(self, save=True):
        """Problems: Debug mode saved; the Unmatched mods count."""
        SETTINGS["debug_mode"] = bool(self.debug_var.get())
        if save:
            save_json("settings.json", SETTINGS)
        n = len(self.unmatched_rows())
        self.dev_unm_lbl.config(text=f"{n} mod{'s' if n != 1 else ''} the trade site didn't know" if n else
                                "none so far")

    @staticmethod
    def unmatched_rows(table=None):
        """unmatched_mods.txt -> [(mod, what the trade site has for it)], newest first, no repeats.
        Headers, separators and empty lines are left out, and a roll range is dropped (mods.unmatched_text).
        table: the trade site's stat list (stats_cache.json). With it, each line is checked again: an exact match
        after numbers become # is the answer; otherwise the nearest wording is only a hint. 3.4.0."""
        from .mods import nearest_stat, norm, unmatched_text
        try:
            with open(P("unmatched_mods.txt"), encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        except OSError:
            return []
        out, seen = [], set()
        for ln in reversed(lines):
            raw, _sep, rest = ln.partition("\t| ")
            mod = unmatched_text(raw)
            if not mod or mod in seen:
                continue
            seen.add(mod)
            rest = rest.strip()
            if table:
                key = norm(mod)
                if key in table:
                    out.append((mod, key[:1].upper() + key[1:]))
                    continue
                near = nearest_stat(key, table)[0]
            else:
                near = rest[len("closest on trade site: "):] if rest.startswith("closest on trade site: ") else ""
                near = "" if near in ("", "None") else near
            cell = UNMATCHED_NOT_LISTED + (f" · Nearest: {near[:1].upper() + near[1:]}" if near else "")
            out.append((mod, cell))
        return out

    @staticmethod
    def unmatched_shared_words(mods):
        """r188 owner: each unmatched mod says whether the board has it, so the list is safe to clear.
        mod -> ✓ Shared / Not shared yet / Not shared, with the mark and the word, never color alone."""
        from . import communitymods as CM
        try:
            done = set(CM.sent_state().get("unmatched") or [])
            on = bool(CM.sharing())
        except Exception:
            buglog.caught()
            return {}
        out = {}
        for m in mods:
            u = CM.unmatched_line(m)
            out[m] = "✓ " + UNMATCHED_SHARED if u and u["text"] in done else \
                UNMATCHED_WAITING if u and on else UNMATCHED_NOT_SHARED
        return out

    def unmatched_open(self):
        """2.116.0 (roadmap): Problems › Unmatched mods - every mod the app couldn't find on the trade site.
        3.4.0: a mod with no exact match says so; the nearest wording is only a hint."""
        from .style import over_app
        rows = self.unmatched_rows(load_json("stats_cache.json", {}))
        P1 = C["panel"]
        w = tk.Toplevel(self.root, bg=P1, padx=16, pady=12)
        over_app(w, self.dlg_parent())
        w.title("Unmatched mods")
        w.transient(self.root)
        tk.Label(w, text="Mods the trade site didn't know", bg=P1, fg=C["accent"], font=("Segoe UI", 12, "bold"),
                 anchor="w").pack(fill="x")
        tk.Label(w, text="Price Checks can't search for these mods. With Community data sharing on, their wording is "
                         "shared with every number as #.", bg=P1, fg=C["muted"],
                 font=("Segoe UI", 9), anchor="w", justify="left", wraplength=640).pack(fill="x", pady=(2, 8))
        f = tk.Frame(w, bg=P1)
        f.pack(fill="both", expand=True)
        tv = ttk.Treeview(f, columns=("mod", "near", "shared"), show="headings", height=min(18, max(6, len(rows))))
        for cid, title, wd in (("mod", "Mod", 340), ("near", "Trade site", 420), ("shared", "Shared", 150)):
            tv.heading(cid, text=title)
            tv.column(cid, width=wd, anchor="w", stretch=cid != "shared")
        sortable(tv, {"mod": "word", "near": "word", "shared": "word"})
        shared = self.unmatched_shared_words([m for m, _n in rows])
        sb = ttk.Scrollbar(f, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        for mod, near in rows:
            tv.insert("", "end", values=(mod, near, shared.get(mod, "")))
        if not rows:
            tv.insert("", "end", values=("No unmatched mods.", ""))
        b = tk.Frame(w, bg=P1)
        b.pack(fill="x", pady=(8, 0))

        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append("\n".join(f"{m}\t{n}" for m, n in rows))
            self._say(f"Copied {len(rows)} unmatched mods.", 6)

        def clear():
            try:
                os.replace(P("unmatched_mods.txt"), P("unmatched_mods.old.txt"))
            except OSError:
                pass
            tv.delete(*tv.get_children())
            tv.insert("", "end", values=("No unmatched mods.", ""))
            rows.clear()
            cp.state(["disabled"])
            cl.state(["disabled"])
            self.dev_paint(save=False)
        ttk.Button(b, text="Close", style="Quiet.TButton", command=w.destroy).pack(side="right")
        cp = ttk.Button(b, text="Copy all", command=copy)
        cp.pack(side="right", padx=(0, 8))
        cl = ttk.Button(b, text="Clear the list", style="Quiet.TButton", command=clear)
        cl.pack(side="left")
        if not rows:                                      # nothing to copy or clear
            cp.state(["disabled"])
            cl.state(["disabled"])
        self.unm_win, self.unm_tv = w, tv
        return w

    def advanced_switch(self):
        """2.74.0: Settings › Advanced › Show advanced tools."""
        self.shell.set_advanced(bool(self.adv_var.get()))

    def build_toast_log(self, parent):
        """2.35.0: Settings > Advanced > Recent messages - the toast history, newest first."""
        from .toasts import KINDS
        P2 = C["panel2"]
        box = tk.Frame(parent, bg=P2)
        box.pack(fill="x", expand=True)
        tv = ttk.Treeview(box, columns=("when", "kind", "msg"), show="headings", height=6, selectmode="browse")
        for cid, title, w, st in (("when", "When", 90, False), ("kind", "", 34, False), ("msg", "Message", 520, True)):
            tv.heading(cid, text=title)
            tv.column(cid, width=w, minwidth=30, stretch=st, anchor="center" if cid == "kind" else "w")
        sortable(tv, {"msg": "word"})      # When is a time of day over several days: the list stays newest first
        btns = tk.Frame(box, bg=P2)
        btns.pack(side="right", anchor="n", padx=(8, 0))      # packed first: a narrow page shrinks the list, not Clear
        tv.pack(side="left", fill="x", expand=True)
        self.toast_tv = tv

        def fill():
            if not tv.winfo_exists():
                return
            tv.delete(*tv.get_children())
            for n, h in enumerate(reversed(self.toasts.history)):
                msg = " - ".join(x for x in (h.get("title"), " ".join(str(h.get("text", "")).split())) if x)
                tv.insert("", "end", iid=str(n), values=(time.strftime("%H:%M:%S", time.localtime(h.get("ts", 0))),
                                                        KINDS.get(h.get("kind"), KINDS["info"])[0], msg))
            if not tv.get_children():
                tv.insert("", "end", values=("", "", "No messages yet."))

        def clear():
            self.toasts.history.clear()
            save_json("toasts.json", [])
            fill()
        ttk.Button(btns, text="Clear", command=clear, style="Quiet.TButton").pack(fill="x")
        self.toasts.on_history = fill
        fill()

    def pick_theme(self, tid, wait=False):
        """2.60.0: a theme card in Settings › Appearance - swapped live. (2.112.3: a swap slower than 1.5 s writes
        slow_report.txt - code locations only - so a slow PC can show where the time goes.)"""
        from .style import THEMES
        from .hangwatch import profiled
        if wait and getattr(self, "_theme_busy", False):
            # 2.130.2 (feedback: crashes when themes are changed rapidly): a swap is running - this pick
            # waits and only the last one is applied when it's done (clicks never stack up behind a swap)
            self._theme_next = tid
            return None
        SETTINGS["theme"] = tid
        save_json("settings.json", SETTINGS)
        if "theme" in getattr(self, "look_vars", {}):
            self.look_vars["theme"].set(THEMES.get(tid, (tid,))[0])
        # 2.112.4: quick clicks through the cards swap ONCE, 200 ms after the last (each swap re-colors every window;
        # a burst of them back to back crashed the app on Windows)
        job = getattr(self, "_theme_job", None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except tk.TclError:
                pass

        def go():
            self._theme_job = None
            if not wait:
                return profiled("theme change", self.relook, P("slow_report.txt"), APP_VERSION)
            self._theme_busy, self._theme_next = True, None
            self._theme_cursor("watch")
            self._theme_wait_show()
            try:
                profiled("theme change", self.relook, P("slow_report.txt"), APP_VERSION)
            finally:                                             # a short rest after each swap (THEME_REST ms):
                self.root.after(self.THEME_REST, self._theme_done)    # Windows finishes repainting first
        if not wait:                                             # (code and tests: immediately)
            return go()
        try:
            self._paint_look_cards()                             # (the clicked card lights immediately)
        except Exception:
            buglog.caught()
        self._theme_job = self.root.after(200, go)

    THEME_REST = 400                                             # 2.130.2: ms between two theme swaps

    THEME_WAIT_TEXT = "Please wait while the theme is applied."

    def _theme_wait_show(self):
        """3.4.6 owner, 8 Dec: a small window over the app while a theme swap runs. It takes every click, so no
        theme, page or button is pressed mid-swap. r183: it stood out too little, so the app behind it is dimmed
        and the box has an accent edge. Built hidden, placed, then shown once."""
        if getattr(self, "_theme_wait", None) is not None:
            return
        self._theme_dim = None
        try:
            from .style import center_over
            over = self.dlg_parent()
            try:                                               # the app dimmed behind the box
                dim = tk.Toplevel(self.root, bg="#000000")
                dim.withdraw()
                dim.overrideredirect(True)
                top = over.winfo_toplevel()
                dim.geometry(f"{top.winfo_width()}x{top.winfo_height()}+{top.winfo_rootx()}+{top.winfo_rooty()}")
                dim.attributes("-alpha", 0.55)
                dim.attributes("-topmost", True)
                dim.deiconify()
                self._theme_dim = dim
            except tk.TclError:
                buglog.caught()
            w = tk.Toplevel(self.root, bg=C["accent"], padx=2, pady=2)
            w.withdraw()
            w.overrideredirect(True)
            tk.Label(w, text=self.THEME_WAIT_TEXT, bg=C["panel2"], fg=C["text"], font=("Segoe UI", 12, "bold"),
                     padx=24, pady=24).pack()
            w.update_idletasks()
            center_over(w, over)
            w.attributes("-topmost", True)
            w.deiconify()
            w.lift()
            w.grab_set()
            w.update()                                         # drawn before the swap blocks the loop
            self._theme_wait = w
        except tk.TclError:
            buglog.caught()
            self._theme_wait = None

    def _theme_wait_hide(self):
        w, self._theme_wait = getattr(self, "_theme_wait", None), None
        dim, self._theme_dim = getattr(self, "_theme_dim", None), None
        for x in (w, dim):
            if x is None:
                continue
            try:
                if x is w:
                    x.grab_release()
                x.destroy()
            except tk.TclError:
                pass

    def _theme_done(self):
        self._theme_busy = False
        self._theme_wait_hide()
        self._theme_cursor("hand2")
        nxt, self._theme_next = getattr(self, "_theme_next", None), None
        if nxt and nxt != SETTINGS.get("theme"):
            self.pick_theme(nxt, wait=True)                      # (the last card clicked during the swap)

    def _theme_cursor(self, cur):
        """The theme cards show a busy cursor while a swap runs."""
        for cards in list(getattr(self, "look_card_sets", {}).values()):
            for card in list(cards.values()):
                try:
                    if card.winfo_exists():
                        card.configure(cursor=cur)
                except tk.TclError:
                    pass

    def theme_cards(self, parent, where, cols=4, scale=1.0):
        """2.60.0 / 2.61.0: the theme cards - a small picture of each pack; click = that theme, live. Used in
        Settings › Appearance and on the first page of the quick start."""
        from . import themes as _th
        from .style import Tooltip
        P2 = C["panel2"]
        gal = tk.Frame(parent, bg=P2)
        gal.pack(fill="x")
        cards = {}
        w, h = int(168 * scale), int(92 * scale)
        for n, t in enumerate(_th.ordered()):
            card = tk.Frame(gal, bg=P2, highlightthickness=2, highlightbackground=P2, cursor="hand2")
            card.grid(row=n // cols, column=n % cols, padx=(0, 8), pady=(0, 8), sticky="nw")
            cv = _th.self_painted(tk.Canvas(card, width=w, height=h, highlightthickness=0, bd=0, cursor="hand2"))
            cv.pack()
            _th.preview(cv, t)
            if scale != 1.0:
                cv.scale("all", 0, 0, scale, scale)
            name = tk.Label(card, text=t.name, bg=P2, fg=C["text"], font=("Segoe UI", 10 if scale >= 1 else 9, "bold"),
                            anchor="w", justify="left", wraplength=w)      # 3.0.2: a long name wraps under its card
            name.pack(anchor="w", pady=(4, 0))                 # (not fill: the app's re-wrap would widen it)
            if t.data.get("description"):
                Tooltip(card, t.data["description"])
            for wd in (card, cv, name):
                wd.bind("<Button-1>", lambda e, tid=t.id: self.pick_theme(tid, wait=True))
            cards[t.id] = card
        self.__dict__.setdefault("look_card_sets", {})[where] = cards
        self._paint_look_cards()
        return cards

    def _paint_look_cards(self):
        cur = SETTINGS.get("theme")
        for name in ("theme_pick", "ov_style_pick"):                  # 2.118.0: the pickers (the Classic overlay
            pk = getattr(self, name, None)                           # style takes the theme's colors too)
            if pk is not None:
                try:
                    pk.set(cur if name == "theme_pick" else pk.current, redraw=name == "ov_style_pick")
                except tk.TclError:
                    pass
        for cards in getattr(self, "look_card_sets", {}).values():
            for tid, card in cards.items():
                on = tid == cur
                try:
                    card.config(highlightbackground=C["accent"] if on else C["panel2"])
                    card.winfo_children()[1].config(fg=C["accent"] if on else C["text"])
                except (tk.TclError, IndexError):
                    pass

    def on_launcher(self):
        mode = next((k for k, t in self.shell.LAUNCHERS if t == self.launcher_var.get()), "dock")
        self.shell.set_launcher(mode)
        self.icons_var.set(self.shell.cfg["desktop_icons"])
        save_json("settings.json", SETTINGS)

    def on_clock(self):
        from . import shell as _shell
        fmt = {"12-hour, 3:45 PM": "12", "24-hour, 15:45": "24"}.get(self.clock_var.get(), "auto")
        SETTINGS["clock_format"] = fmt
        _shell.CLOCK["format"] = fmt
        save_json("settings.json", SETTINGS)
        if self.shell.clock is not None:
            self.shell.clock.config(text=_shell.clock_text())
        if getattr(self, "tk_overlay", None) is not None:              # 2.39.0: the timer's clock follows it too
            self.tracker_overlay_draw(self.tracker_numbers())

    # ---- 2.43.0: the look of the windows over the game (2.44.0: Overlays › Appearance; 2.49.0: › Appearance; nav phase 2:
    # Overlay › Appearance again - Layout, Style and Opacity, one section each)
    def build_overlay_look(self, parent):
        """Overlay › Appearance. Layout = Bar | Panel | Split (the overlay's shape), Style = how it looks (the 12 overlay styles),
        Opacity. Theme is the app's own look (Settings › Appearance). Notes, the calculator and the remnant price tags
        use the theme's colors."""
        P2 = C["panel2"]

        def section(title, note):
            outer, f = chrome_section(parent, title, note)            # 2.69.0: header strip + sunken frame
            outer.pack(fill="x", pady=(0, 8))
            row = tk.Frame(f, bg=P2)
            row.pack(fill="x")
            return row
        from .merged_page import LAYOUTS
        from .ovlight import STYLES
        from .style import SegBar
        # 2.124.0 (feedback: the previews only showed the bar): the Layout first, then the Style - its preview
        # shows the layout picked (2.111.0: no Colors - each style keeps its own)
        row = section("Layout", "The overlay's shape: Bar, Panel or Split. Bar rests on the game's XP bar. Unlocked, "
                                "you can drag it, and picking it again puts it back. Panel is a card like the game's "
                                "vendor windows, placed anywhere. Split is two halves by the orbs, with the middle clear.")
        names = list(LAYOUTS.values())
        self.ov_layout_var = tk.StringVar(value=LAYOUTS.get(self.merged_layout(), LAYOUTS["xpbar"]))

        def layout_picked(v):
            self.ov_layout_var.set(v)
            self.merged_set(layout=next((k for k, t in LAYOUTS.items() if t == v), "xpbar"))
            try:
                self.ov_style_pick.set(self.ov_look(), redraw=True)
            except Exception:
                buglog.caught()
        self.ov_layout_seg = SegBar(row, names, value=self.ov_layout_var.get(), command=layout_picked, size=9,
                                    pad=(16, 4))
        self.ov_layout_seg.pack(side="left")
        # 2.116.0 (P10, feedback: a visual indicator for each style): the names beside a live preview of the
        # overlay in the style under the mouse - was a dropdown over ten lines describing all fourteen
        row = section("Style", "How the overlay looks. Point at one to see it; click it and the overlay changes at "
                               "once.")
        self.ov_look_var = tk.StringVar(value=STYLES[self.ov_look()])     # (the cog's Style list keeps it in step)
        from .ovstylepick import StylePicker
        self.ov_style_pick = StylePicker(row, self.ov_look(), lambda st: (self.ov_look_var.set(STYLES[st]),
                                                                         self.on_ov_look(style=st)), self.ov_preview)
        self.ov_style_pick.pack(anchor="w")
        # 2.56.1: ONE opacity for everything over the game (it was one slider each)
        from .overlaywin import OPACITY_MIN             # 3.4.1 owner (r120): 100% to 50%, the whole window
        row = section("Opacity", "How see-through the overlay windows are: 100% is solid.")
        v = tk.IntVar(value=max(OPACITY_MIN, self.ov_opacity_get("session")))
        self.ov_op_vars = {"all": v}
        sc = ttk.Scale(row, from_=OPACITY_MIN, to=255, variable=v, orient="horizontal", length=260,
                       command=lambda _v: self.on_ov_opacity())
        sc.pack(side="left")
        from .ui.slider import as_percent
        as_percent(sc)
        pct = tk.Label(row, text=f"{round(v.get() * 100 / 255)}%", bg=P2, fg=C["muted"], font=(MONO, 9), width=5,
                       anchor="e")
        pct.pack(side="left", padx=(8, 0))
        self.ov_op_pct = {"all": pct}
        # (2.120.0: Click-through is on Overlay › Options, beside Lock position)
        # (2.135.1: no Motion section - nothing fades any more, so Reduce motion is gone)

    def on_ov_look(self, style=None, colors=None):
        """2.101.0: Overlay › Appearance › Style - saved and shown immediately."""
        self.ov_look_set(style=style, colors=colors)
        self._ov_look_paint()

    def _ov_look_paint(self):
        """Keep Overlay › Appearance's style picker in step (2.116.0: picked from the cog's list too)."""
        pk = getattr(self, "ov_style_pick", None)
        if pk is not None:
            try:
                pk.set(self.ov_look(), redraw=True)          # (2.118.0: Colors change the preview too)
            except tk.TclError:
                pass

    @staticmethod
    def marker_colour():
        """2.58.0: the copy marker's color comes from the overlay style (its warm color; a bright one for the
        light parchment, which would be dark ink on the game)."""
        from .overlaywin import pal
        P = pal()
        return "#e0a352" if P.get("texture") else P.get("warn") or "#ffd25a"

    def appearance_open(self):
        """2.58.0: the overlay's look (nav phase 2: Overlay › Appearance - it was Settings › Appearance › Over the game)."""
        self.ovh_open("Layout and Style")

    def ov_opacity_get(self, key="session"):
        """The opacity of the windows over the game (2.56.1: one for all; the timer's is the one kept)."""
        return int(self.tracker_cfg().get("opacity", OPACITY_DEFAULT))

    def on_ov_opacity(self, _key=None, value=None):
        """The one opacity, from Overlay › Appearance's slider or Quick settings': both sliders and their
        percent read the same after either moves."""
        vars_ = getattr(self, "ov_op_vars", None) or {}
        v = int(float(value if value is not None else vars_["all"].get()))
        text = f"{round(v * 100 / 255)}%"
        for var, pct in ((vars_.get("all"), (getattr(self, "ov_op_pct", None) or {}).get("all")),
                         (getattr(self, "ovq_op_var", None), getattr(self, "ovq_op_pct", None))):
            try:
                if var is not None and int(float(var.get())) != v:
                    var.set(v)
                if pct is not None and pct.winfo_exists():
                    pct.config(text=text)
            except tk.TclError:
                pass
        t = self.tracker_cfg()
        t["opacity"] = t["hopacity"] = v
        self.overlay.cfg["notes_opacity"] = v
        from .overlaywin import set_all_opacity           # 3.4.1 owner: every overlay window but the price check card
        set_all_opacity(v)
        for w in (getattr(self, "tk_overlay", None), getattr(self, "tk_helpers", None)):
            try:
                if w is not None and w.winfo_exists():
                    w.set_opacity(v)
            except Exception:
                buglog.caught()
        q = getattr(self, "ov_quick_win", None)                # (Quick settings, while it's open)
        try:
            if q is not None and q.winfo_exists():
                q.attributes("-alpha", v / 255)
        except Exception:
            pass
        job = getattr(self, "_ov_save_job", None)              # save once the slider stops
        if job:
            self.root.after_cancel(job)
        self._ov_save_job = self.root.after(400, self._ov_save)

    def _ov_save(self):
        self._ov_save_job = None
        self.tracker_save()
        self.overlay.save_settings()

    def on_ingame_clock(self):
        """2.39.0: the clock + date line on the Session timer, on or off."""
        self.tracker_cfg()["clock"] = bool(self.ingame_clock_var.get())
        self.tracker_save()
        if getattr(self, "mg_win", None) is not None:
            self.merged_build()

    def on_update_options(self, which="update"):
        if which == "update" and self.auto_update_var.get():     # installing automatically includes checking
            self.auto_check_var.set(True)
        if which == "check" and not self.auto_check_var.get():   # no checking = no installing either
            self.auto_update_var.set(False)
        SETTINGS["auto_check_updates"] = bool(self.auto_check_var.get())
        SETTINGS["auto_update"] = bool(self.auto_update_var.get())
        save_json("settings.json", SETTINGS)
        self._say("Saved: " + ("updates install by themselves when the app starts." if SETTINGS["auto_update"] else
                               "the app looks for updates when it starts." if SETTINGS["auto_check_updates"] else
                               "updates only when you press Check for updates."), 8)

    def fill_hotkeys(self):
        from .overlay import key_label, parse_key
        f, P2 = self.hk_frame, C["panel2"]
        clash_keys = set()
        seen = {}
        entries = list(self.all_hotkeys())
        for what, key, where, kid in entries:
            k = parse_key(key) if key and key != "Ctrl+Alt+C" else None
            if k:
                if k in seen:
                    clash_keys |= {seen[k], what}
                seen.setdefault(k, what)
        # UI rule 22: the same rows (a key was set, a clash came or went) - the boxes keep their place and the
        # keyboard; only the words, the colors and the keys change. A row added or taken away: built again.
        sig = tuple((what, where, kid, "" if kid and kid != "checks:look_key" else key,
                     what in clash_keys if not kid else None) for what, key, where, kid in entries)
        old = getattr(self, "_hk_sig", None)
        if sig == old and all(kc.winfo_exists() for _l, kc in getattr(self, "hk_rows", {}).values()) and self.hk_vars:
            for what, key, where, kid in entries:
                row = self.hk_rows.get(kid) if kid else None
                if row is None:
                    continue
                lab, kc = row
                col = C["red"] if what in clash_keys else C["text"]
                set_cfg(lab, fg=col, text=hk_clash_text(what, what in clash_keys))
                v = self.hk_vars.get(kid)
                if v is not None and v.get() != key and not kc.waiting:
                    v.set(key)
                kc.show()
                if what in clash_keys:
                    kc.config(fg=col)
            self._hk_refused_paint()
            return
        self._hk_sig = sig
        f.grid_columnconfigure(3, weight=1)                        # r227: the room a refusal line runs into
        for w in f.winfo_children():
            w.destroy()
        self.hk_vars = {}
        i, group = 0, None
        self.hk_rows, self.hk_refused_rows = {}, {}
        chat_said = False
        for what, key, where, kid in self.all_hotkeys():
            if where == "Chat commands":                          # 2.116.0: set in Chat commands, just below
                if not chat_said:
                    tk.Label(f, text="CHAT COMMANDS", bg=P2, fg=C["accent"], font=("Segoe UI", 9, "bold"),
                             anchor="w").grid(row=i, column=0, columnspan=3, sticky="w", pady=(10 if i else 0, 2))
                    i += 1
                    chat_said = True
                continue
            if where == "Overlay" and group != "Overlay" and hasattr(self, "rx_keys"):   # 3.3.0 owner: + Add, as
                if group != "Regex":                              # Chat commands has - pick a favorite, then its key
                    tk.Label(f, text="REGEX", bg=P2, fg=C["accent"], font=("Segoe UI", 9, "bold"), anchor="w").grid(
                        row=i, column=0, columnspan=3, sticky="w", pady=(10 if i else 0, 2))
                    i += 1
                ttk.Button(f, text="+ Add a Regex key", style="Quiet.TButton", command=self.hk_rx_add).grid(
                    row=i, column=0, sticky="w", padx=(12, 0), pady=(2, 0))
                i += 1
            if where != group:                                    # 2.57.0: a heading per group
                group = where
                tk.Label(f, text=group.upper(), bg=P2, fg=C["accent"], font=("Segoe UI", 9, "bold"), anchor="w").grid(
                    row=i, column=0, columnspan=3, sticky="w", pady=(10 if i else 0, 2))
                i += 1
            col = C["red"] if what in clash_keys else C["text"]
            lab = tk.Label(f, text=hk_clash_text(what, what in clash_keys), bg=P2, fg=col, anchor="w",
                           justify="left", wraplength=360)
            lab.grid(row=i, column=0, sticky="w", padx=(12, 12))      # (wraps: the Read Key's line fits the Drawer)
            if kid in getattr(self, "HOTKEY_TIPS", {}):
                Tooltip(lab, self.HOTKEY_TIPS[kid])
            if kid:
                v = tk.StringVar(value=key)
                self.hk_vars[kid] = v
                kc = KeyCapture(f, v, width=16, on_change=lambda t: self.root.after(10, self.save_hotkeys),   # 2.0 beta 16
                                allow_esc=kid == "checks:pc_close_key")
                kc.grid(row=i, column=1, sticky="w", pady=1)
                self.hk_rows[kid] = (lab, kc)
                if what in clash_keys:
                    kc.config(fg=col)
            else:
                tk.Label(f, text=key_label(key) if key else "-", bg=P2, fg=col, anchor="w", font=(MONO, 9)).grid(
                    row=i, column=1, sticky="w")
            if not kid:
                tk.Label(f, text="the game's own copy - always on", bg=P2, fg=C["muted"], wraplength=120,
                         justify="left", font=("Segoe UI", 9)).grid(row=i, column=2, sticky="w", padx=(12, 0))
            elif kid.startswith("rxkey:"):                         # r74 owner: a Regex key can be removed too
                xb = tk.Label(f, text="✕", bg=P2, fg=C["muted"], cursor="hand2", padx=4,   # r75: a small ×
                              font=("Segoe UI", 10))
                xb.grid(row=i, column=2, sticky="w", padx=(8, 0))
                xb.bind("<Button-1>", lambda e, n=int(kid.split(":")[1]): self.hk_rx_remove(n))
                xb.bind("<Enter>", lambda e, x=xb: x.configure(fg=C["red"]))
                xb.bind("<Leave>", lambda e, x=xb: x.configure(fg=C["muted"]))
                Tooltip(xb, "Remove this Regex key")
            elif kid == "checks:drawer_key":                       # d16 (owner): the F3 hint beside the Drawer key
                tk.Label(f, text="If this key switches your keyboard layout, set F3.", bg=P2, fg=C["muted"],
                         wraplength=160, justify="left", font=("Segoe UI", 9)).grid(row=i, column=2, sticky="w",
                                                                                    padx=(12, 0))
            elif kid == "checks:look_key":                         # GGG policy: no Read Key = no screen reads
                cell = tk.Frame(f, bg=P2)
                cell.grid(row=i, column=2, sticky="w", padx=(12, 0))
                from . import newchip as _NEW                      # 3.0.0: NEW until opened or used
                _NEW.chip(cell, "Read Key").pack(side="left", padx=(0, 8))
                if not key:
                    tk.Label(cell, text="○ Not set - nothing reads the screen", bg=P2, fg=C["muted"], wraplength=100,
                             justify="left", font=("Segoe UI", 9)).pack(side="left")
            elif kid in ("checks:pc_key", "overlay:hideout_key"):  # 3.3.2: players who move with WASD (3.4.0: F5)
                tk.Label(f, text="If your character moves when you press it, pick another key.", bg=P2,
                         fg=C["muted"], wraplength=200, justify="left", font=("Segoe UI", 9)).grid(
                    row=i, column=2, sticky="w", padx=(12, 0))
            if kid:                                                # r225: a refused key says why under its own box
                i += 1                                             # r227: one line under the box and the hint, to
                why = tk.Label(f, text="", bg=P2, fg=C["red"], anchor="w", justify="left", width=1,   # the row's end;
                               font=("Segoe UI", 9))               # width 1 so it never widens the columns above
                why.grid(row=i, column=1, columnspan=3, sticky="ew", pady=(0, 2))
                why.grid_remove()
                self.hk_refused_rows[kid] = why
            i += 1
        self._hk_refused_paint()

    def _hk_refused_paint(self):
        """Each row's refusal line: shown under the box it refused, until the next change; hidden otherwise."""
        said = getattr(self, "_hk_refused", {}) or {}
        for kid, why in getattr(self, "hk_refused_rows", {}).items():
            if kid in said:
                set_cfg(why, text=said[kid])
                why.grid()
            else:
                why.grid_remove()

    def hk_rx_add(self):
        """+ Add a Regex key: a menu of your Regex favorites; the one you pick gets a key (Regex › Key… does the same)."""
        favs = [f for f in getattr(self, "rx_favs", []) or [] if f.get("name")]
        from .listkit import _menu
        from .style import menu_popup
        menu = _menu(self.root)
        if not favs:
            menu.add_command(label="No Regex favorites yet.", state="disabled")
        for fv in favs:
            menu.add_command(label=f"{fv['name']}  ·  {fv.get('kind', '').title()}",
                             command=lambda fv=fv: self.rx_key_assign(f"preset:{fv['kind']}:{fv['name']}"))
        x, y = self.root.winfo_pointerxy()
        menu_popup(menu, x, y)

    def hk_rx_remove(self, n):
        ks = self.rx_keys() if hasattr(self, "rx_keys") else []
        if 0 <= n < len(ks):
            del ks[n]
            save_json("settings.json", SETTINGS)
            try:
                self.overlay.rebind()
            except Exception:
                buglog.caught()
            self.fill_hotkeys()

    def hotkeys_open(self, kid=None):
        """2.57.0: Settings › Keybinds (2.127.0: was Keys), where every key is set - the row asked for is lit up for a moment."""
        self.shell.open("settings")
        try:
            self.set_nb.select(self.set_nb.titles.index("Keybinds"))
        except (ValueError, AttributeError, tk.TclError):
            pass
        if kid:                                    # 3.3.0 owner: the row was not lit. The tab builds its rows as
            self.root.after(150, lambda: self._hotkey_row_show(kid))     # it opens, so it is lit once they exist.

    def game_title_say(self, text):
        lab = getattr(self, "game_title_msg", None)
        if lab is not None:
            lab.config(text=text)

    def game_title_detect(self, lister=None):
        """-> the title found, or "". The game is told by its window class, not its title."""
        from . import gamewin
        found = gamewin.detect(lister)
        if not found:
            self.game_title_say("! The game is not open. Start it, then click Detect.")
            return ""
        self.ov_vars["poe_title"].set(found)
        self.ov_save()
        self.game_title_say(f"✓ Found the game: {found}")
        return found

    def _hotkey_row_show(self, kid, secs=3.0):
        """Scroll one key's row into view and light it for a moment: a mark and a color, never color alone."""
        row = getattr(self, "hk_rows", {}).get(kid)
        if not row:
            return False
        lab, box = row
        try:
            self.root.update_idletasks()
            w = lab
            while w is not None and not hasattr(w, "canvas"):
                w = getattr(w, "master", None)
            if w is not None and getattr(w, "inner", None) is not None:
                total = max(1, w.inner.winfo_height())
                y = lab.winfo_rooty() - w.inner.winfo_rooty()
                w.canvas.yview_moveto(max(0.0, (y - 60) / total))
            was = lab.cget("text")
            if not str(was).startswith("▶ "):
                lab.config(text="▶ " + str(was))
            lab.config(bg=C["accent"], fg="#1a1206")

            def unlit():
                if lab.winfo_exists():
                    lab.config(bg=C["panel2"], fg=C["text"], text=was)
            self.root.after(int(secs * 1000), unlit)
            box.focus_set()
        except (tk.TclError, AttributeError):
            return False
        return True

    def hotkeys_defaults(self):
        """2.127.0 (feedback: a way back in case anything goes wrong): every keybind back to the app's own - after a
        yes. The
        keys of your own chat commands and Regex keys stay (they have no default); the Read Key is Ctrl+Shift+R again."""
        from .tracker_page import DEFAULT_HOTKEYS
        if not messagebox.askyesno("Keybinds", "Set every keybind back to the default?\n\nYour chat command "
                                   "keys and Regex keys stay as they are. The Read Key goes back to Ctrl+Shift+R.", parent=self.dlg_parent()):
            return False
        for kid, key in DEFAULT_HOTKEYS.items():
            v = self.hk_vars.get(kid)
            if v is not None:
                v.set(key)
        self.save_hotkeys()
        self._say("Keybinds are back to the defaults.", 8)
        return True

    def save_hotkeys(self):
        from .overlay import parse_key, MOUSE_VKS, key_label
        from .core import keyclash
        bad, look_why, taken, refused = [], None, None, {}
        rows = self.all_hotkeys()
        now = {kid: key for _w, key, _g, kid in rows if kid}
        names = {kid: what for what, _k, _g, kid in rows if kid}
        soon = [(what, self.hk_vars[kid].get().strip() if kid in self.hk_vars else key, kid)
                for what, key, _g, kid in rows]
        for kid, v in self.hk_vars.items():
            txt = v.get().strip()
            if txt and not parse_key(txt):
                bad.append(txt)
                continue
            where, key = kid.split(":")
            if kid != "checks:look_key" and txt != (now.get(kid) or "").strip():
                why = keyclash.problem(kid, txt, soon, parse_key, MOUSE_VKS, key_label)
                if why:                                            # B-3: one press does one thing
                    taken = taken or (names.get(kid, ""), why)
                    refused[kid] = f"✖ {names.get(kid, '')} not changed: {why}"
                    v.set(now.get(kid) or "")                      # the old key stays
                    continue
            if kid == "checks:look_key":                           # GGG policy: a key only for this (look_page)
                if txt != self.look_key():
                    look_why = self.look_key_save(txt)
                    if look_why:
                        v.set(self.look_key())                     # the old one stays
                        refused[kid] = "✖ Read Key not changed: " + look_why
                continue
            if where == "rxkey":                                   # 2.132.7: Regex keys (no key = a free slot)
                ks = self.rx_keys() if hasattr(self, "rx_keys") else SETTINGS.setdefault("regex_keys", [])
                if int(key) < len(ks):
                    ks[int(key)]["key"] = txt
                continue
            if where == "cmd":                                     # 2.57.0: chat command keys are set here too
                cmds = self.overlay.cfg.get("commands", []) or []
                n = int(key)
                if n < len(cmds):
                    cmds[n]["key"] = txt
                    rows = getattr(self, "ov_cmd_vars", [])
                    if n < len(rows) and rows[n][1].get() != txt:
                        rows[n][1].set(txt)
                continue
            if where == "checks":
                SETTINGS[key] = txt
            elif where == "overlay":
                self.overlay.cfg[key] = txt
                if hasattr(self, "ov_vars") and key in self.ov_vars:
                    self.ov_vars[key].set(txt)
            else:
                self.tracker_cfg()[key] = txt
                if hasattr(self, "tk_key_vars") and key in self.tk_key_vars:
                    self.tk_key_vars[key].set(txt)
        self.overlay.rebind()
        self.overlay.save_settings()
        save_json("settings.json", SETTINGS)
        for refresh in ("_tk_keys_text", "_rx_key_text", "_chat_keys_text", "_pc_key_text",
                        "_ovh_state_paint",                       # (nav phase 2: the Overlay page's ON line names F6)
                        "_drawer_key_text"):                      # (drawer build: the Drawer key, the strip)
            if hasattr(self, refresh):                             # 2.57.0: the places that show a key
                try:
                    getattr(self, refresh)()
                except Exception:
                    buglog.caught()
        self._hk_refused = refused                                 # r225: kept until the next change
        self.fill_hotkeys()
        clash = self.hotkey_clashes()
        self.hk_msg.config(text=("✖ Not understood: " + ", ".join(bad)) if bad else
                           ("✖ Read Key not changed: " + look_why) if look_why else
                           (f"✖ {taken[0]} not changed: {taken[1]}") if taken else
                           ("⚠ Saved, but: " + "; ".join(clash)) if clash else "✔ Saved.",
                           fg=C["red"] if bad or clash or look_why or taken else C["green"])

    def pick_wallpaper(self):
        path = filedialog.askopenfilename(parent=self.root, title="Choose a wallpaper",
                                          filetypes=[("Pictures", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"), ("All files", "*.*")])
        if path:
            self.shell.set_wallpaper(path)

    def on_desktop_icons(self):
        """(Before 2.0 beta 21 a checkbox; now Appearance > Launcher.)"""
        self.shell.set_launcher("both" if self.icons_var.get() else "dock")
        if hasattr(self, "launcher_var"):
            self.launcher_var.set(dict(self.shell.LAUNCHERS)[self.shell.cfg["launcher"]])
        save_json("settings.json", SETTINGS)

    # ---------------- 2.59.0: Settings › Price checking - one home for the price check settings
    def pc_vars(self):
        """The Price checking settings' variables, made once and shared by Settings and the Price checks toolbar
        (whichever is built first makes them)."""
        if getattr(self, "pop_var", None) is not None:
            return
        from .pricefmt import PRICE_UNITS
        self.pop_var = tk.BooleanVar(value=SETTINGS["popups"])
        self.snd_var = tk.BooleanVar(value=SETTINGS["sound"])
        self.copy_var = tk.BooleanVar(value=SETTINGS["auto_copy"])
        self.status_var = tk.StringVar(value=SETTINGS["status"])
        self.age_var = tk.StringVar(value=SETTINGS["age"])
        self.unit_var = tk.StringVar(value=dict(PRICE_UNITS).get(SETTINGS.get("price_unit") or "auto", PRICE_UNITS[0][1]))

    def pc_rules_text(self):
        lbl = getattr(self, "pc_rules_lbl", None)
        if lbl is None:
            return
        try:
            lbl.config(text=f"Pricing from {SETTINGS['status']} · listed within {SETTINGS['age']}")  # (2.125.5: no
        except tk.TclError:                                                                        # valuable-mod amount)
            pass

    def settings_open(self, page, anchor=None):
        """Settings at a page, scrolled to a part of it (anchor: a key in self.set_anchors) which is lit for a moment."""
        self.shell.open("settings")
        try:
            self.set_nb.select(self.set_nb.titles.index(page))
        except (ValueError, AttributeError, tk.TclError):
            return
        w = anchor if isinstance(anchor, tk.Misc) else getattr(self, "set_anchors", {}).get(anchor)
        if w is None:
            return
        w = getattr(w, "section_outer", w)                 # 2.69.0: the whole section (its strip and frame)
        try:
            sa = self.settings_pages[page][0]
            self.root.update_idletasks()
            h = max(1, sa.inner.winfo_height())
            sa.canvas.yview_moveto(max(0, w.winfo_y() - 8) / h)
            old = w.cget("highlightbackground")
            w.config(highlightbackground=C["accent"])
            self.root.after(1500, lambda: w.winfo_exists() and w.config(highlightbackground=old))
        except (tk.TclError, KeyError, AttributeError):
            pass

    def settings_index(self):
        """[(page, section frame, its title, all its words)] - built the first time you search."""
        out = []

        def words(w, acc):
            for c in w.winfo_children():
                try:
                    t = c.cget("text")
                    if t:
                        acc.append(str(t))
                except tk.TclError:
                    pass
                words(c, acc)
            return acc
        for page, (_sa, wrap) in self.settings_pages.items():
            for f in wrap.winfo_children():
                acc = words(f, [])
                title = getattr(f, "section_title", None)     # 2.69.0: the title is drawn on the header strip
                if getattr(f, "section_note", ""):
                    acc.append(f.section_note)                # 2.120.0: the whole note (most of it is in the ⓘ)
                if title:
                    acc.insert(0, title)
                if acc:
                    out.append((page, f, acc[0].strip()[:60], " ".join(acc).lower() + " " + page.lower()))
        return out

    def settings_search(self, go=False):
        q = self.set_q.get().strip().lower()
        for w in self.set_hits.winfo_children():
            w.destroy()
        if not q:
            self.set_hits.pack_forget()
            return []
        if self.set_index is None:
            self.set_index = self.settings_index()
        hits = [h for h in self.set_index if all(word in h[3] for word in q.split())]
        if go and hits:
            self.set_q.set("")
            self.settings_open(hits[0][0], hits[0][1])
            return hits
        self.set_hits.pack(fill="x", padx=12, pady=(4, 0), before=self.set_nb)
        if not hits:
            tk.Label(self.set_hits, text="Nothing found.", bg=C["panel"], fg=C["muted"]).pack(anchor="w")
        for page, f, title, _t in hits[:8]:
            lb = tk.Label(self.set_hits, text=f"{page} › {title}", bg=C["panel"], fg=C["accent"], cursor="hand2",
                          font=("Segoe UI", 9, "underline"), anchor="w")
            lb.pack(anchor="w")
            lb.bind("<Button-1>", lambda e, p=page, w=f: (self.set_q.set(""), self.settings_open(p, w)))
        return hits

    def on_copy_marker(self, preview=False):
        SETTINGS["copy_marker"] = bool(self.mark_var.get())
        if preview:                                          # show it next to the box for 2 s
            try:
                from .copymark import CopyMarker
                if getattr(self, "copy_marker", None) is None:
                    self.copy_marker = CopyMarker(self.root)
                self.copy_marker.show(self.root.winfo_pointerx() + 30, self.root.winfo_pointery(), secs=2,
                                      colour=self.marker_colour())
            except Exception:
                buglog.caught()
        try:
            SETTINGS["copy_marker_secs"] = max(1, min(600, int(float(self.mark_secs.get()))))
        except (ValueError, AttributeError):
            pass
        if hasattr(self, "mark_hold"):
            SETTINGS["copy_marker_hold"] = bool(self.mark_hold.get())
        save_json("settings.json", SETTINGS)
        if not SETTINGS["copy_marker"] and getattr(self, "copy_marker", None):
            self.copy_marker.clear()
