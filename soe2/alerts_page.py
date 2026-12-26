"""Alerts while you play (2.10.0): the helpers' alerts, their options on Settings › Overlay and their switches in Quick settings.

Breach: the game writes its Hiveblood warnings to its own log, Client.txt (seen in real PoE 2 logs, Oct 2026):
    : <brequelwarning>{Stored Hiveblood is almost at the maximum!}
    : <brequelwarning>{Cannot store any more Hiveblood! Go to the Genesis Tree to consume it.}
Both are easy to miss in the middle of a Breach. This follows Client.txt (only new lines, about once a second - the
same way the Session tracker does) and shows a banner over the game: an "almost full" one, and a stronger "full"
one. Nothing is read from the game itself and no keys are sent. 2.131.0: every alert is the alert card (alertcard.py) - before, a banner was big flashing text over the game,
no box; clicks go through it. It goes after a few seconds, or as soon as you open the Genesis Tree.

Remnant (2.37.0): the Expedition Remnant Price Checker (remnant.py / remnant_page.py).

GGG policy (Nov 2026): Ritual, Temple, Expedition, Favours prices and every other helper that reads the screen
reads it once per press of the Read Key (look_page.py, screenread.py) - none of them watches by itself any more.
(The Delirium helper is gone: its End Delirium check was a screen read of its own.)"""
import os
import sys
import time
import tkinter as tk
from tkinter import ttk

from . import buglog
from .config import P, save_json, SETTINGS
from .gamelog import area_kind as gl_area_kind, find_log, LogReader
from .style import C, Tooltip
from .ui.dropdown import dropdown
from .ui.sortable import sortable
from . import cleanguard as _cleanguard
from . import temple as _TMl
from .ui import fieldmark
from .helpers import linkcatch_win as _LCW

REPEAT_SECS = 45          # the game repeats a warning (twice in 2 s, then every ~15 s when full): one banner per level
RETRY_TICKS = 15          # Client.txt not found: look again every this many seconds
LEVELS = {
    # 2.131.0 (feedback: a more elegant solution than giant bold flashing letters): the alert card's title,
    # its detail line, its mark and its color (alertcard.py)
    "almost": ("Hiveblood almost full", "Spend it at the Genesis Tree", "!", "#d86bd0"),
    "full": ("Hiveblood is full", "Go to the Genesis Tree to consume it", "!", "#ff5a5a"),
    # 2.11.0: you left a map after the game warned and haven't opened the Genesis Tree since
    "leave": ("Spend your Hiveblood", "It was almost full when you left the map: visit the Genesis Tree", "!",
              "#ffb347"),
    "sample": ("Sample alert", "A sample - this is where alerts show", "!", "#ff6a5a"),   # Settings › alert card
}
DOT = {"on": "#5ee08a", "off": "#6b7690", "warn": "#ffb347"}
TRANSPARENT = "#010203"
# 2.12.1: then it goes by itself (like END DELIRIUM). 2.129.1 (feedback: the tribute one stayed too long): 4 s
BANNER_SECS = {"almost": 8, "full": 10, "leave": 8}


def _hwnd(win):
    import ctypes
    u = ctypes.windll.user32
    u.GetParent.restype = ctypes.c_void_p
    u.GetParent.argtypes = [ctypes.c_void_p]
    return u.GetParent(win.winfo_id()) or win.winfo_id()


def never_active(win):
    """The window takes clicks and never the keyboard: the game stays in front (Windows)."""
    click_through(win, through=False)


