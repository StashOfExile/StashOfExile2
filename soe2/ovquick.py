"""P4 (2.108.0, feedback: a mini settings page over the game on a right click of the cog wheel): right-click the
overlay's ⚙ = Quick settings, a small box over the game, above the cog and on the game's monitor. (2.119.0: either
click - All settings… in it opens the Overlay page (Helpers) in the app.) Style (2.110.0 - the Overlay ON | OFF switch is gone from here), Sound,
Lock position, Click-through, Hide all overlay information from screen captures (3.0.6), Session timer on its own (3.4.0), Helpers (2.118.0: each helper on / off - the bar has no switches for them any
more) and On the bar (the tools' menus). Esc, ✕, a click elsewhere or the cog again closes it.
GGG ToS: a window over the game; nothing is sent to the game."""
import tkinter as tk
from tkinter import ttk

from . import buglog
from .config import SETTINGS, save_json
from .ova8 import SES_OWN, SES_OWN_TIP
from .style import C, Tooltip
from .ui.dropdown import dropdown

# (label, key): the helpers switched on / off, then the tools' menus on the bar
# 2.131.1: every helper, as a chip. Owner: in the same groups and order as Overlay › Helpers (AlertsPage.HELPER_GROUPS)
def _labels():
    """3.0.6 audit (one name per feature): a chip says its helper's name, as Overlay › Helpers does."""
    from .alerts_page import AlertsPage
    return AlertsPage.HELPER_NAMES


def quick_locked(key):
    """A helper that can't be switched on now: 3.4.8, the Temple Helper (temple.TEMPLE_LOCKED)."""
    from . import temple
    return key == "temple" and temple.TEMPLE_LOCKED


