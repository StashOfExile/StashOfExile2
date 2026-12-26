"""Quick settings: the overlay's ⚙ opens a box in the middle of the game, clear of the Overlay, which changes live as you
pick. It is the one place for what you change while you play (owner, 25 Dec 2026): the Overlay's Layout, Style, Place and
Opacity, its switches and tools, every helper, and how a price check shows and sounds. All settings… opens Settings ›
Overlay in the app. Esc, ✕, a click elsewhere or the ⚙ again closes it.
GGG ToS: a window over the game; nothing is sent to the game."""
import tkinter as tk
from tkinter import ttk

from . import buglog
from .config import SETTINGS, save_json
from .style import C, Tooltip
from .ui.dropdown import dropdown

# (label, key): the helpers switched on / off, then the tools' menus on the bar
# 2.131.1: every helper, as a chip, in AlertsPage.HELPER_GROUPS' groups and order
def _labels():
    """One name per feature: a chip says its helper's own name."""
    from .alerts_page import AlertsPage
    return AlertsPage.HELPER_NAMES


def quick_locked(key):
    """A helper that can't be switched on now: 3.4.8, the Temple Helper (temple.TEMPLE_LOCKED)."""
    from . import temple
    return key == "temple" and temple.TEMPLE_LOCKED


def quick_groups():
    """[(group, ((label, key), ...))]"""
    from .alerts_page import AlertsPage
    return [(g, tuple((_labels()[k], k) for k in ks)) for g, ks in AlertsPage.HELPER_GROUPS]


QUICK_HELPERS = tuple(x for _g, items in quick_groups() for x in items)
QUICK_BAR = (("Notes", "notes"), ("Calc", "calc"), ("Stopwatch", "stopwatch"), ("Regex", "regex"), ("Rates", "rates"), ("App ▸", "app"))
HIDECAP = "Hide from Windows Screen Capture"      # (names.py: one name)
HIDECAP_ONLY_WIN = "Works on Windows only"          # lead review: grayed where it does nothing


def hidecap_tip(tip):
    """The capture switch's tooltip: its own, or off Windows, where it does nothing, HIDECAP_ONLY_WIN."""
    from .remnant_page import capture_works
    return tip if capture_works() else HIDECAP_ONLY_WIN


def hidecap_gray(box):
    """Off Windows the capture switch is grayed."""
    from .remnant_page import capture_works
    if box is None or capture_works():
        return
    try:
        if isinstance(box, tk.Checkbutton):
            box.configure(state="disabled")
        else:
            box.state(["disabled"])
    except tk.TclError:
        buglog.caught()
# 2.124.0 (feedback: each toggle should say what it is on hover): the one-line tips (the helpers' come from
# alerts_page.HELPER_BLURBS - the same line as on Helpers)
QUICK_TIPS = {"Style": "How the Overlay looks",
              "Reload Overlay": "Builds the overlay again, for when something looks stuck or wrong",
              "Layout": "Bar: on the game's XP bar. Panel: a card you place anywhere. Split: two halves at the bottom",
              "Sound": "Every helper's alert sound, on or off",
              "Lock position": "Keeps the overlay where it is - no dragging it by accident",
              "Place": "Where the overlay sits: the Bar on the XP bar or at the top, the Panel left or right. Picking "
                       "one puts it there, wherever you dragged it",
              "Click-through": "Clicks go through the overlay to the game",
              HIDECAP: hidecap_tip("Screenshots, recordings and streams won't show the Overlay"),
              "Price shows": "Where your price check key shows the price",
              "Listings": "Where a price check on the Overlay lists what others ask",
              "Price sound": "What plays when a price check finishes. Your file is a .wav, 10 seconds at most",
              "notes": "Opens your own notes in a window on the Overlay",
              "calc": "Opens a small calculator on the Overlay",
              "stopwatch": "Opens a stopwatch on the Overlay",
              "regex": "Your saved stash searches - click one to copy it",
              "rates": "Today's currency exchange rates",
              "app": "Opens the Drawer"}


def chip_colors(Q, on):
    """A chip's colors (legibility pass): the text is always the style's text color - on or off - so it reads in
    every skin; the state is the mark (✓), the accent edge and the field background, not dim text."""
    return {"bg": Q["field"] if on else Q["bg"], "fg": Q["text"],
            "highlightbackground": Q["accent"] if on else Q["line"]}