def click_through(win, through=True):
    """Clicks go through to the game and it never takes the keyboard (Windows) - as the Delirium alert does."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        h = _hwnd(win)
        u.SetWindowLongW(h, -20, u.GetWindowLongW(h, -20) | 0x80 | 0x08000000 | (0x80020 if through else 0))
    except Exception:
        buglog.caught()


def force_topmost(win):
    if sys.platform != "win32":
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_uint]
        u.SetWindowPos(_hwnd(win), ctypes.c_void_p(-1), 0, 0, 0, 0, 0x1 | 0x2 | 0x10)
    except Exception:
        buglog.caught()


def game_rect(title="Path of Exile 2", dpi_hwnd=None, raw=False):
    """-> (left, top, width, height) of the game window, or None (then the main screen is used). Read in the app
    window's DPI awareness (3.4.1 owner, monitors: gamemon - from any thread, in the pixels the app's windows are
    placed in); dpi_hwnd: in that window's. raw: in the calling thread's own (gamemon.layout's real pixels)."""
    if not raw and sys.platform == "win32":
        from .drawer import root_dpi
        from .gamemon import UI_HWND
        hw = dpi_hwnd or UI_HWND[0]
        if hw:
            with root_dpi(hw):
                return game_rect(title, raw=True)
    if sys.platform.startswith("linux"):
        from .linsys import game_rect as _gr
        return _gr(title)
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        found = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        def cb(hwnd, _):
            if u.IsWindowVisible(hwnd):
                n = u.GetWindowTextLengthW(hwnd)
                if n:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    u.GetWindowTextW(hwnd, buf, n + 1)
                    from .overlay import title_is_game       # (exact title; a cloud-gaming window too)
                    if title_is_game(buf.value, title):
                        r = wintypes.RECT()
                        u.GetWindowRect(hwnd, ctypes.byref(r))
                        found.append((r.left, r.top, r.right - r.left, r.bottom - r.top))
                        return False
            return True
        u.EnumWindows(cb, 0)
        return found[0] if found and found[0][2] > 200 and found[0][3] > 200 else None
    except Exception:
        return None


def breach_level(text):
    """The game's warning text -> "full" or "almost"."""
    t = (text or "").lower()
    return "full" if "cannot store" in t or "any more" in t else "almost"


# 2.119.0 (UX pass): what each helper does, in one line - under its name on Helpers, and (2.124.0) the tip on its
# Quick settings chip
LOOK = "{look}"                     # GGG policy (Nov 2026): the Read Key's name goes here (look_page.LookPage)
LENS_LOCKED_LINE = "Not available yet."     # 3.4.0 owner: beside the grayed Vaal Lens switch
# 3.3.0 owner: each line was long and said "Press your Read Key" again and again. A helper's line now says only
# what it does, in his words. Where to press is said once, in its status line on Helpers, and in HELPER_HOW for
# the tooltips that have no status line.
from .core.linkcatch import WORDS as _LC_WORDS  # noqa: E402  the words of Link Catcher live in one place
HELPER_BLURBS = {"breach": "Better alerts for full Hiveblood.",
                 "ritual": "Ritual price checker for the Favours window.",
                 "remnant": "Remnant price checker, Runeshape tooltips and rumor help.",
                 "focus": "Your League Plan goal and its reminders, on the Overlay.",
                 "campaign": "Campaign route, next step and missed rewards.",
                 "whispers": "A card when someone whispers to buy your item.",
                 "desecrate": "Shows mod tiers over the Desecration options.",
                 "topup": "Says what is running low after a map.",
                 "breaks": "A nudge to rest after a long stretch of play.",
                 "mapprofit": "What each map earned.",
                 "temple": "Reads your crystal count from the Temple Console.",
                 "music": "Previous, play, pause and next for any music player.",   # 2.134.0
                 "sekhemas": "Room, affliction and boon legend.",
                 "mapboss": "Names the boss of the map you're in.",
                 "linkcatch": _LC_WORDS["blurb"]}                                  # BETA, core/linkcatch.py
HELPER_HOW = {"ritual": f"Press {LOOK} with a Ritual altar's Favours window open.",
              "remnant": f"Press {LOOK} with an Expedition remnant's book open.",
              "desecrate": f"Press {LOOK} at The Well of Souls.",
              "topup": f"Back from a map, open your inventory and press {LOOK}.",
              "mapprofit": f"Back from a map, open your inventory and press {LOOK}.",
              "temple": f"Press {LOOK} with the Temple Console open in Vaal Ruins.",
              "sekhemas": f"Press {LOOK} on the trial map.",
              "mapboss": f"Press {LOOK} in a map or on a map on the Atlas."}


from .look_page import UNSET_STATUS  # noqa: E402  (the helpers' status line while no Read Key is set)
LOOK_HELPERS = tuple(HELPER_HOW)                    # the helpers that need the Read Key


def helper_blurb(key, look="your Read Key"):
    """A helper's one line: what it does."""
    return HELPER_BLURBS[key].replace(LOOK, look)


def helper_tip(key, look="your Read Key"):
    """What a helper does and, for one that reads the screen, where to press the Read Key."""
    how = HELPER_HOW.get(key)
    return helper_blurb(key, look) + (" " + how.replace(LOOK, look) if how else "")


class AlertsPage:
    def _helper_line_no_key(self, txt):
        """A helper's status line without the key's own name: "your Read Key (Ctrl+Shift+R)" -> "your Read Key"."""
        try:
            named = self.look_key_text()
        except Exception:
            return txt
        return str(txt).replace(named, "your Read Key") if "(" in named else txt


    """Mixed into App."""

    # ================================================================ settings
    def breach_cfg(self):
        c = SETTINGS.setdefault("breach_alert", {})
        c.setdefault("on", True)     # 2.118.0: on by default (a new install; yours is kept)
        c.setdefault("sound", True)
        c.setdefault("pending", None)              # 2.11.0: "almost" / "full" since the last warning, until the tree
        return c

    def ritual_cfg(self):
        """The Ritual helper: on / off (Favours prices read on a Read Key press - favours_page.py)."""
        c = SETTINGS.setdefault("ritual_alert", {})
        c.setdefault("on", True)     # 2.118.0: on by default (a new install; yours is kept)
        return c

    def log_wanted(self):
        """Client.txt is followed while a helper needs it (Breach: Hiveblood warnings; Ritual: where you are)."""
        from . import whispers as _W
        return bool(self.breach_cfg().get("on") or self.ritual_cfg().get("on") or self.ws_cfg().get("on")
                    or self.remnant_cfg().get("on") or _W.cfg()["on"]
                    or (hasattr(self, "fl_counting") and self.fl_counting())      # 2.45.0: the Strat Tracker's runs
                    or bool(SETTINGS.get("topup", {}).get("on"))                  # 2.131.0: Top Up (hideout / town)
                    or bool(SETTINGS.get("map_profit", {}).get("on"))             # 2.132.0: Map profit (maps)
                    or self.temple_on()                                           # 2.132.1: the Temple Helper (areas)
                    or bool(SETTINGS.get("sekhemas", {}).get("on"))               # Trial of the Sekhemas (the trial)
                    or bool(SETTINGS.get("map_boss", {}).get("on"))               # 3.3.0 Map Boss (which map)
                    or _LCW.LC.active())                                          # Link Catcher BETA: chat links

    def alerts_init(self):
        """At start-up (start_utilities): the Breach watcher runs whether or not the tracker window was opened."""
        if getattr(self, "_alerts_ready", False):
            return
        self._alerts_ready = True
        self.br_reader, self.br_last, self.br_win, self.br_level = None, {}, None, None
        self.br_ticks, self._br_ticking, self.br_note = 0, False, ""
        self.br_area = None                        # 2.11.0: "map" / "hideout" / "town" / "other" - where you are
        if self.log_wanted():
            self.root.after(1500, self.breach_start)
        # (GGG policy, Nov 2026: Ritual, Expedition, Top Up, Temple ... read on a Read Key press - nothing starts here)
        self.root.after(3000, self.topup_take_supplies)  # 2.131.2: League Plan's Map supplies move here (once)

    # ================================================================ their options (Settings › Overlay)
    # nav phase 2: every helper in ONE table - Break reminders, Top Up Reminders and Map profit were rows below it.
    # (key, row label) per group; a BETA helper (features.BETA_HELPERS) is said in its gray line, not a chip
    # (owner: Map profit is Play; Music is in a last group, Misc. Quick settings and Setup use these groups too.)
    HELPER_GROUPS = (("In maps", ("breach", "ritual", "remnant", "temple", "sekhemas", "mapboss")),
                     ("Play", ("desecrate", "campaign", "focus", "topup", "breaks", "mapprofit")),
                     ("Trading", ("whispers",)),
                     ("Misc", ("linkcatch", "music")))
    # 3.0.6 audit (one name per feature): the names.py names - the table, Quick settings' chips and Setup use these
    HELPER_NAMES = {"breach": "Breach", "ritual": "Ritual", "remnant": "Expedition",
                    "focus": "League Plan", "campaign": "Campaign Helper", "whispers": "Trade Whisper Watcher",
                    "desecrate": "Desecration Helper", "temple": "Temple Helper", "music": "Music Controls",
                    "topup": "Top Up Reminders", "breaks": "Break reminders", "mapprofit": "Map profit",
                    "sekhemas": "Trial of the Sekhemas", "mapboss": "Map Boss", "linkcatch": "Link Catcher"}

    def build_helper_options(self, box):
        """Settings › Overlay › Helper options (owner, 25 Dec 2026: "Agree with main for now"): how each helper works, a
        row each. Quick settings has every helper's switch and their one Sound."""
        from . import alertcard as _AC, breaks as _BR, features as _FEAT
        from .style import flowify
        self.alerts_init()
        P2, sm = C["panel2"], ("Segoe UI", 9)
        self.look_needed(box, P2).pack(fill="x")               # (no Read Key yet: one line, Set the Read Key)
        # Client.txt not found: one line here, not one on every helper
        ban = tk.Frame(box, bg=C["warn_bg"], padx=8, pady=8, highlightthickness=1, highlightbackground=C["red"])
        tk.Label(ban, text="⚠ The game's log, Client.txt, wasn't found. Breach, Ritual, Campaign, Trade whispers and "
                           "more need it.", bg=C["warn_bg"], fg=C["text"], font=sm, anchor="w", justify="left",
                 wraplength=520).pack(side="left", fill="x", expand=True)
        find_it = ttk.Button(ban, text="Find it…", command=self.tracker_pick_log)
        find_it.pack(side="right", padx=(8, 0))
        warn = tk.Frame(box, bg=P2)                            # (a helper that can't work now says so here)
        warn.pack(fill="x")
        tk.Frame(warn, bg=P2, height=1).pack()
        self.al_log_banner, self.al_log_after = ban, warn
        names, beta = self.HELPER_NAMES, set(_FEAT.BETA_HELPERS)
        self.al_rows, self.al_options = {}, {}
        for _g, keys in self.HELPER_GROUPS:
            for key in keys:
                self.al_rows[key] = {"on": tk.BooleanVar(value=self.helper_switch_on(key)), "sound": tk.BooleanVar(value=True),
                                     "status": tk.Label(warn, text="", bg=P2, fg=C["red"], font=sm, anchor="w",
                                                        justify="left", wraplength=560),
                                     "what": helper_blurb(key, self.look_key_text()), "note": "", "chips": []}

        def line(name):
            r = tk.Frame(box, bg=P2)
            r.pack(fill="x", pady=4)
            tk.Label(r, text=name, bg=P2, fg=C["text"], font=("Segoe UI", 10, "bold"), width=22, anchor="w").pack(side="left")
            rest = tk.Frame(r, bg=P2)
            rest.pack(side="left", fill="x", expand=True)
            self.al_options[name] = rest
            return rest

        def button(r, text, cmd, tip=""):
            b = ttk.Button(r, text=text, command=cmd)
            b.pack(side="left", padx=(0, 8))
            if tip:
                Tooltip(b, tip)
            return b

        def switch(r, key, text, on, fn, tip):
            v = tk.BooleanVar(value=bool(on))
            b = ttk.Checkbutton(r, text=text, variable=v, style="Card.TCheckbutton", command=lambda: fn(v))
            b.pack(side="left", padx=(0, 16))
            b.var = v
            b.tip_tpl = tip                                    # (a tip naming the Read Key follows the setting)
            b._tip = Tooltip(b, tip.replace(LOOK, self.look_key_text()))
            self.al_chips[text] = b
            self.al_rows[key]["chips"].append(b)
            return b
        self.al_chips = {}
        # where every helper's alert card shows, and how big
        acf, r = _AC.cfg(), line("Alerts show")
        for what, words, width in (("where", _AC.WHERE, 14), ("size", {k: v[0] for k, v in _AC.SIZES.items()}, 14)):
            v = tk.StringVar(value=words[acf[what]])
            cb = dropdown(r, v, list(words.values()), width=width, on_pick=lambda _v, w=what, d=words, v=v: self.alert_card_set(
                w, next(k for k, t in d.items() if t == v.get())))
            cb.pack(side="left", padx=(0, 8))
            Tooltip(cb, "Where helper cards show on the Overlay; trade whisper cards stay at the top." if what == "where"
                    else "How big the alert card is.")
            setattr(self, f"al_card_{what}", cb)
        button(r, "Test", self.alert_card_test, "Shows a sample alert card on the Overlay.")
        flowify(r)
        self.al_rfilter_link = button(line(names["ritual"]), "Filter in the Ritual window…", self.ritual_filter_open,
                                      "The game's hidden setting that applies your loot filter in the Ritual Favours window.")
        r = line(names["remnant"])
        self.al_rru = switch(r, "remnant", "Island rumors", self.remnant_cfg().get("rumours", True), lambda v: self.ru_changed(v.get()),
                             f"Press {LOOK} in your hideout with the Uncharted Waters card open: each rumor gets the island "
                             f"it leads to and your Map Library rank for it.").var
        self.al_rtips = switch(r, "remnant", "Runeshape tips", self.remnant_cfg().get("tips", True),
                               lambda v: self.remnant_tips_changed(v.get()),
                               "A small list next to the prices: the S and A tier runeshapes players rate best for loot.").var
        flowify(r)
        r = line(names["temple"])                              # 3.4.0 owner: Vaal Lens, off and locked, with why
        lens = switch(r, "temple", "Vaal Lens", self.vaal_lens_on(), lambda v: v.set(self.vaal_lens_set(v.get())),
                      "Room plans on the Temple Console are off while Vaal Lens is being fixed.")
        self.al_lens = lens.var
        if _TMl.LENS_LOCKED:
            lens.state(["disabled"])
            self.al_lens_note = tk.Label(r, text=LENS_LOCKED_LINE, bg=P2, fg=C["muted"], font=sm)
            self.al_lens_note.pack(side="left")
        button(line(names["topup"]), "Items…", self.topup_items, "Your items and how many of each to keep.")
        r = line(names["breaks"])
        ev = tk.StringVar(value=f"{_BR.cfg()['every']} min")
        # (owner: more choices, and your own - pick one, or type minutes and press Enter)
        ecb = self.al_break_every = dropdown(r, ev, [f"{m} min" for m in _BR.EVERY], width=14, free=True)
        ecb.pack(side="left", padx=(0, 8))

        def every_set(_e=None):
            m = _BR.minutes(ev.get())
            if m is None:
                m = _BR.cfg()["every"]                         # (not a number: back to what it was)
            ev.set(f"{m} min")
            if m != _BR.cfg()["every"]:
                self.break_set("every", m)
        for seq in ("<<ComboboxSelected>>", "<Return>", "<FocusOut>"):
            ecb.bind(seq, every_set)
        Tooltip(ecb, "How often a break reminder comes while you play; type minutes and press Enter.")
        button(r, "Your reminders…", self.break_custom_open)   # 3.3.0 owner
        flowify(r)
        button(line("Rates"), "Pick currencies", self.ovr_pick, "The exchange rates the Overlay shows, in your order.")
        # every helper's own Test or Open, in one row
        tests = {"breach": lambda: self.breach_alert(test=True), "remnant": self.alerts_test_remnant,
                 "focus": lambda: self.ov_intro_setup("focus"), "campaign": self.camp_route_show,
                 "whispers": self.ww_show_test, "desecrate": self.alerts_test_desecrate,
                 "temple": self.temple_pad_test, "music": self.music_open,
                 "breaks": lambda: self.break_check(force=True), "topup": lambda: self.topup_remind(force=True),
                 "mapprofit": self.mp_list_open, "sekhemas": self.sek_test, "mapboss": self.mb_test,
                 "linkcatch": lambda: _LCW.open_window(self)}
        if _TMl.TEMPLE_LOCKED:                                  # 3.4.8 owner: nothing to test while it's off
            tests.pop("temple")
        r = line("Test a helper")
        have = [names[k] + (" · Beta" if k in beta else "") for _g, ks in self.HELPER_GROUPS for k in ks if k in tests]
        tv = tk.StringVar(value=have[0])
        dropdown(r, tv, have, width=24).pack(side="left", padx=(0, 8))

        def test():
            tests[next(k for k, n in names.items() if n == tv.get().split(" · ")[0])]()
        button(r, "Test", test)
        self.al_tests, self.al_test_pick, self.al_test_run = tests, tv, test
        r = line("Every helper")
        button(r, "Turn all on", lambda: self.helpers_all(True))
        button(r, "Turn all off", lambda: self.helpers_all(False))
        self._drawer_look_hooks = getattr(self, "_drawer_look_hooks", []) + [
            lambda on: find_it.winfo_exists() and find_it.configure(style="Primary.TButton" if on else "TButton")]
        self.alerts_refresh()

    def helper_switch_on(self, key):
        """One helper's own switch (Quick settings' and Setup's) - not whether it runs now."""
        from . import features as _FEAT
        if key in _FEAT.HELPER_SWITCHES:
            return _FEAT.helper_on(key)
        if key == "breach":
            return bool(self.breach_cfg().get("on"))
        if key == "ritual":
            return bool(self.ritual_cfg().get("on"))
        if key == "remnant":
            return bool(self.remnant_cfg().get("on"))
        if key == "desecrate":
            return bool(self.ws_cfg().get("on"))
        from . import campaign as _CP, focus as _F, whispers as _W
        return bool({"focus": _F, "campaign": _CP, "whispers": _W}[key].cfg().get("on"))

    def helpers_all(self, on):
        """Settings › Overlay's Turn all on / Turn all off: every helper's own switch (only the ones that change)."""
        for _g, keys in self.HELPER_GROUPS:
            for k in keys:
                try:
                    if self.helper_switch_on(k) != bool(on):
                        self.alerts_toggle(k, bool(on))
                except Exception:
                    buglog.caught()
        self._say("Every helper is on." if on else "Every helper is off.", 4)

    def alerts_toggle(self, key, want=None):
        """On / off for one helper. want=None: what its box in the Alerts panel says. 2.26.0: the timer's Helpers bar
        switches them too (the panel may not even be built then)."""
        rows = getattr(self, "al_rows", None) or {}

        class _Box:                                           # the panel's box, or a stand-in when it isn't built
            def __init__(self, v):
                self.v = v

            def get(self):
                return self.v

            def set(self, v):
                self.v = v
        r = rows.get(key) or {"on": _Box(bool(want)), "note": ""}
        if want is None:
            want = bool(r["on"].get())
        if key == "temple" and _TMl.TEMPLE_LOCKED:            # 3.4.8 owner: Temple Helper stays off
            want = False
        r["on"].set(bool(want))
        if key == "breach":
            self.breach_cfg()["on"] = want
            save_json("settings.json", SETTINGS)
            if want:
                self.breach_start()
            else:
                self.breach_stop()
        elif key == "ritual":
            self.ritual_cfg()["on"] = want
            save_json("settings.json", SETTINGS)
            self.ritual_start() if want else self.ritual_stop()
        elif key == "remnant":                                # 2.37.0
            err = self.remnant_toggle(want)
            r["note"] = err or ""
        elif key == "desecrate":                              # 2.81.0
            err = self.ws_toggle(want)
            r["note"] = err or ""
        elif key == "focus":                                  # 2.90.0
            self.focus_set_on(bool(want))
        elif key == "campaign":
            self.camp_set_on(bool(want))
        elif key == "topup":                                  # 2.131.1: Quick settings switch it too
            self.topup_set(bool(want))
        elif key in ("mapprofit", "temple"):                  # 2.132.1: Quick settings switch them too
            (self.mp_set if key == "mapprofit" else self.temple_set)(bool(want))
        elif key == "music":                                  # 2.134.0
            self.music_set(bool(want))
        elif key == "sekhemas":                               # Trial of the Sekhemas (Quick settings too)
            self.sek_set(bool(want))
        elif key == "mapboss":                                # 3.3.0 Map Boss
            self.mb_set(bool(want))
        elif key == "linkcatch":                              # Link Catcher BETA
            _LCW.set_on(self, bool(want))
        elif key == "breaks":
            self.break_set("on", bool(want))
        elif key == "whispers":                               # 2.98.1
            from . import whispers as _W
            _W.cfg()["on"] = bool(want)
            _W.save()
            if want:
                self.breach_start()                           # (the helpers' Client.txt reader)
            elif not self.log_wanted():                       # 3.0.6 audit: off stops the reader only - a Breach
                self.br_reader = None                         # card on screen stays (breach_stop closed it)
                self.alerts_refresh()
        # 3.4.0 owner: the Overlay is on whenever any helper is - switching one on turns it on too
        # Link Catcher shows its card over the game too, so it turns the Overlay on like the others
        self._helper_needs_overlay(want, self.HELPER_NAMES.get(key, "This helper") if key != "whispers"
                                   else "The Trade Whisper Watcher")
        if rows:
            self.alerts_refresh()
        self.alerts_overlay_redraw()

    def _helper_needs_overlay(self, want, name):
        """2.97.0: Focus and Campaign live on the overlay's bar - switching one on turns the overlay on too."""
        try:
            if want and not self.ov_enabled():
                self.ov_enable(True)
                self._say(f"{name} shows on the overlay, so the overlay is on now.", 6)
        except Exception:
            self.log_error("the overlay")

    # ================================================================ 2.98.1: Trade Whisper Watcher
    def ww_whisper(self, data):
        """A whisper to you (from the log). A trade request while the watcher is active -> the card."""
        from . import whispers as W
        if not W.active():
            return None
        trade = W.parse_trade(data.get("msg"))
        if trade is None:
            return None
        self.ww_last = time.strftime("%H:%M")
        return self.ww_show(data.get("who") or "", trade)

    def ww_show_test(self):
        return self.ww_show("ExampleBuyer", {"item": "Havoc Visage Ancestral Tiara", "price": "90 divine",
                                             "league": "", "tab": "~b/o 90 divine", "left": 3, "top": 5}, test=True)

    def ww_show(self, who, trade, test=False):
        """A card at the top of the game: who wants what, for how much, where it is in your tab. It stays until you
        close it or for its time (20 s), several stack; the overlay's own look. Nothing is saved."""
        from . import whispers as W
        from .overlaywin import OverlayWindow, pal
        if not test and not self.ov_enabled():
            return None
        P = pal()
        r = game_rect() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        Wd = self.ov_px(420)
        cards = [c for c in getattr(self, "ww_cards", []) if c.winfo_exists()]
        while len(cards) >= 3:                                   # at most 3 at a time - the oldest goes
            old = cards.pop(0)
            try:
                old.destroy()
            except tk.TclError:
                pass
        y = r[1] + int(r[3] * 0.08) + sum(c.winfo_height() + 8 for c in cards)
        w = OverlayWindow(self.root, "Trade whisper", "💬", (r[0] + (r[2] - Wd) // 2, y, Wd, None), palette=P,
                          lockable=False, follow_game=True, no_activate=True, on_close=None)
        bg = P["bg"]
        body = tk.Frame(w.body, bg=bg, padx=16, pady=8)
        body.pack(fill="both", expand=True)
        tk.Label(body, text=trade.get("item") or "Someone wants to buy an item", bg=bg, fg=P["head"],
                 font=(P["font"], self.ov_font(12), "bold"), anchor="w", justify="left",
                 wraplength=Wd - 40).pack(fill="x")
        if trade.get("price"):
            tk.Label(body, text=f"for {trade['price']}", bg=bg, fg=P["text"], font=(P["font"], self.ov_font(11)),
                     anchor="w").pack(fill="x")
        spot = W.where(trade)
        if spot:
            tk.Label(body, text=spot, bg=bg, fg=P["muted"], font=(P["font"], self.ov_font(9)), anchor="w").pack(fill="x")
        if who:
            tk.Label(body, text=f"from {who}" + ("   (a test)" if test else ""), bg=bg, fg=P["muted"],
                     font=(P["font"], self.ov_font(9)), anchor="w").pack(fill="x", pady=(4, 0))
        w.show()
        cards.append(w)
        self.ww_cards = cards
        try:
            self.maprank_fit()                                   # the map rank card moves under it
        except Exception:
            buglog.caught()
        secs = int(W.cfg().get("secs") or 20)
        self.root.after(secs * 1000, lambda: w.winfo_exists() and w.destroy())
        if W.cfg().get("sound") and not test:
            from . import sound
            sound.play(self.root)
        self.alerts_refresh()
        return w

    def alerts_sound(self, key):
        r = self.al_rows[key]
        if key == "whispers":
            from . import whispers as _W
            _W.cfg()["sound"] = bool(r["sound"].get())
            _W.save()
            return
        cfg = self.breach_cfg()
        cfg["sound"] = bool(r["sound"].get())
        save_json("settings.json", SETTINGS)

    def ritual_filter_open(self):
        """Filter in the Ritual window: plain instructions only. The app never opens, reads or writes the game's
        settings file (GGG policy): Open folder opens the folder in Explorer, Copy line copies the line to set."""
        from . import ritual_filter as RF
        old = getattr(self, "rf_dlg", None)
        if old is not None:
            try:
                if old.winfo_exists():
                    old.destroy()
            except tk.TclError:
                pass
        P2 = C["panel2"]
        dlg = tk.Toplevel(self.root)
        dlg.title("Filter in the Ritual window")
        dlg.configure(bg=P2, padx=16, pady=16)
        dlg.transient(self.dlg_parent())
        dlg.resizable(False, False)
        self.rf_dlg = dlg
        top = tk.Frame(dlg, bg=P2)
        top.pack(fill="x")
        tk.Label(top, text="Make your item filter hide junk in the Ritual altar's Favours window.", bg=P2,
                 fg=C["text"], font=("Segoe UI", 10), anchor="w").pack(side="left")
        tip = tk.Label(top, text="ⓘ", bg=P2, fg=C["muted"], font=("Segoe UI", 10), cursor="question_arrow")
        tip.pack(side="left", padx=(8, 0))
        Tooltip(tip, "A game setting you change yourself. The app never opens or changes the game's files.")
        how = tk.Label(dlg, text=RF.HOW, bg=P2, fg=C["text"], font=("Segoe UI", 10), anchor="w", justify="left",
                       wraplength=460)
        how.pack(fill="x", pady=(8, 2))
        said = tk.Label(dlg, text="", bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w")
        said.pack(fill="x", pady=(4, 0))
        btns = tk.Frame(dlg, bg=P2)
        btns.pack(fill="x", pady=(12, 0))
        close_btn = ttk.Button(btns, text="Close", command=dlg.destroy, style="Primary.TButton")
        open_btn = ttk.Button(btns, text="Open folder")
        copy_btn = ttk.Button(btns, text="Copy line")
        open_btn.pack(side="left")
        copy_btn.pack(side="left", padx=(8, 0))
        close_btn.pack(side="right")
        Tooltip(open_btn, "Opens the folder in Explorer. The file itself is left for you to open.")
        Tooltip(copy_btn, f"Copies {RF.LINE_ON}.")

        def open_folder():
            try:
                if sys.platform == "win32":
                    os.startfile(RF.folder())               # (the folder only - never the file)
                    said.config(text="Opened the folder.")
                else:
                    said.config(text="Opening folders works on Windows.")
            except Exception:
                buglog.caught()
                said.config(text="Couldn't open the folder - the path is above.")

        def copy_line():
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(RF.LINE_ON)
                self.own_clip = RF.LINE_ON
                said.config(text=f"Copied: {RF.LINE_ON}")
            except tk.TclError:
                said.config(text="Couldn't copy - type it: " + RF.LINE_ON)
        open_btn.configure(command=open_folder)
        copy_btn.configure(command=copy_line)
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        try:
            from .style import center_over
            center_over(dlg, self.dlg_parent())
        except Exception:
            buglog.caught()
        dlg.rf_open, dlg.rf_copy, dlg.rf_said, dlg.rf_how, dlg.rf_close = open_folder, copy_line, said, how, close_btn
        return dlg

    def alerts_test_desecrate(self):
        r = self.al_rows["desecrate"]
        r["note"] = self.ws_test()
        self.alerts_refresh()

    def alerts_test_remnant(self):
        r = self.al_rows["remnant"]
        r["note"] = self.remnant_test()
        self.alerts_refresh()

    # ---- Ritual helper (GGG policy: Favours prices read on a Read Key press - favours_look_job)
    def ritual_start(self):
        if self.br_reader is None and self.log_wanted():
            self.breach_start()                         # (the game's log: where you are)
        self.root.after(1500, self.alerts_refresh)
        return None

    def ritual_stop(self):
        self.favours_hide()
        if not self.log_wanted():
            self.br_reader = None
        self.alerts_refresh()
        return None

    def ritual_status(self):
        if not self.ritual_cfg().get("on"):
            return "off"
        return "on"

    def alert_states(self):
        """{"breach": "on" | "off" | "warn", ...}: the panel's dots and the timer's bar.
        warn = switched on but not working (Client.txt not found)."""
        b = self.breach_status()
        return {"breach": "off" if b is False else "warn" if b == "warn" and self.br_reader is None
                else "on", "ritual": self.ritual_status(), "remnant": self.remnant_status(),
                "desecrate": self.ws_status()} | self._alert_states_more()

    def _alert_states_more(self):
        from . import campaign as _CP, focus as _F                                # 2.90.0
        from . import whispers as _W
        w = "off" if not _W.cfg()["on"] else ("on" if _W.active() and getattr(self, "br_reader", None) is not None
                                              else "warn" if getattr(self, "br_reader", None) is None else "off")
        from . import topup as _TU, breaks as _BR                                   # 2.131.1
        from . import mapprofit as _MP, temple as _TM                               # 2.132.1
        return {"focus": "on" if _F.cfg()["on"] else "off", "campaign": "on" if _CP.cfg()["on"] else "off",
                "whispers": w, "topup": "on" if _TU.cfg().get("on") else "off",
                "breaks": "on" if _BR.cfg().get("on") else "off",
                "mapprofit": "on" if _MP.cfg().get("on") else "off", "temple": "on" if self.temple_on() else "off",
                "music": "on" if self.music_wanted() else "off",
                "sekhemas": "on" if self.sek_on() else "off", "mapboss": "on" if self.mb_on() else "off",
                "linkcatch": _LCW.state(self)}

    def alerts_refresh(self):
        """Every 2 s (util_refresh) and after a change: dots, checkboxes and status lines."""
        rows = getattr(self, "al_rows", None)
        if not rows:
            return
        states = self.alert_states()
        for k, r in rows.items():                              # (the Read Key's name follows the setting)
            r["what"] = helper_blurb(k, self.look_key_text())
        for c in getattr(self, "al_chips", {}).values():                # (and the option tips that name it)
            if getattr(c, "tip_tpl", None) and getattr(c, "_tip", None) is not None:
                c._tip.text = c.tip_tpl.replace(LOOK, self.look_key_text())
        if not self.breach_cfg().get("on"):
            btxt = rows["breach"]["what"]
        elif self.br_reader is None:
            btxt = self.br_note or "On - looking for Client.txt…"
        elif self.br_win is not None:
            btxt = f"Warned at {time.strftime('%H:%M', time.localtime(max(self.br_last.values() or [time.time()])))}"
        elif self.breach_cfg().get("pending"):
            btxt = ("On - Hiveblood is waiting to be spent" + ": you'll be reminded when you leave the map")
        else:
            btxt = "On - Watching for Hiveblood messages."
        rtxt = self.ritual_text(rows["ritual"])
        mtxt = rows["remnant"]["note"] or self.remnant_text(rows["remnant"])
        rows["remnant"]["note"] = ""
        rows["remnant"]["on"].set(bool(self.remnant_cfg().get("on")))
        wtxt = rows["desecrate"]["note"] or self.ws_text(rows["desecrate"])         # 2.81.0
        rows["desecrate"]["note"] = ""
        rows["desecrate"]["on"].set(bool(self.ws_cfg().get("on")))
        from . import campaign as _CP, focus as _F                                # 2.90.0
        rows["focus"]["on"].set(bool(_F.cfg()["on"]))
        rows["campaign"]["on"].set(bool(_CP.cfg()["on"]))
        ftxt = ("On - " + (self.focus_line()[0] or "pick a goal on League Plan")) if _F.cfg()["on"] else rows["focus"]["what"]
        ctxt = ("On - " + (_CP.line_text() or "Waiting for a campaign zone.")) if _CP.cfg()["on"] else rows["campaign"]["what"]
        from . import whispers as _W                                              # 2.98.1
        rows["whispers"]["on"].set(bool(_W.cfg()["on"]))
        if not _W.cfg()["on"]:
            vtxt = rows["whispers"]["what"]
        elif getattr(self, "br_reader", None) is None:
            vtxt = self.br_note or "On - looking for Client.txt…"
        else:
            last = getattr(self, "ww_last", None)
            vtxt = "On - watching your whispers" + (f" (last trade whisper {last})" if last else "")
        rows["temple"]["on"].set(bool(self.temple_on()))                                # 2.132.6: Temple's row
        # 3.4.0 owner: no crystal or run count here - Vaal Lens shows them over the game.
        ttxt = self.look_status(f"On - press {self.look_key_text()} with the Temple Console open.") \
            if self.temple_on() \
            else rows["temple"]["what"]
        rows["sekhemas"]["on"].set(bool(self.sek_on()))                                 # Trial of the Sekhemas
        stxt = self.sek_status() if self.sek_on() else rows["sekhemas"]["what"]
        rows["mapboss"]["on"].set(bool(self.mb_on()))                                   # 3.3.0 Map Boss
        mbtxt = self.mb_status() if self.mb_on() else rows["mapboss"]["what"]
        rows["linkcatch"]["on"].set(_LCW.LC.active())                                   # Link Catcher BETA
        lctxt = _LCW.status(self) if _LCW.LC.active() else rows["linkcatch"]["what"]
        self.music_sync()                                                               # 2.134.0
        rows["music"]["on"].set(bool(self.music_wanted()))
        utxt = (("On - drag it where you want it." if self.music_on() else "On - shows while the overlay is on.")
                if self.music_wanted() else rows["music"]["what"])
        from . import breaks as _BRs, topup as _TUs, mapprofit as _MPs                # nav phase 2: in the table
        no_log = getattr(self, "br_reader", None) is None and bool(self.br_note)
        more = []
        for k, on, txt in (("breaks", _BRs.cfg().get("on"), f"On - every {_BRs.cfg().get('every')} min, in your "
                                                             "hideout or a town."),
                           ("topup", _TUs.cfg().get("on"), self.look_status(
                               f"On - back from a map, a card asks you to press {self.look_key_text()}.")),
                           ("mapprofit", _MPs.cfg().get("on"), self.look_status(
                               f"On - back from a map, a card asks you to press {self.look_key_text()}."))):
            if k in rows:
                if bool(rows[k]["on"].get()) != bool(on):
                    rows[k]["on"].set(bool(on))
                more.append((k, txt if on else rows[k]["what"]))
        for k, txt in [("breach", btxt), ("ritual", rtxt), ("remnant", mtxt), ("desecrate", wtxt),
                       ("focus", ftxt), ("campaign", ctxt), ("whispers", vtxt), ("temple", ttxt),
                       ("music", utxt), ("sekhemas", stxt), ("mapboss", mbtxt), ("linkcatch", lctxt)] + more:
            st = states[k]
            if st == "on" and txt == UNSET_STATUS:  # GGG policy: on, but nothing reads without a Read Key
                st = "warn"
            lbl = rows[k]["status"]
            if sys.platform.startswith("linux") and st != "off":     # Linux: no OCR engine - say so on its row
                from . import ocrengine as _OE
                st, txt = _OE.row_state(k, st, txt)
                if _OE.NEEDS in txt and not rows[k].get("ocr_tip"):
                    rows[k]["ocr_tip"] = Tooltip(lbl, _OE.help_text())
            # 3.3.0 owner: the key itself is named once, in How to use at the top of the page; a green line says
            # only where to press it.
            txt = self._helper_line_no_key(txt)
            # nav phase 2 (never a state by color alone): a mark and a word - ✓ On / – Off / ⚠ - then what it's doing now
            if txt.startswith("On - "):
                txt = txt[5:6].upper() + txt[6:]
            said = txt and txt != rows[k]["what"]
            if st == "off":
                txt = "– Off" + (f" · {txt}" if said else "")
            elif st == "warn":
                txt = f"⚠ {self.HELPER_NAMES[k]}: {txt}"
            else:
                txt = "✓ On" + (f" · {txt}" if said else "")
            need = st == "warn" and not (no_log and "Client.txt" in txt)     # (that has one line of its own)
            try:
                if need and not lbl.winfo_manager():                 # (only what needs you shows)
                    lbl.pack(anchor="w")
                elif not need and lbl.winfo_manager():
                    lbl.pack_forget()
            except tk.TclError:
                pass
            lbl.config(text=txt, fg=C["red"] if st == "warn" else C["green"] if st == "on" else C["muted"])
        ban = getattr(self, "al_log_banner", None)            # 2.119.0: Client.txt not found - one banner
        if ban is not None:
            try:
                if no_log and not ban.winfo_manager():
                    ban.pack(fill="x", pady=(8, 0), after=self.al_log_after)
                elif not no_log and ban.winfo_manager():
                    ban.pack_forget()
            except tk.TclError:
                pass

    def ritual_text(self, row):
        if row["note"]:
            txt, row["note"] = row["note"], ""
            return txt
        if not self.ritual_cfg().get("on"):
            return row["what"]
        return self.look_status(f"On - press {self.look_key_text()} with the Favours window open.")

    def alerts_overlay_redraw(self):
        try:
            self.tracker_helpers_paint()                           # 2.49.0: the bar stands on its own
        except Exception:
            buglog.caught()
        if getattr(self, "tk_overlay", None) is not None:
            try:
                self.tracker_overlay_draw(self.tracker_numbers())
            except Exception:
                buglog.caught()

    # ================================================================ Breach: following Client.txt
    def breach_start(self):
        """Follow Client.txt from its end (the Session tracker's file, or the one picked there)."""
        self.alerts_init()
        tc = getattr(self, "tracker_cfg", None)
        path = find_log(tc().get("log_path") if tc else None)
        if not path:
            self.br_reader = None
            self.br_note = "On - waiting for Client.txt"     # 2.119.0: the banner says why
        else:
            self.br_reader = LogReader(path)
            tail = self.br_reader.start()             # only what the game writes from now on
            self.br_note = ""
            last = next((d for k, _t, d in reversed(tail or []) if k == "area"), None)
            if last is not None:                      # 2.104.1 (feedback: Island Rumors never showed): started in
                try:                                  # your hideout, the helpers knew only after the next area
                    kind0 = gl_area_kind(last.get("area"), last.get("seed"), last.get("level", 0))
                    self.br_area_start = kind0        # (the Read Key: where you are until the next area change -
                    at = next((n for n, (_k, _t, _d) in enumerate(tail) if _d is last), len(tail))   # not "anywhere";
                    self.look_at_login = any(k_ == "login" for k_, _t, _d in tail[at + 1:])         # look_area)
                    self.expedition_area(last.get("area"), kind0)
                    # 2.125.7 (feedback: turned on while at the Well, nothing showed): the Desecration Helper too
                    self.ws_area(last.get("area"))
                    self.temple_area(last.get("area"))             # 2.136.0: Vaal Lens
                    self.campaign_where(last)                      # Round 18: a hideout - no Campaign Bar
                    i = next((n for n, (k, _t, _d) in enumerate(tail) if _d is last), None)
                    self.sek_area(last.get("area"))                # Trial of the Sekhemas: the floor
                    scene = next((d for k, _t, d in (tail[i:] if i is not None else []) if k == "scene"), None)
                    if scene is not None:
                        self.ws_scene(scene.get("name"))
                except Exception:
                    self.log_error("the area helpers")
        if not self._br_ticking:
            self._br_ticking = True
            self.root.after(1000, self.breach_tick)
        self.alerts_refresh()

    def breach_stop(self):
        if not self.log_wanted():
            self.br_reader = None
            self.ovgate_release()                            # the Overlay never waits on a log it can't read
        self.breach_dismiss()
        self.alerts_refresh()

    def breach_tick(self):
        try:
            if self.log_wanted():
                if self.br_reader is None:
                    self.ovgate_release()                    # no log yet: the Overlay never waits on it
                    self.br_ticks += 1
                    if self.br_ticks % RETRY_TICKS == 0:
                        self.breach_start()
                else:
                    self.ovgate_tick()                               # the Overlay waits for the game after a launch
                    for kind, _ts, data in self.br_reader.poll():   # (_ts: the line's time)
                        self.ovgate_line(kind)
                        if kind == "breach" and "hiveblood" in data["text"].lower() and \
                                self.breach_cfg().get("on"):
                            self.breach_set_pending(breach_level(data["text"]))
                            self.breach_alert(text=data["text"])
                        elif kind == "whisper":
                            self.ww_whisper(data)                  # 2.98.1: Trade Whisper Watcher
                        elif kind == "chat_link":
                            _LCW.catch(self, data)                 # Link Catcher BETA
                        elif kind == "brequel_tree":
                            self.breach_set_pending(None)          # spent (the tree was opened)
                            self.breach_dismiss()
                        elif kind == "login":
                            self.br_relog = True             # 2.130.2: the character screen (any character)
                            self.look_at_login = True        # (the Read Key: nothing of the game's to read there)
                            try:                             # 2.142.2 (feedback: Vaal Lens on the login screen):
                                self.temple_area(None)       # out of the temple until an area says otherwise
                                self.sek_area(None)          # (and out of the trial: its legend goes)
                            except Exception:
                                self.log_error("Vaal Lens")
                        elif kind == "scene":
                            try:
                                self.ws_scene(data.get("name"))      # 2.125.7: the Well by its name too
                            except Exception:
                                self.log_error("the Desecration Helper")
                        elif kind == "area":
                            self.look_at_login = False                # (in the game again)
                            try:
                                self.ws_area(data.get("area"))        # 2.81.0: the Desecration Helper
                                self.temple_area(data.get("area"))    # 2.136.0: Vaal Lens
                                self.sek_area(data.get("area"))       # Trial of the Sekhemas
                                self.expedition_area(data.get("area"), gl_area_kind(      # 2.83.0: Remnant's places,
                                    data.get("area"), data.get("seed"), data.get("level", 0)))  # Island Rumors
                            except Exception:
                                self.log_error("the area helpers")
                            self.breach_area(gl_area_kind(data.get("area"), data.get("seed"), data.get("level", 0)),
                                             (data.get("area"), data.get("seed")))
        except Exception:
            self.log_error("breach alert")
        if self.log_wanted():
            self.root.after(1000, self.breach_tick)
        else:
            self._br_ticking = False
            self.ovgate_release()

    def breach_set_pending(self, level):
        cfg = self.breach_cfg()
        if level == "almost" and cfg.get("pending") == "full":
            return
        if cfg.get("pending") != level:
            cfg["pending"] = level
            save_json("settings.json", SETTINGS)

    def breach_area(self, kind, where=None):
        """2.11.0: leaving a map (to your hideout or a town) with Hiveblood still waiting -> one reminder per exit,
        every exit, until the Genesis Tree has been opened."""
        before, self.br_area = self.br_area, kind
        try:
            self.mb_area(kind, where)                        # 3.3.0 Map Boss: which map you're in
        except Exception:
            buglog.caught()
        if before != kind:
            buglog.debug("area", f"{before} -> {kind}")     # 2.129.3: kinds only (map, hideout, town), no names
        try:
            self.fl_area(kind, where, before)                # 2.45.0: the Strat Tracker counts its runs
        except Exception:
            self.log_error("Strat Tracker run counting")
        cfg = self.breach_cfg()
        left = before == "map" and kind in ("hideout", "town")
        relog, self.br_relog = getattr(self, "br_relog", False), False
        if left and relog:          # 2.130.2 (feedback): out through the character screen (died, switched character,
            buglog.debug("leave check", "skipped: came back through the character screen")   # logged out) - the
            left = False            # map is still there to go back to; no reminder for leaving it
        if left and cfg.get("on") and cfg.get("pending"):
            self.breach_alert(level="leave")
        try:
            self.mp_area(kind, before, where, left)          # 2.132.0: Map profit - a map's before / after
        except Exception:
            self.log_error("Map profit")
        if left:                                             # Owner decision: back from a map - one card for Top Up
            try:                                             # and Map profit (one Read Key press counts the map's
                self.back_card(self.mp_map_name(getattr(self, "rt_where", None)))    # loot and checks your top ups)
            except Exception:
                self.log_error("the Back from a map card")
        elif kind != before:
            self.back_card_close()                           # (you moved on: the card goes)
        if kind in ("hideout", "town") and before != kind:
            self.break_check()                               # 2.131.0: break reminders - in hideout / town only
        if kind == "map" and before != "map":
            self.rt_where = where                        # (the map's name for the Back from a map card)
        try:
            self.session_ask_area(kind, before)          # Start session tracking? on entering a map
        except Exception:
            self.log_error("asking to start a session")
        try:
            self.overlay_capture_sync()                  # (in / out of captures follows where you are now)
        except Exception:
            buglog.caught()

    # ================================================================ Breach: the banner
    def breach_alert(self, text="Stored Hiveblood is almost at the maximum!", test=False, level=None, sub=None):
        self.alerts_init()
        from . import features as FEAT
        if not test and not FEAT.on("overlay"):           # 2.131.0: the Game Overlay is off (Features)
            return
        level = level or breach_level(text)
        now = time.time()
        if not test:
            if level != "leave" and now - self.br_last.get(level, 0) < REPEAT_SECS:
                return
            try:
                from .overlaywin import foreground_ok        # only over the game (Settings: "only while it's in front")
                if not foreground_ok():
                    # 2.129.3 (feedback: left a map at 2 of 3, no reminder): a reminder waits (up to a minute) for
                    # the game to be in front again - a screenshot tool or another window had it
                    tries = getattr(self, "_alert_wait", {}).get(level, 0)
                    if level == "leave" and tries < 60:
                        self.__dict__.setdefault("_alert_wait", {})[level] = tries + 1
                        self.root.after(1000, lambda: self.breach_alert(text, level=level, sub=sub))
                    else:
                        getattr(self, "_alert_wait", {}).pop(level, None)
                        buglog.debug("alert not shown", f"{level}: the game wasn't the window in front")
                    return
                getattr(self, "_alert_wait", {}).pop(level, None)
            except Exception:
                buglog.caught()
        self.br_last[level] = now
        if level == "full":
            self.br_last["almost"] = now                     # "almost" right after "full" adds nothing
        self.breach_dismiss()
        title, small_txt, mark, color = LEVELS[level]
        small_txt = sub or small_txt
        from . import alertcard
        win = alertcard.show(self.root, title, small_txt, color=color, mark=mark,
                             secs=5 if test else BANNER_SECS.get(level, 8), game=game_rect(),
                             tag="Alert card" if level == "sample" else "Breach",
                             rank=1, vital=True, on_close=lambda: self.br_win is win and self.breach_dismiss())
        self.br_win, self.br_level = win, level
        if self.breach_cfg().get("sound", True):
            from . import sound
            sound.play(self.root)
        self.alerts_refresh()
        self.alerts_overlay_redraw()

    # ---------------------------------------------------------------- 2.131.0 break reminders
    def break_played(self):
        """Seconds played: the Session timer's when it runs, otherwise since this app run's first area."""
        s = getattr(self, "tk_session", None)
        if s is not None and not getattr(s, "ended", False):
            try:
                return float(s.elapsed())
            except Exception:
                buglog.caught()
        start = self.__dict__.setdefault("_play_start", time.time())
        return time.time() - start

    def break_check(self, force=False):
        from . import breaks as BR
        c = BR.cfg()
        if not force and not c.get("on"):                     # (its one switch: Quick settings)
            return None
        played = self.break_played()
        st = self.__dict__.setdefault("_break", {"last": 0.0, "n": 0})
        st.setdefault("custom", {})
        if not force and not BR.due(played, st["last"], c["every"]):
            i = BR.custom_due(played, st["custom"])          # 3.3.0 owner: your own reminders, each on its own time
            if i is None:
                return None
            try:
                from .overlaywin import foreground_ok
                if not foreground_ok():
                    return None
            except Exception:
                buglog.caught()
            st["custom"][i] = played
            from . import alertcard
            text = BR.custom()[i]["text"]
            self.break_win = alertcard.show(self.root, text, BR.played_text(played), color="#7fd9a0", mark="♥",
                                            secs=10, game=game_rect(), tag="Breaks", rank=4)
            return text
        line, st["n"] = BR.next_line(played / 3600.0, st["n"])
        st["last"] = played
        from . import alertcard
        try:
            from .overlaywin import foreground_ok
            if not force and not foreground_ok():
                st["last"] = played - c["every"] * 60     # (not in front: the next hideout / town visit)
                return None
        except Exception:
            buglog.caught()
        self.break_win = alertcard.show(self.root, line, BR.played_text(played), color="#7fd9a0", mark="♥", secs=10,
                                        game=game_rect(), tag="Breaks", rank=4)
        return line

    def break_custom_open(self):
        """3.3.0 owner: your own break reminders - your words, your minutes."""
        from . import breaks as BR
        old = getattr(self, "_brc_win", None)
        if old is not None and old.winfo_exists():
            old.lift()
            return old
        win = tk.Toplevel(self.root)
        from .style import over_app
        over_app(win, self.dlg_parent())               # (no placement: Tk put it in the top left corner)
        self._brc_win = win
        win.title("Your reminders")
        win.configure(bg=C["panel2"])
        tk.Label(win, text="Your own reminders, each on its own time.", bg=C["panel2"], fg=C["text"],
                 anchor="w").pack(fill="x", padx=12, pady=(12, 8))
        tv = ttk.Treeview(win, columns=("every",), show="tree headings", height=8, selectmode="browse")
        tv.heading("#0", text="Reminder", anchor="w")
        tv.heading("every", text="Every")
        tv.column("#0", width=320)
        tv.column("every", width=80, anchor="e")
        tv.pack(fill="both", expand=True, padx=12)
        sortable(tv, {"#0": "word", "every": "time"})
        form = tk.Frame(win, bg=C["panel2"])
        form.pack(fill="x", padx=12, pady=8)
        form.columnconfigure(0, weight=1)
        tk.Label(form, text="Reminder", bg=C["panel2"], fg=C["muted"], anchor="w").grid(row=0, column=0, sticky="w")
        tk.Label(form, text="Every", bg=C["panel2"], fg=C["muted"], anchor="w").grid(row=0, column=1,
                                                                                   sticky="w", padx=(8, 0))
        txt, every = tk.StringVar(), tk.StringVar(value=BR.preset_text(30))
        fieldmark.nolinks(ttk.Entry(form, textvariable=txt)).grid(row=1, column=0, sticky="ew")
        dropdown(form, every, [BR.preset_text(m) for m in BR.PRESETS], width=10).grid(row=1, column=1, padx=(8, 0))

        def fill():
            tv.delete(*tv.get_children())
            for i, r in enumerate(BR.cfg().get("custom") or []):
                tv.insert("", "end", iid=str(i), text=r.get("text", ""), values=(BR.preset_text(r.get("every") or 0),))
            rm.configure(state="disabled")

        def add(_e=None):
            if not fieldmark.ok_in(form):               # owner, 9 Dec: no links in a reminder
                return None
            if BR.add_custom(txt.get(), BR.preset_minutes(every.get())):
                save_json("settings.json", SETTINGS)
                txt.set("")
                fill()

        def remove():
            sel = tv.selection()
            if sel:
                BR.remove_custom(int(sel[0]))
                st = self.__dict__.get("_break") or {}
                st["custom"] = {}
                save_json("settings.json", SETTINGS)
                fill()
        ttk.Button(form, text="Add", style="Primary.TButton", command=add).grid(row=1, column=2, padx=(8, 0))
        rm = ttk.Button(win, text="Remove", style="Quiet.TButton", command=remove, state="disabled")
        rm.pack(anchor="w", padx=12, pady=(0, 12))
        tv.bind("<<TreeviewSelect>>", lambda e: rm.configure(state="normal" if tv.selection() else "disabled"))
        fill()
        return win

    def break_set(self, key, value):
        from . import breaks as BR
        BR.cfg()[key] = value
        save_json("settings.json", SETTINGS)
        if key == "on" and value:
            self.__dict__["_break"] = {"last": self.break_played(), "n": 0}     # (counted from now)

    def alert_card_test(self):
        """Settings: a sample card where and how big alerts will show."""
        self.breach_alert(test=True, level="sample")

    def alert_card_set(self, key, value):
        from . import alertcard
        alertcard.cfg()[key] = value
        save_json("settings.json", SETTINGS)
        self.alert_card_test()

    def breach_dismiss(self):
        w, self.br_win = getattr(self, "br_win", None), None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass
            self.alerts_refresh()

    def breach_status(self):
        """False = off, True = watching, "warn" = a banner is up or Client.txt isn't found."""
        if not self.breach_cfg().get("on"):
            return False
        if getattr(self, "br_win", None) is not None or getattr(self, "br_reader", None) is None:
            return "warn"
        return True