def quick_groups():
    """[(group, ((label, key), ...))] - Overlay › Helpers' groups, in its order."""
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
    """Off Windows the capture switch is grayed, in Options and in Quick settings."""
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
              "Layout": "Bar: on the game's XP bar. Panel: a card you place anywhere. Split: two halves by the orbs",
              "Swap sides": "Puts the session's half by the mana orb and the tools' half by the life orb, or the other way round",
              "Sound": "Every helper's alert sound, on or off",
              "Lock position": "Keeps the overlay where it is - no dragging it by accident",
              "Place": "Where the overlay sits: the Bar on the XP bar or at the top, the Panel left or right. Picking "
                       "one puts it there, wherever you dragged it",
              "Click-through": "Clicks go through the overlay to the game",
              HIDECAP: hidecap_tip("Screenshots, recordings and streams won't show the Overlay"),
              SES_OWN: SES_OWN_TIP.rstrip("."),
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

    # ---------------------------------------------------------------- the one Sound (shared with Overlay › Helpers)
    def helpers_sound_set(self, on):
        """Every helper's alert sound on or off (the Sound switch here and on Overlay › Helpers)."""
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
        v = getattr(self, "al_sound_all", None)
        if v is not None and bool(v.get()) != on:
            v.set(on)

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
        return {"bg": P["bg"], "band": band or P.get("field") or P["bg"], "text": P["text"],
                "muted": P["muted"], "line": P["line"],
                "accent": P["head"] if P.get("poe") else (P.get("accent") or P["head"]),     # (Classic: its gold)
                "field": P.get("cell_bg") or P.get("field") or P["bg"], "font": P.get("font") or "Segoe UI",
                "hfont": P.get("hfont") or P.get("font") or "Segoe UI",
                "body": P.get("body") or P.get("font") or "Segoe UI"}

    def ov_quick_show(self, e=None):
        self.ov_quick_close()
        Q = self.ovq_P = self.ov_quick_style()
        P1, P2, F = Q["bg"], Q["band"], Q["body"]      # (F: the body font; the display font only titles the box)
        # (the style's own frame round it - its edge, width and inner line - as on the overlay's windows)
        from .overlaywin import pal, skin_inner
        P = pal()
        w = tk.Toplevel(self.root, bg=P.get("leather") or Q["line"], highlightthickness=1,
                        highlightbackground=P.get("edge") or Q["line"])
        w._soe2_over_game = True                 # r191 owner: its dropdowns in the overlay Style, not the app theme
        w.withdraw()
        w.overrideredirect(True)
        try:
            w.attributes("-topmost", True)
            from .overlaywin import CURRENT_OPACITY, alpha   # 3.4.1 owner: the one opacity
            if CURRENT_OPACITY[0] is not None:
                w.attributes("-alpha", alpha(CURRENT_OPACITY[0]))
        except tk.TclError:
            pass
        self.ov_quick_win = w
        box = skin_inner(w, P, True, max(1, int(P.get("border") or 0)), P1)
        head = tk.Frame(box, bg=P2, padx=12, pady=8, highlightthickness=0)
        head.pack(fill="x")
        tk.Label(head, text="Quick settings", bg=P2, fg=Q["text"], font=(Q["hfont"], 12, "bold")).pack(side="left")
        x = tk.Label(head, text="✕", bg=P2, fg=Q["muted"], font=(F, 11), cursor="hand2", padx=4)
        x.pack(side="right")
        x.bind("<Button-1>", lambda _e: self.ov_quick_close())
        Tooltip(x, "Close")
        tk.Frame(box, bg=Q["accent"], height=2).pack(fill="x")
        body = tk.Frame(box, bg=P1, padx=12, pady=8)
        body.pack(fill="x")
        self.ovq_vars = {}

        def row(label, value, fn):
            v = tk.BooleanVar(value=bool(value))
            cb = tk.Checkbutton(body, text=label, variable=v, command=lambda: fn(bool(v.get())), bg=P1, fg=Q["text"],
                                activebackground=P1, activeforeground=Q["text"], selectcolor=Q["field"],
                                font=(F, 10), anchor="w", highlightthickness=0, bd=0)
            cb.pack(anchor="w", pady=2)
            Tooltip(cb, QUICK_TIPS.get(label, ""))
            self.ovq_vars[label] = v
            return v
        cfg = self.tracker_cfg()
        # 2.124.1 (feedback: Quick settings needs a panel | bar toggle as well): the Layout, as in Settings
        # (2.125.1: chips in the overlay's style, the one in use with ✓). Owner: Layout [Bar] [Panel] [Split], then Style
        from .merged_page import LAYOUTS
        lrow = tk.Frame(body, bg=P1)
        lrow.pack(fill="x", pady=(0, 8))
        tk.Label(lrow, text="Layout", bg=P1, fg=Q["text"], font=(F, 10)).pack(side="left")
        self.ovq_layout_chips = {}
        for i, key in enumerate(LAYOUTS):
            ch = tk.Label(lrow, font=(F, 10), padx=8, pady=4, cursor="hand2", highlightthickness=1)
            ch.pack(side="left", padx=(12 if i == 0 else 4, 0))
            ch.bind("<Button-1>", lambda _e, k=key: self._ovq_layout(LAYOUTS[k]))
            self.ovq_layout_chips[key] = ch
        self._ovq_layout_paint()
        Tooltip(lrow, QUICK_TIPS["Layout"])
        self.ovq_swap = None
        if self.merged_layout() == "split":                         # (the one place Swap sides lives)
            from .ovsplit import SWAP
            self.ovq_swap = row("Swap sides", self.split_swapped(), self.split_swap_set)
            cb = body.winfo_children()[-1]
            cb.configure(text=SWAP)
            cb.pack_configure(pady=(0, 8))
        # 2.110.0 (feedback): no Overlay ON | OFF here - the overlay's Style instead
        from .ovlight import STYLES
        srow = tk.Frame(body, bg=P1)
        srow.pack(fill="x", pady=(0, 8))
        tk.Label(srow, text="Style", bg=P1, fg=Q["text"], font=(F, 10)).pack(side="left")
        names = list(STYLES.values())
        self.ovq_style = tk.StringVar(value=STYLES.get(self.ov_look(), names[0]))
        cb = dropdown(srow, self.ovq_style, names, width=24, on_pick=lambda _v: self._ovq_style())
        cb.pack(side="right")
        try:
            self.ov_combo(cb)                                       # (in the overlay's style)
        except Exception:
            buglog.caught()
        Tooltip(srow, QUICK_TIPS["Style"])
        # 2.130.0 (feedback: a dropdown on the cog to choose the location - top or bottom for the bar style, left
        # or right for the panel style): where it sits; picking one puts it there (wherever it was dragged)
        prow = tk.Frame(body, bg=P1)
        prow.pack(fill="x", pady=(0, 8))
        tk.Label(prow, text="Place", bg=P1, fg=Q["text"], font=(F, 10)).pack(side="left")
        opts = self.ov_spots()
        self.ovq_place = tk.StringVar(value=opts.get(self.ov_spot(), next(iter(opts.values()))))
        pc = dropdown(prow, self.ovq_place, list(opts.values()), width=24, on_pick=lambda _v: self.ov_spot_set(
            next((k for k, v in self.ov_spots().items() if v == self.ovq_place.get()), None)))
        pc.pack(side="right")
        try:
            self.ov_combo(pc)
        except Exception:
            buglog.caught()
        Tooltip(prow, QUICK_TIPS["Place"])
        self.ovq_place_box = pc
        # 3.4.6 owner, 1 Dec: the one opacity, here too - the same slider as Overlay › Appearance's
        from .overlaywin import OPACITY_MIN
        orow = tk.Frame(body, bg=P1)
        orow.pack(fill="x", pady=(0, 8))
        tk.Label(orow, text="Opacity", bg=P1, fg=Q["text"], font=(F, 10)).pack(side="left")
        self.ovq_op_var = ov = tk.IntVar(value=max(OPACITY_MIN, self.ov_opacity_get("session")))
        self.ovq_op_pct = tk.Label(orow, text=f"{round(ov.get() * 100 / 255)}%", bg=P1, fg=Q["muted"],
                                   font=(F, 9), width=5, anchor="e")
        self.ovq_op_pct.pack(side="right")
        sc = ttk.Scale(orow, from_=OPACITY_MIN, to=255, variable=ov, orient="horizontal", length=150,
                       command=lambda _v: self.on_ov_opacity(value=ov.get()), style=self._ovq_scale_style(Q))
        sc.pack(side="right")
        from .ui.slider import as_percent
        as_percent(sc)
        row("Sound", SETTINGS.get("helpers_sound", False), self.helpers_sound_set)
        # 2.120.1: Lock position and Click-through, as in Options. Owner, 3 Dec: the capture switch here too, the
        # same setting as Overlay › Options; ov_hidecap_set keeps the two boxes agreeing
        self.ovq_lock = row("Lock position", cfg.get("mlocked"), self._ovq_lock)
        self.ovq_ct = row("Click-through", self.click_through_on(), self.ov_click_through_set)
        self.ovq_hidecap = row(HIDECAP, self.overlay_hide_capture(), self.ov_hidecap_set)
        hidecap_gray(body.winfo_children()[-1])
        # 3.4.0 owner: the same setting as Overlay › On the Overlay's (ses_own_boxes keeps the two boxes agreeing)
        self.ovq_ses_own = row(SES_OWN, cfg.get("ses_own"), self.ses_own_switch)
        self.ovq_chips = {}
        sections = [("HELPERS", None)] + [(g, items) for g, items in quick_groups()] + [("ON THE BAR", QUICK_BAR)]
        for title, items in sections:
            if items is None or title == "ON THE BAR":             # (the two headings)
                tk.Label(body, text=title, bg=P1, fg=Q["text"], font=(F, 10, "bold"), anchor="w").pack(
                    fill="x", pady=(8, 4))
            if items is None:
                continue
            if title != "ON THE BAR":                              # (a helper group, as on Overlay › Helpers)
                tk.Label(body, text=title, bg=P1, fg=Q["text"], font=(F, 10), anchor="w").pack(fill="x", pady=(2, 2))
            grid = tk.Frame(body, bg=P1)
            grid.pack(fill="x")
            for i, (label, key) in enumerate(items):
                b = tk.Label(grid, text=label, font=(F, 10), padx=8, pady=4,
                             cursor="" if quick_locked(key) else "hand2", highlightthickness=1)
                b.grid(row=i // 4, column=i % 4, sticky="ew", padx=(0, 4), pady=(0, 4))
                b.bind("<Button-1>", lambda _e, k=key: self._ovq_chip(k))
                from .alerts_page import HELPER_BLURBS, helper_tip
                if quick_locked(key):
                    from .temple import OFF_TIP
                    Tooltip(b, OFF_TIP)
                else:
                    Tooltip(b, helper_tip(key, self.look_key_text()) if key in HELPER_BLURBS else QUICK_TIPS.get(key, ""))
                b.label = label
                self.ovq_chips[key] = b
                self._ovq_paint(key)
        foot = tk.Frame(box, bg=P1, padx=12, pady=8)
        foot.pack(fill="x")
        allb = tk.Label(foot, text="All settings…", bg=Q["field"], fg=Q["text"], font=(F, 10), pady=4, cursor="hand2",
                        highlightthickness=1, highlightbackground=Q["line"])
        allb.pack(side="left", fill="x", expand=True)
        allb.bind("<Button-1>", lambda _e: (self.ov_quick_close(), self.overlay_settings_go()))
        # 2.125.3 (feedback: a Reload Overlay button for when the overlay has issues)
        rl = tk.Label(foot, text="⟳", bg=Q["field"], fg=Q["text"], font=(F, 11), padx=8, pady=2, cursor="hand2",
                      highlightthickness=1, highlightbackground=Q["line"])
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
        gx, gy, gw, gh = g
        x = min(max(gx, x0 - ww + 20), gx + gw - ww)              # (stays on the game's monitor)
        y = y0 - wh - 12 if y0 - wh - 12 >= gy else min(y0 + 16, gy + gh - wh)
        w.geometry(f"+{int(x)}+{int(y)}")
        from .overlaywin import foreign_foreground
        self._ovq_back = foreign_foreground()           # the game in front as the box opens
        w.deiconify()
        try:
            w.focus_force()
        except tk.TclError:
            pass
        w.bind("<FocusOut>", lambda _e: self.root.after(150, self._ovq_focus_gone))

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
        if w is None:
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
        """2.110.0: a style picked here - the overlay is drawn again in it (Overlay › Appearance shows it too)."""
        from .ovlight import STYLES
        name = self.ovq_style.get()
        key = next((k for k, v in STYLES.items() if v == name), None)
        if key and key != self.ov_look():
            self.ov_look_set(style=key)
            self._ovq_rebuild()                              # 2.125.1: the box takes the new style too, where it is
            v = getattr(self, "ov_look_var", None)           # (Overlay › Appearance shows it too)
            if v is not None:
                try:
                    v.set(name)
                    self._ov_look_paint()
                except tk.TclError:
                    pass

    def _ovq_rebuild(self):
        """Quick settings built again where it is (a new style, or a layout with other rows)."""
        w = getattr(self, "ov_quick_win", None)
        if w is None:
            return
        try:
            x, y = w.winfo_x(), w.winfo_y()
            self.ov_quick_show()
            self.ov_quick_win.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass

    def _ovq_layout(self, name):
        """Bar | Panel | Split picked here - the overlay is built again (Overlay › Appearance shows it too)."""
        from .merged_page import LAYOUTS
        key = next((k for k, t in LAYOUTS.items() if t == name), None)
        if not key or key == self.merged_layout():
            return
        rows_change = "split" in (key, self.merged_layout())     # (UI rule 22: the box is built again only when it gets
        self.merged_set(layout=key)                               # or loses a row - Swap sides - else its chips repaint)
        self._ovq_layout_paint()
        if rows_change:
            self._ovq_rebuild()                             # (⇄ Swap sides shows only while the Layout is Split)
        box = getattr(self, "ovq_place_box", None)          # (2.130.0: Place's choices follow the layout)
        try:
            if box is not None and box.winfo_exists():
                opts = self.ov_spots()
                box.configure(values=list(opts.values()))
                self.ovq_place.set(opts[self.ov_spot()])
        except tk.TclError:
            pass
        v = getattr(self, "ov_layout_var", None)
        seg = getattr(self, "ov_layout_seg", None)
        try:
            if v is not None:
                v.set(name)
            if seg is not None:
                seg.pick(name, notify=False)
            pk = getattr(self, "ov_style_pick", None)
            if pk is not None:
                pk.set(self.ov_look(), redraw=True)
        except Exception:
            buglog.caught()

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