class OverlayQuick:
    """Mixed into App."""

    # ---------------------------------------------------------------- the one Sound
    def helpers_sound_set(self, on):
        """Every helper's alert sound on or off."""
        on = bool(on)
        SETTINGS["helpers_sound"] = on
        try:
            self.breach_cfg()["sound"] = on
        except Exception:
            buglog.caught()
        save_json("settings.json", SETTINGS)
        try:
            from . import whispers as _W
            _W.cfg()["sound"] = on
            _W.save()
        except Exception:
            buglog.caught()
        for key in ("breach", "whispers"):
            r = (getattr(self, "al_rows", None) or {}).get(key)
            if r is not None:
                r["sound"].set(on)

    # ---------------------------------------------------------------- what's on the bar
    def quick_bar_on(self, key):
        b = self.bar_cfg()
        if key == "notes":
            return self.notes_on_bar()
        if key == "calc":
            return self.calc_on_bar()
        if key == "rates":
            return bool(self.ovr_cfg()["on"])
        if key in [k for _l, k in QUICK_HELPERS]:
            return self.alert_states().get(key, "off") != "off"
        return bool(b.get(key, True))

    def quick_bar_set(self, key, on):
        on = bool(on)
        if key in [k for _l, k in QUICK_HELPERS]:                 # 2.118.0: a helper itself, on / off
            try:
                self.alerts_toggle(key, on)
            except Exception:
                self.log_error(f"switching {key} from Quick settings")
            return None
        b = self.bar_cfg()
        if key == "rates":
            self.ovr_switch(on)
        elif key == "notes":
            b["notes"] = on
            self.overlay.cfg["notes_choice"] = True
            self.overlay.set_notes(on)
        elif key == "calc":
            b["calc"] = on
            self.calc_cfg()["on"] = on
            if not on:
                self.calc_ov_close(remember=False)
            self.calc_save()
        else:
            b[key] = on
            if key == "regex" and not on:
                self.rx_ov_close()
            if key == "stopwatch" and not on:
                self.sw_close(remember=False)
        self.tracker_save()
        try:
            self.tracker_helpers_sync()
        except Exception:
            buglog.caught()
        v = (getattr(self, "tk_bar_vars", None) or {}).get(key)
        if v is not None and bool(v.get()) != on:
            v.set(on)
        self.merged_build()

    # ---------------------------------------------------------------- the box
    def ov_quick_toggle(self, e=None):
        if getattr(self, "ov_quick_win", None) is not None:
            return self.ov_quick_close()
        self.ov_quick_show(e)

    def ov_quick_prices(self, e=None):
        """A157, owner: "I preferred the settings cog on the price check window to have it's own settings". The card's
        ⚙: Quick settings' PRICE CHECKS group alone, by the cog."""
        if getattr(self, "ov_quick_win", None) is not None:
            return self.ov_quick_close()
        self.ov_quick_show(e, only="prices")

    def ov_quick_all(self):
        """All settings…: Settings, on Overlay - from the price card's own menu, on Price checking."""
        only = getattr(self, "ovq_only", None)
        self.ov_quick_close()
        if only != "prices":
            return self.overlay_settings_go()
        try:
            self.app_show(focus=True, why="overlay")
            self.settings_open("Price checking", "pc_all")
        except Exception:
            self.log_error("opening the price check settings")

    def ov_quick_close(self, _e=None):
        w, self.ov_quick_win = getattr(self, "ov_quick_win", None), None
        back, self._ovq_back = getattr(self, "_ovq_back", None), None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass
            # The box took the keyboard from a full-screen game, so Windows showed the taskbar and kept it up
            # until the game was clicked: the game gets the keyboard back, as a price card does
            from .overlaywin import OverlayWindow
            OverlayWindow.give_keyboard_back(None, back)

    def ov_quick_style(self):
        """2.125.1 (feedback: the Quick settings cog UI should match the chosen style): its colors and type from the
        overlay's style (the app theme's before)."""
        from .overlaywin import pal
        P = pal()
        # r191 owner: "color inconsistencies on header of quick settings". Classic's palette is built on the app
        # theme's, so its "band" was the app theme's; Classic's own raised brown heads the box instead
        band = P.get("bg_top") if P.get("poe") else P.get("band")
        from .ovframes import mix

        def lift(c, t):
            return "#%02x%02x%02x" % mix(c, "#ffffff", t)
        # owner, 25 Dec 2026: "the text is hard to read, poor contrast": brighter words than the Overlay's own
        return {"bg": P["bg"], "band": band or P.get("field") or P["bg"], "text": lift(P["text"], .5),
                "muted": lift(P["muted"], .4), "line": lift(P["line"], .12),
                "accent": P["head"] if P.get("poe") else (P.get("accent") or P["head"]),     # (Classic: its gold)
                "field": P.get("cell_bg") or P.get("field") or P["bg"], "font": P.get("font") or "Segoe UI",
                "hfont": P.get("hfont") or P.get("font") or "Segoe UI",
                "body": P.get("body") or P.get("font") or "Segoe UI"}

    def ov_quick_show(self, e=None, only=None):
        """only: "prices" - the price card's own menu."""
        self.ov_quick_close()
        self.ovq_only = only
        Q = self.ovq_P = self.ov_quick_style()
        P1, P2, F = Q["bg"], Q["band"], Q["body"]      # (F: the body font; the display font only titles the box)
        # (the style's own frame round it - its edge, width and inner line - as on the overlay's windows)
        from .overlaywin import over_game, pal, skin_inner
        P = pal()
        w = tk.Toplevel(self.root, bg=P.get("leather") or Q["line"], highlightthickness=1,
                        highlightbackground=P.get("edge") or Q["line"])
        w._soe2_over_game = True                 # r191 owner: its dropdowns in the overlay Style, not the app theme
        w.withdraw()
        w.overrideredirect(True)
        try:
            w.attributes("-topmost", True)                   # (always solid: its words are read over a busy game)
        except tk.TclError:
            pass
        over_game(w)
        self.ov_quick_win = w
        box = skin_inner(w, P, True, max(1, int(P.get("border") or 0)), P1)
        head = tk.Frame(box, bg=P2, padx=12, pady=8, highlightthickness=0)
        head.pack(fill="x")
        tk.Label(head, text="Price check settings" if only else "Quick settings", bg=P2, fg=Q["text"], font=(Q["hfont"], 12, "bold")).pack(side="left")
        x = tk.Label(head, text="✕", bg=P2, fg=Q["muted"], font=(F, 11), cursor="hand2", padx=4)
        x.pack(side="right")
        x.bind("<Button-1>", lambda _e: self.ov_quick_close())
        Tooltip(x, "Close")
        tk.Frame(box, bg=Q["accent"], height=2).pack(fill="x")
        cols = tk.Frame(box, bg=P1, padx=12, pady=8)
        cols.pack(fill="x")
        self.ovq_vars = {}
        if only:
            self._ovq_prices(cols)
        else:
            left, right = tk.Frame(cols, bg=P1), tk.Frame(cols, bg=P1)
            left.pack(side="left", fill="y", anchor="n")
            right.pack(side="left", fill="both", expand=True, anchor="n", padx=(12, 0))
            self._ovq_look(self._ovq_section(left, "LOOK"))
            self._ovq_switches(self._ovq_section(left, "SWITCHES"))
            self._ovq_tools(self._ovq_section(left, "TOOLS ON THE OVERLAY"))
            self._ovq_helpers(self._ovq_section(right, "HELPERS"))
            self._ovq_prices(self._ovq_section(right, "PRICE CHECKS"), search=self._ovq_room())
        foot = tk.Frame(box, bg=P1, padx=12, pady=8)
        foot.pack(fill="x")
        allb = tk.Label(foot, text="All settings…", bg=Q["field"], fg=Q["text"], font=(F, 11), pady=4, cursor="hand2",
                        highlightthickness=1, highlightbackground=Q["line"])
        allb.pack(side="left", fill="x", expand=True)
        allb.bind("<Button-1>", lambda _e: self.ov_quick_all())
        # 2.125.3 (feedback: a Reload Overlay button for when the overlay has issues)
        rl = tk.Label(foot, text="⟳", bg=Q["field"], fg=Q["text"], font=(F, 11), padx=8, pady=2, cursor="hand2",
                      highlightthickness=1, highlightbackground=Q["line"])
        if not only:
            rl.pack(side="left", padx=(8, 0), fill="y")
        rl.bind("<Button-1>", lambda _e: (self.ov_quick_close(), self.overlay_reload()))
        rl.bind("<Enter>", lambda _e: rl.config(highlightbackground=Q["accent"]))
        rl.bind("<Leave>", lambda _e: rl.config(highlightbackground=Q["line"]))
        Tooltip(rl, QUICK_TIPS["Reload Overlay"])
        self.ovq_reload = rl
        allb.bind("<Enter>", lambda _e: allb.config(highlightbackground=Q["accent"]))
        allb.bind("<Leave>", lambda _e: allb.config(highlightbackground=Q["line"]))
        w.bind("<Escape>", self.ov_quick_close)
        w.update_idletasks()
        ww, wh = w.winfo_reqwidth(), w.winfo_reqheight()
        x0, y0 = (e.x_root, e.y_root) if e is not None else (self.root.winfo_pointerx(), self.root.winfo_pointery())
        try:
            from .alerts_page import game_rect
            g = game_rect()
        except Exception:
            g = None
        if not g:
            g = (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        x, y = self._ovq_by_cog(ww, wh, g, x0, y0) if only else self._ovq_spot(ww, wh, g, x0, y0)
        w.geometry(f"+{int(x)}+{int(y)}")
        from .overlaywin import foreign_foreground
        self._ovq_back = foreign_foreground()           # the game in front as the box opens
        w.deiconify()
        try:
            w.focus_force()
        except tk.TclError:
            pass
        w.bind("<FocusOut>", lambda _e: self.root.after(150, self._ovq_focus_gone))

    def _ovq_section(self, col, title):
        """Owner, 25 Dec 2026: "needs visual hierarchy/visual separation improvements": each group has its own title
        band and border. -> the frame its rows go in."""
        Q = self.ovq_P
        f = tk.Frame(col, bg=Q["bg"], highlightthickness=1, highlightbackground=Q["line"])
        f.pack(fill="x", pady=(0, 8))
        tk.Label(f, text=title, bg=Q["band"], fg=Q["accent"], font=(Q["body"], 11, "bold"), anchor="w", padx=8, pady=4).pack(fill="x")
        body = tk.Frame(f, bg=Q["bg"], padx=8, pady=8)
        body.pack(fill="x")
        return body

    def _ovq_row(self, body, label, value, fn):
        Q = self.ovq_P
        v = tk.BooleanVar(value=bool(value))
        cb = tk.Checkbutton(body, text=label, variable=v, command=lambda: fn(bool(v.get())), bg=Q["bg"], fg=Q["text"],
                            activebackground=Q["bg"], activeforeground=Q["text"], selectcolor=Q["field"],
                            font=(Q["body"], 11), anchor="w", highlightthickness=0, bd=0)
        cb.pack(anchor="w", pady=2)
        Tooltip(cb, QUICK_TIPS.get(label, ""))
        self.ovq_vars[label] = v
        return v

    def _ovq_look(self, body):
        """Layout, Style, Place and Opacity: the Overlay beside this box changes as they are picked."""
        Q = self.ovq_P
        P1, F = Q["bg"], Q["body"]
        # 2.124.1 (feedback: Quick settings needs a panel | bar toggle as well): the Layout, as in Settings
        # (2.125.1: chips in the overlay's style, the one in use with ✓). Owner: Layout [Bar] [Panel] [Split], then Style
        from .merged_page import LAYOUTS
        lrow = tk.Frame(body, bg=P1)
        lrow.pack(fill="x", pady=(0, 8))
        tk.Label(lrow, text="Layout", bg=P1, fg=Q["text"], font=(F, 11)).pack(side="left")
        self.ovq_layout_chips = {}
        for i, key in enumerate(LAYOUTS):
            ch = tk.Label(lrow, font=(F, 11), padx=8, pady=4, cursor="hand2", highlightthickness=1)
            ch.pack(side="left", padx=(12 if i == 0 else 4, 0))
            ch.bind("<Button-1>", lambda _e, k=key: self._ovq_layout(LAYOUTS[k]))
            self.ovq_layout_chips[key] = ch
        self._ovq_layout_paint()
        Tooltip(lrow, QUICK_TIPS["Layout"])
        # 2.110.0 (feedback): no Overlay ON | OFF here - the overlay's Style instead
        from .ovlight import STYLES
        srow = tk.Frame(body, bg=P1)
        srow.pack(fill="x", pady=(0, 8))
        tk.Label(srow, text="Style", bg=P1, fg=Q["text"], font=(F, 11)).pack(side="left")
        names = list(STYLES.values())
        self.ovq_style = tk.StringVar(value=STYLES.get(self.ov_look(), names[0]))
        cb = dropdown(srow, self.ovq_style, names, width=24, on_pick=lambda _v: self._ovq_style())
        cb.pack(side="right", padx=(12, 0))
        try:
            self.ov_combo(cb)                                       # (in the overlay's style)
        except Exception:
            buglog.caught()
        Tooltip(srow, QUICK_TIPS["Style"])
        # 2.130.0 (feedback: a dropdown on the cog to choose the location - top or bottom for the bar style, left
        # or right for the panel style): where it sits; picking one puts it there (wherever it was dragged)
        prow = tk.Frame(body, bg=P1)
        prow.pack(fill="x", pady=(0, 8))
        tk.Label(prow, text="Place", bg=P1, fg=Q["text"], font=(F, 11)).pack(side="left")
        opts = self.ov_spots()
        self.ovq_place = tk.StringVar(value=opts.get(self.ov_spot(), next(iter(opts.values()))))
        pc = dropdown(prow, self.ovq_place, list(opts.values()), width=24, on_pick=lambda _v: self.ov_spot_set(
            next((k for k, v in self.ov_spots().items() if v == self.ovq_place.get()), None)))
        pc.pack(side="right", padx=(12, 0))
        try:
            self.ov_combo(pc)
        except Exception:
            buglog.caught()
        Tooltip(prow, QUICK_TIPS["Place"])
        self.ovq_place_box = pc
        # 3.4.6 owner, 1 Dec: the one opacity
        from .overlaywin import OPACITY_MIN
        orow = tk.Frame(body, bg=P1)
        orow.pack(fill="x")
        tk.Label(orow, text="Opacity", bg=P1, fg=Q["text"], font=(F, 11)).pack(side="left")
        self.ovq_op_var = ov = tk.IntVar(value=max(OPACITY_MIN, self.ov_opacity_get("session")))
        self.ovq_op_pct = tk.Label(orow, text=f"{round(ov.get() * 100 / 255)}%", bg=P1, fg=Q["muted"],
                                   font=(F, 11), width=5, anchor="e")
        self.ovq_op_pct.pack(side="right")
        sc = ttk.Scale(orow, from_=OPACITY_MIN, to=255, variable=ov, orient="horizontal", length=150,
                       command=lambda _v: self.on_ov_opacity(value=ov.get()), style=self._ovq_scale_style(Q))
        sc.pack(side="right")
        from .ui.slider import as_percent
        as_percent(sc)

    def _ovq_switches(self, body):
        cfg = self.tracker_cfg()
        self._ovq_row(body, "Sound", SETTINGS.get("helpers_sound", False), self.helpers_sound_set)
        self.ovq_lock = self._ovq_row(body, "Lock position", cfg.get("mlocked"), self._ovq_lock)
        self.ovq_ct = self._ovq_row(body, "Click-through", self.click_through_on(), self.ov_click_through_set)
        self.ovq_hidecap = self._ovq_row(body, HIDECAP, self.overlay_hide_capture(), self.ov_hidecap_set)
        hidecap_gray(body.winfo_children()[-1])

    def _ovq_tools(self, body):
        self.ovq_chips = {}
        self._ovq_chip_grid(body, QUICK_BAR, 3)

    def _ovq_helpers(self, body):
        """Every helper, a chip each, by group."""
        Q = self.ovq_P
        for i, (title, items) in enumerate(quick_groups()):
            tk.Label(body, text=title, bg=Q["bg"], fg=Q["text"], font=(Q["body"], 11, "bold"), anchor="w").pack(
                fill="x", pady=(0 if i == 0 else 8, 4))
            self._ovq_chip_grid(body, items, 3)

    SEARCH_ROOM = 930                       # a game window lower than this has no room for the search rows as well

    def _ovq_room(self):
        from .alerts_page import game_rect
        try:
            g = game_rect()
        except Exception:
            g = None
        return (g[3] if g else self.root.winfo_screenheight()) >= self.SEARCH_ROOM

    def _ovq_prices(self, body, search=True):
        """Owner, 25 Dec 2026 ("Approve page 3 price checks options"): where a price check shows, where its listings go
        and what plays when it is done."""
        from .core import ownsound
        from .pcpop import beside_on
        Q = self.ovq_P
        self.ovq_pc = {}
        for i, (name, tip, picks) in enumerate((
                ("Price shows", "Price shows", (("over", "On the Overlay"), ("app", "In the app"))),
                ("Listings", "Listings", (("under", "Under the mods"), ("beside", "Beside the item"))),
                ("Sound", "Price sound", (("off", "Off"), ("default", "Default"), ("own", "Your file"))))):
            row = tk.Frame(body, bg=Q["bg"])
            row.pack(fill="x", pady=(0 if i == 0 else 8, 0))
            lab = tk.Label(row, text=name, bg=Q["bg"], fg=Q["text"], font=(Q["body"], 11))
            lab.pack(side="left")
            Tooltip(lab, QUICK_TIPS[tip])
            for key, words in reversed(picks):
                ch = tk.Label(row, font=(Q["body"], 11), padx=8, pady=4, cursor="hand2", highlightthickness=1)
                ch.pack(side="right", padx=(4, 0))
                ch.bind("<Button-1>", lambda _e, k=key: self._ovq_price_pick(k))
                ch.label = words
                self.ovq_pc[key] = ch
        if search:                                           # (else on the price card's cog and in Settings)
            self._ovq_search(body)
        self.ovq_pc_said = tk.Label(body, text="", bg=Q["bg"], fg=Q["text"], font=(Q["body"], 10), anchor="e")
        self._ovq_pc_state = lambda: {
            "over" if self.pc_show_get() == "both" else "app", "beside" if beside_on() else "under",
            "off" if not SETTINGS.get("pc_sound", True) else "own" if ownsound.have() else "default"}
        self._ovq_price_paint()

    def _ovq_search(self, body):
        """A157, owner: "I would like the % variance option added to the quick settings under price checks ... We can
        probably add most of the search options": Settings › Price checking › Search Options' own values."""
        Q = self.ovq_P
        self.ovq_search = {}
        for key, name, words in self.search_options():
            row = tk.Frame(body, bg=Q["bg"])
            row.pack(fill="x", pady=(8, 0))
            tk.Label(row, text=name, bg=Q["bg"], fg=Q["text"], font=(Q["body"], 11)).pack(side="left")
            v = tk.StringVar(value=words[self.search_option(key)])
            cb = dropdown(row, v, list(words.values()), width=24, on_pick=lambda _v, k=key, w=words, sv=v: self.search_option_set(
                k, next((n for n, t in w.items() if t == sv.get()), None)))
            cb.pack(side="right", padx=(12, 0))
            try:
                self.ov_combo(cb)
            except Exception:
                buglog.caught()
            self.ovq_search[key] = v
        ch = tk.Label(body, text="Defaults", bg=Q["bg"], fg=Q["text"], font=(Q["body"], 11), padx=8, pady=4, cursor="hand2",
                      highlightthickness=1, highlightbackground=Q["line"])
        ch.pack(anchor="e", pady=(8, 0))
        ch.bind("<Button-1>", lambda _e: self._ovq_search_defaults())
        self.ovq_search_reset = ch

    def _ovq_search_defaults(self):
        """The Defaults button in Settings, pressed here: the same three rows."""
        from .config import DEFAULTS
        for key, _name, words in self.search_options():
            if key != "price_unit":
                self.search_option_set(key, DEFAULTS[key])
                self.ovq_search[key].set(words[DEFAULTS[key]])

    def _ovq_price_paint(self, why=""):
        on = self._ovq_pc_state()
        for key, ch in self.ovq_pc.items():
            self._ovq_chip_look(ch, key in on, ch.label)
        try:
            self.ovq_pc_said.config(text="! " + why if why else "")
            self.ovq_pc_said.pack(fill="x", pady=(4, 0)) if why else self.ovq_pc_said.pack_forget()
        except tk.TclError:
            pass

    def _ovq_price_pick(self, key):
        why = ""
        if key in ("over", "app"):
            self.pc_show_set("both" if key == "over" else "front")
        elif key in ("under", "beside"):
            self.pcpop_beside(key == "beside")
        else:
            from . import sound
            from .core import ownsound
            if key == "own":
                got = self._ovq_sound_file()
                if not got:
                    return
                why = ownsound.take(got)
            elif key == "default":
                ownsound.drop()
            if not why:
                SETTINGS["pc_sound"] = key != "off"
                save_json("settings.json", SETTINGS)
                if key != "off":
                    sound.play_price(self.root)
        self._ovq_price_paint(why)

    def _ovq_sound_file(self):
        """Windows' own file window, in front of the game; this box stays open under it."""
        from tkinter import filedialog
        self._ovq_hold = True
        try:
            return filedialog.askopenfilename(parent=self.ov_quick_win, title="Pick a .wav file", filetypes=[("Sound", "*.wav")])
        finally:
            self._ovq_hold = False
            try:
                self.ov_quick_win.focus_force()
            except (tk.TclError, AttributeError):
                pass

    def _ovq_chip_grid(self, body, items, cols):
        from .alerts_page import HELPER_BLURBS, helper_tip
        Q = self.ovq_P
        grid = tk.Frame(body, bg=Q["bg"])
        grid.pack(fill="x")
        for c in range(cols):
            grid.columnconfigure(c, weight=1, uniform="chips")
        for i, (label, key) in enumerate(items):
            b = tk.Label(grid, text=label, font=(Q["body"], 11), padx=8, pady=4,
                         cursor="" if quick_locked(key) else "hand2", highlightthickness=1)
            b.grid(row=i // cols, column=i % cols, sticky="ew", padx=(0, 4 if i % cols < cols - 1 else 0), pady=(0, 4))
            b.bind("<Button-1>", lambda _e, k=key: self._ovq_chip(k))
            if quick_locked(key):
                from .temple import OFF_TIP
                Tooltip(b, OFF_TIP)
            else:
                Tooltip(b, helper_tip(key, self.look_key_text()) if key in HELPER_BLURBS else QUICK_TIPS.get(key, ""))
            b.label = label
            self.ovq_chips[key] = b
            self._ovq_paint(key)

    @staticmethod
    def _ovq_by_cog(ww, wh, g, x0, y0):
        """The card's own menu: under the cog, its right edge by it, on the game's monitor."""
        gx, gy, gw, gh = g
        return min(max(gx, x0 - ww + 20), gx + gw - ww), min(max(gy, y0 + 16), max(gy, gy + gh - wh))

    def _ovq_spot(self, ww, wh, g, x0, y0, now=None):
        """Where the box opens on the game's monitor g: the middle of the game, clear of the Overlay, so both stay
        in view; no room there: over or beside the Overlay, else by the cog at x0, y0. now: where it is, kept while it
        is clear. -> (x, y)"""
        gx, gy, gw, gh = g
        rects = []
        for w in (getattr(self, "mg_win", None), getattr(self, "mg_win2", None)):
            try:
                if w is not None and w.winfo_ismapped():
                    rects.append((w.winfo_rootx(), w.winfo_rooty(), w.winfo_rootx() + w.winfo_width(), w.winfo_rooty() + w.winfo_height()))
            except (tk.TclError, AttributeError):
                continue

        def clear(x, y):
            return gx <= x <= gx + gw - ww and gy <= y <= gy + gh - wh and not any(
                x < r[2] and r[0] < x + ww and y < r[3] and r[1] < y + wh for r in rects)
        mid = gx + (gw - ww) // 2, gy + (gh - wh) // 2
        tries = ([now] if now else []) + [mid]
        if rects:
            top, low = min(r[1] for r in rects), max(r[3] for r in rects)
            lft, rgt = min(r[0] for r in rects), max(r[2] for r in rects)
            side = min(max(gy, low - wh), max(gy, gy + gh - wh))
            tries += [(mid[0], top - wh - 12), (rgt + 12, side), (lft - ww - 12, side), (mid[0], low + 12)]
        for p in tries:
            if clear(*p):
                return p
        return min(max(gx, x0 - ww + 20), gx + gw - ww), min(max(gy, y0 - wh - 12), max(gy, gy + gh - wh))

    def _ovq_scale_style(self, Q):
        """The Opacity slider in the overlay Style's colors, like the rest of the box. -> its ttk style name."""
        from .style import own_colors
        name = "OvQ.Horizontal.TScale"
        try:
            with own_colors():
                ttk.Style(self.root).configure(name, troughcolor=Q["field"], background=Q["band"],
                                               bordercolor=Q["line"], lightcolor=Q["band"], darkcolor=Q["band"])
        except tk.TclError:
            return "Horizontal.TScale"
        return name

    def _ovq_focus_gone(self):
        w = getattr(self, "ov_quick_win", None)
        if w is None or getattr(self, "_ovq_hold", False):
            return
        try:                                     # 2.112.3: Tk's own name for the focus - a dropdown's open list
            f = str(w.tk.call("focus"))          # (".…combobox.popdown.f.l") isn't a tkinter widget, so focus_get()
        except tk.TclError:                      # failed, read as "focus left", and closed the box under the list
            f = ""
        if not f.startswith(str(w)):
            self.ov_quick_close()

    def _ovq_paint(self, key):
        b = (getattr(self, "ovq_chips", None) or {}).get(key)
        if b is None:
            return
        on = self.quick_bar_on(key)
        self._ovq_chip_look(b, on, getattr(b, "label", b.cget("text").lstrip("✓ ")))
        if quick_locked(key):                                    # grayed: the muted text color, no ✓
            Q = getattr(self, "ovq_P", None) or self.ov_quick_style()
            try:
                b.config(fg=Q.get("muted", C["muted"]))
            except tk.TclError:
                pass

    def _ovq_chip_look(self, b, on, label):
        """A chip in the overlay's style; on: ✓, the accent edge and the field background; off: the same text color
        and a dim edge (2.124.0: a mark and a word, not color alone)."""
        Q = getattr(self, "ovq_P", None) or self.ov_quick_style()
        try:
            b.config(text=("✓ " if on else "") + label, **chip_colors(Q, on))
        except tk.TclError:
            pass

    def _ovq_layout_paint(self):
        from .merged_page import LAYOUTS
        for key, ch in (getattr(self, "ovq_layout_chips", None) or {}).items():
            self._ovq_chip_look(ch, key == self.merged_layout(), LAYOUTS[key])

    def _ovq_chip(self, key):
        if quick_locked(key):                                    # 3.4.8 owner: Temple Helper can't be switched on
            return
        self.quick_bar_set(key, not self.quick_bar_on(key))
        self._ovq_paint(key)

    def _ovq_style(self):
        """2.110.0: a style picked here - the overlay is drawn again in it."""
        from .ovlight import STYLES
        name = self.ovq_style.get()
        key = next((k for k, v in STYLES.items() if v == name), None)
        if key and key != self.ov_look():
            self.ov_look_set(style=key)
            self._ovq_rebuild()                              # 2.125.1: the box takes the new style too, where it is

    def _ovq_rebuild(self):
        """Quick settings built again where it is, in the new style."""
        w = getattr(self, "ov_quick_win", None)
        if w is None:
            return
        try:
            x, y = w.winfo_x(), w.winfo_y()
            self.ov_quick_show(only=getattr(self, "ovq_only", None))
            self.ov_quick_win.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass

    def _ovq_clear(self):
        """The new layout sits under the box: the box moves clear of it."""
        w = getattr(self, "ov_quick_win", None)
        if w is None:
            return
        from .alerts_page import game_rect
        try:
            self.root.update_idletasks()
            g = game_rect() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
            ww, wh = w.winfo_width(), w.winfo_height()
            x, y = self._ovq_spot(ww, wh, g, w.winfo_x() + ww - 20, w.winfo_y() + wh + 12, now=(w.winfo_x(), w.winfo_y()))
            w.geometry(f"+{int(x)}+{int(y)}")
        except tk.TclError:
            pass

    def _ovq_layout(self, name):
        """Bar | Panel | Split picked here - the overlay is built again."""
        from .merged_page import LAYOUTS
        key = next((k for k, t in LAYOUTS.items() if t == name), None)
        if not key or key == self.merged_layout():
            return
        self.merged_set(layout=key)
        self._ovq_layout_paint()                                  # (UI rule 22: the chips repaint, the box stays)
        self._ovq_clear()
        box = getattr(self, "ovq_place_box", None)          # (2.130.0: Place's choices follow the layout)
        try:
            if box is not None and box.winfo_exists():
                opts = self.ov_spots()
                box.configure(values=list(opts.values()))
                self.ovq_place.set(opts[self.ov_spot()])
        except tk.TclError:
            pass

    def overlay_reload(self):
        """Reload Overlay (2.125.3): the overlay, its lines and its open helpers built again, and the loop that keeps
        them over the game started again."""
        from . import overlaywin as OW
        try:
            OW._LIVE[:] = [w for w in OW._LIVE if OW._alive(w)]
            if OW._JOB[0] is not None:
                try:
                    self.root.after_cancel(OW._JOB[0])
                except tk.TclError:
                    pass
                OW._JOB[0] = None
            self.merged_set()
            if OW._JOB[0] is None:
                OW._JOB[0] = self.root.after(OW.TICK_MS, OW._tick, self.root)
            self._say("Overlay reloaded")
        except Exception:
            self.log_error("reloading the overlay")

    def _ovq_lock(self, on):
        self.overlay_lock(on)
