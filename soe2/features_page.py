"""2.131.0 the Feature Picker, now Setup (features.py has the groups): asked once at the first start, one question
a screen - which features you use, whether you want the Overlay, which of its helpers - and the same feature switches
in Settings › General › Features (Run setup again opens it). The helpers' switches are their rows in Overlay ›
Helpers; Setup writes those same settings."""
import sys
import tkinter as tk
from tkinter import filedialog, ttk

from . import buglog
from . import features as FEAT
from . import temple as TM
from .config import SETTINGS, save_json
from .style import C, Tooltip


from .communitymods import SHARE_SUB_SETTINGS as _CM_SUB
from .core import setup_rules as SR
from .ui import fieldmark

SETUP_W = 880                        # Setup's width at 100 % scaling (it grows with the scaling, up to the screen)
SETUP_H = 700                        # and its height, on any screen (r236 owner: it filled a 1440p screen)
SETUP_EDGE = 44                      # room kept for the title bar at 100 % scaling (grows with the scaling too)
SETUP_HELPERS_LINE = "Overlay helpers: each one alerts you or shows something on the Overlay."
# Policy re-verify 10 Dec: GGG's overlay rules want the player to know what the game's log is read for, so Setup
# and About say it in the same words as docs/PRIVACY.md.
GAME_LOG_LINE = ("The app reads the game's log, Client.txt, for zone changes, whispers, deaths and run times. "
                 "It never changes the file, and the file never leaves your PC.")


def setup_helper_groups(groups):
    """Quick settings' groups as Setup's helpers step shows them: without League Plan, which step 1 asks (A100)."""
    return tuple((g, tuple(k for k in ks if k != "focus")) for g, ks in groups if any(k != "focus" for k in ks))


def setup_title(on, total):
    """Setup's title over a list: "Everything is on." only while every box is ticked."""
    return ("Everything is on. " if on == total else "") + "Untick what you don't need."


def setup_count_text(on, total, what):
    """Setup's count line: "✓ 5 of 9 features on"; with none ticked, "✖ 0 of 9 features on"."""
    return f"{'✓' if on else '✖'} {on} of {total} {what} on"


class FeaturesPage:
    # ---------------------------------------------------------------- applying
    def features_set(self, key, value):
        FEAT.set_on(key, value)
        save_json("settings.json", SETTINGS)
        self.features_apply()

    def features_apply(self):
        """Pages leave / come back to the menu; the overlay and its helpers follow the Game Overlay switch."""
        try:
            self.shell.features_changed()
        except Exception:
            buglog.caught()
        for fn in ("merged_build",):
            try:
                getattr(self, fn)()
            except Exception:
                buglog.caught()
        if not FEAT.on("overlay"):
            try:
                self.breach_dismiss()
                self.ws_hide()
                self.remnant_hide()
                self.favours_hide()
            except Exception:
                buglog.caught()
        if FEAT.on("overlay") and self.ritual_cfg().get("on"):
            try:
                self.ritual_start()
            except Exception:
                buglog.caught()
        try:
            self.features_paint()
        except Exception:
            buglog.caught()

    # ---------------------------------------------------------------- the switches (Settings and Setup)
    def features_paint(self):
        vs = getattr(self, "feat_vars", None) or {}
        for k, v in vs.items():
            try:
                if v.get() != FEAT.shown(k):
                    v.set(FEAT.shown(k))
            except tk.TclError:
                pass
        for k, v in (getattr(self, "feat_pages", None) or {}).items():       # Settings › Features: in place
            try:
                if v.get() != FEAT.page_on(k):
                    v.set(FEAT.page_on(k))
            except tk.TclError:
                pass

    # ---------------------------------------------------------------- Settings › Features (owner, 8 Dec 2026)
    PAGES_INTRO = "Off hides the page and stops it listening."
    HELPERS_NOTE = "The Overlay's helpers are switched in Quick settings on the Overlay."

    def features_page_set(self, key, on):
        FEAT.set_page(key, bool(on))
        save_json("settings.json", SETTINGS)
        self.features_apply()

    def pages_sections(self, parent, bg, live=True, skip=(), prefix="feat:", flat=False, cols=None, width=0,
                       lines=None, pad=8):
        """Every page's switch, in sections named like the sidebar's groups. live: a tick applies immediately, as in
        Settings › Features; else the caller applies them, as Setup does. skip: page keys left out.
        flat: one list with no section heads, for Setup on a short screen. cols and width: Setup knows its width
        before it shows, so it names the columns. lines(key, pc_key): each row's line, for Setup. pad: each band's
        padding.
        -> {page key: its on / off var}."""
        from . import newchip
        from .chrome import section as chrome_section
        from .names import PAGES
        from .overlay import key_label
        beta = {m for g in FEAT.BETA for m in g["modules"]} | {
            k for k, m in getattr(getattr(self, "shell", None), "modules", {}).items() if getattr(m, "beta", False)}
        if not hasattr(self, "tk_ov_switches"):
            self.tk_ov_switches = {}
        pc = key_label(SETTINGS.get("pc_key") or "") or ""
        pvars = {}
        groups = [(head, [r for r in rows if r[0] not in skip]) for head, rows in FEAT.PAGE_ROWS]
        if flat:
            groups = [("", [r for _h, rows in groups for r in rows])]
        for head, rows in groups:
            if not rows:
                continue
            if flat:
                body = tk.Frame(parent, bg=bg)
                body.pack(fill="x")
            else:
                outer, body = chrome_section(parent, head.title())
                outer.pack(fill="x", pady=(0, 8))
            items = []
            for key, _what in rows:
                what = lines(key, pc) if lines else FEAT.page_what(key, pc)
                if key in beta:                       # one BETA chip a page: here Beta is a word in the gray line
                    what = "Beta · " + what
                if newchip.page_new(key):
                    what = newchip.WORD.title() + " · " + what
                v = tk.BooleanVar(value=FEAT.page_on(key))
                pvars[key] = v
                cmd = (lambda k=key, v=v: self.features_page_set(k, v.get())) if live else (lambda: None)
                items.append((PAGES.get(key, key), v, cmd, what))      # A115: the line shows on every row
            if cols:
                self._ov_rows(body, items, prefix=prefix, most=cols, band=True, start=cols,
                              min_w=max(160, (width - 56) // cols), pad=pad)
            else:
                self._ov_rows(body, items, prefix=prefix, most=3, band=True)
            for key, _what in rows:
                if key in FEAT.ALWAYS_ON:             # Dashboard: ticked, and it can't be unticked
                    self.tk_ov_switches[prefix + PAGES.get(key, key)].state(["disabled"])
        return pvars

    def features_tab(self, parent, bg):
        """Every page with its own switch, in sections named like the sidebar's groups: the look of Overlay › On the
        Overlay. A switch is the app's tick box with its name and one gray line. -> {page key: its on / off var}."""
        sm = ("Segoe UI", 9)
        top = tk.Frame(parent, bg=bg)
        top.pack(fill="x", pady=(0, 8))
        tk.Label(top, text=self.PAGES_INTRO, bg=bg, fg=C["muted"], font=sm, anchor="w").pack(side="left")
        ttk.Button(top, text="Run setup again", command=self.features_picker).pack(side="right")
        pvars = self.pages_sections(parent, bg)
        tk.Label(parent, text=self.HELPERS_NOTE, bg=bg, fg=C["muted"], font=sm, anchor="w").pack(fill="x", pady=(4, 0))
        self.feat_pages = pvars
        return pvars

    # ---------------------------------------------------------------- Setup: asked once, one question a screen
    def features_maybe(self):
        """At start-up: Setup, unless answered - after the quick start / What's new card. (Someone updating has it
        answered already - migrations._helpers_one_switch.)"""
        again = bool(SETTINGS.get("setup_again"))                # (migrations._setup_again_a151: once, after the update)
        if FEAT.asked() in ("done", "never") and not getattr(self, "_drawer_setup_due", False) and not again:
            return None
        if self.drawer_defer(self.features_maybe):
            return None
        from .config import APP_VERSION
        from .whatsnew import lead_due                          # 3.0.0: "Why 3.0" first (after the quick start)
        if lead_due(SETTINGS.get("whatsnew_lead"), APP_VERSION):
            self.root.after(1500, self.features_maybe)
            return None
        if SETTINGS.get("seen_version") != APP_VERSION:          # 2.131.1 (feedback: it opened under What's new and
            self.root.after(1500, self.features_maybe)         # got lost): What's new / the quick start first -
            return None                                        # closing it brings Setup (close_whatsnew)
        wn = getattr(self, "_whatsnew", None)
        try:
            if wn is not None and wn.winfo_exists():
                self.root.after(1500, self.features_maybe)
                return None
        except tk.TclError:
            pass
        return self.features_picker(first=not again, update=again)

    def features_picker(self, first=False, update=False):
        """Setup: 1 pages, 2 theme, 3 the Overlay yes or no, 4 its look, 5 helpers, 6 the price check's layout (4 to 6
        only with the Overlay), 7 window, 8 updates and sharing. Each screen one question, one big button, a quiet Back and Skip. It writes
        the same settings as Settings › General › Features and Quick settings. first=True: the start-up one; A115:
        its × or Esc applies the X-close defaults. Else Settings' Run setup again, where × or Esc cancels. update: once for players who already have the
        app, all steps with their own picks set; step 1 says not to skip, and Skip changes nothing."""
        old = getattr(self, "feat_win", None)
        try:
            if old is not None and old.winfo_exists():
                old.lift()
                return old
        except tk.TclError:
            pass
        self._drawer_setup_due = False
        P2 = C["panel2"]
        w = tk.Toplevel(self.root, bg=C["accent"], padx=1, pady=1)
        w.title("Setup")
        try:
            w.transient(self.root)
        except tk.TclError:
            pass
        # A115 owner: X or Esc on the first Setup applies the X-close defaults; on Run setup again it cancels
        w.protocol("WM_DELETE_WINDOW", lambda: w.setup_x())
        w.bind("<Escape>", lambda _e: w.setup_x())
        w.setup_x = lambda: self.features_close(w)
        self.feat_win = w
        w.withdraw()                                   # (shown once it has its size and place - fit)
        # owner: one window in the middle of the screen, the same size and place on every page, tall enough for its
        # tallest page with no scroll bar (fit); a short screen gets the compact layout first
        from .style import dialog_anchor, monitor_rect
        try:
            ui = max(1.0, float(w.tk.call("tk", "scaling")) / (96 / 72))
        except (tk.TclError, ValueError):
            ui = 1.0
        mon = monitor_rect(w, *dialog_anchor(w, self.root))
        W = min(int(SETUP_W * ui), mon[2] - mon[0] - 16)
        cw = W - 34                                    # (the room inside: the border and the 16 px padding)
        w.resizable(False, False)
        inner = tk.Frame(w, bg=P2, padx=16, pady=16)
        inner.pack(fill="both", expand=True)
        step_l = tk.Label(inner, text="", bg=P2, fg=C["muted"], font=("Segoe UI", 9, "bold"), anchor="w")
        step_l.pack(fill="x")
        top = tk.Frame(inner, bg=P2)
        top.pack(fill="x")
        title_l = tk.Label(top, text="", bg=P2, fg=C["text"], font=("Segoe UI", 16, "bold"), anchor="w")
        title_l.pack(side="left")
        tip_l = tk.Label(top, text="ⓘ", bg=P2, fg=C["muted"], cursor="question_arrow")
        tip_l.pack(side="left", padx=8)
        tip = Tooltip(tip_l, "")
        intro_l = tk.Label(inner, text="", bg=P2, fg=C["muted"], anchor="w", justify="left", wraplength=cw - 40)
        intro_l.pack(fill="x", pady=(2, 12))
        intro_tip = Tooltip(intro_l, "")               # (only the last page's line has an ⓘ, as in Settings)
        holder = tk.Frame(inner, bg=P2)
        holder.pack(fill="both", expand=True)
        body = tk.Frame(holder, bg=P2)
        body.pack(fill="both", expand=True)
        area = None                                    # (a ScrollArea only when even the compact layout can't fit)
        foot = tk.Frame(inner, bg=P2)
        foot.pack(fill="x", pady=(16, 0))
        skip = tk.Label(foot, text=SR.UPDATE_SKIP if update else "Skip - use the defaults", bg=P2, fg=C["muted"], font=("Segoe UI", 9, "underline"),
                        cursor="hand2")
        skip.pack(side="left")
        if not update:
            Tooltip(skip, SR.SKIP_TIP)
        nxt = ttk.Button(foot, text="Next", style="Primary.TButton")      # owner: Back | Next, the orange button in
        nxt.pack(side="right", ipadx=24, ipady=8)                                            # the bottom right corner
        back = ttk.Button(foot, text="Back", style="Quiet.TButton")
        back.pack(side="right", padx=(0, 8), after=nxt)
        where_f = tk.Frame(foot, bg=P2)                # (a short screen: the page's place in the menu, beside Skip)
        where_f.pack(side="left", padx=(24, 0))

        # the answers (what's set now - a new install: everything on)
        from .community_page import share_now, share_rows
        # 3.4.6 owner, 8 Dec: Setup lists every page, as Settings › Features does; the Overlay has its own screen
        feat_keys = [k for k in FEAT.page_keys() if k not in FEAT.ALWAYS_ON and k != "tracker"]
        # A100, Worm, 20 Dec 2026: League Plan showed twice, as a page on step 1 and as a helper on step 3. Setup
        # asks once, on step 1; its Overlay part keeps its own switch in Quick settings.
        groups = setup_helper_groups(self.HELPER_GROUPS)
        helpers_on = any(self.helper_switch_on(k) for _g, ks in groups for k in ks)
        shared = share_now()                           # r98: what's on now - a new install: off, but Leaderboard times
        st = {"step": 0, "feats": None,               # 3.4.0 owner: the Overlay is on when any helper is
              "overlay": tk.StringVar(value="yes" if FEAT.on("overlay") or helpers_on else "no"),
              "share": {k: tk.BooleanVar(value=shared[k]) for k, *_r in share_rows()}, "name": tk.StringVar(),
              "helpers": {k: tk.BooleanVar(value=self.helper_switch_on(k))
                          for _g, ks in groups for k in ks},
              "beside": bool(SETTINGS.get("pc_beside")),
              "layout": self.merged_layout(), "style": self.ov_look(),   # (a new install: Bloodsteel, Split)
              "shape": tk.StringVar(value=self.drawer_cfg().get("shape", "drawer")),
              # 3.4.1 owner: automatic updates, asked on the same page as the window (Settings › General › Updates)
              # A115 owner: one switch, ON on a first Setup; Run setup again shows what is set now
              "updates": tk.BooleanVar(value=True if first else bool(SETTINGS.get("auto_update"))),
              "compact": False, "short": 0, "scroll": False}       # (short: the room in px)

        def gap():
            return 2 if st["compact"] else 8

        def clear():
            nonlocal P2
            P2 = C["panel2"]                             # (the theme step can have changed it)
            for c in body.winfo_children() + where_f.winfo_children():
                c.destroy()

        def head(step, total, title, intro, info, intro_more=""):
            step_l.config(text=f"Step {step} of {total}")
            title_l.config(text=title)
            intro_l.config(text=intro + ("  ⓘ" if intro_more else ""), cursor="question_arrow" if intro_more else "")
            intro_tip.text = intro_more
            tip.text = info
            tip_l.pack_forget() if not info else tip_l.pack(side="left", padx=8)

        def count_label(row=None):
            """row: compact, the count at the right end of that row (one line less)."""
            lab = tk.Label(row if row is not None else body, text="", bg=P2, fg=C["text"], font=("Segoe UI", 9, "bold"),
                           anchor="w")
            if row is not None:
                lab.pack(side="right")
            else:
                lab.pack(fill="x", pady=(0, gap()))
            return lab

        def live_count(lab, vars_, what):
            """The line above a list: how many of its boxes are ticked, kept up to date as they're clicked."""
            def paint(*_a):
                try:
                    on = sum(bool(v.get()) for v in vars_.values())
                    lab.config(text=setup_count_text(on, len(vars_), what))
                    title_l.config(text=setup_title(on, len(vars_)))     # (only says everything is on when it is)
                except tk.TclError:
                    pass                                     # (the screen was cleared)
            ids = [(v, v.trace_add("write", paint)) for v in vars_.values()]

            def gone(_e):                                    # Back and Next keep the same ticks, not their old lines
                for v, t in ids:
                    try:
                        v.trace_remove("write", t)
                    except tk.TclError:
                        pass
            lab.bind("<Destroy>", gone)
            paint()

        def total():
            return 8 if st["overlay"].get() == "yes" else 5    # (then how the app sits with the game, then sharing)

        def features_screen():
            clear()
            head(1, total(), setup_title(1, 1),
                 "An unticked page leaves the menu. The Overlay is next.",
                 "Your saved data stays on this PC while a page is off. Change these any time: Settings › Features.")
            if update:                                       # owner, 23 Dec 2026: tell them clearly not to skip it
                nb = tk.Frame(body, bg=C["accent"])
                nb.pack(fill="x", pady=(0, 8 if st["compact"] else 12))
                ink = C["bg"]
                tk.Label(nb, text=SR.UPDATE_HEAD, bg=C["accent"], fg=ink, font=("Segoe UI", 12 if st["short"] else 17, "bold"),
                         anchor="w").pack(fill="x", padx=16, pady=(2 if st["short"] else 10, 0))
                tk.Label(nb, text=SR.UPDATE_LINE, bg=C["accent"], fg=ink, font=("Segoe UI", 9 if st["short"] else 12),
                         anchor="w").pack(fill="x", padx=16, pady=(0, 2) if st["short"] else (2, 10))
            # 3.4.0 owner: the league, on this page: every league the trade site lists, the current one picked
            lg = tk.Frame(body, bg=P2)
            lg.pack(fill="x", pady=(0, 8 if st["compact"] else 12))
            # Owner, 23 Dec 2026: "League picker should be more visible, it blends in": its own box, in the accent color
            lb = tk.Frame(lg, bg=C["panel"], highlightthickness=2, highlightbackground=C["accent"])
            lb.pack(side="left")
            pad = 1 if st["short"] else 6 if st["compact"] else 10
            tk.Label(lb, text="League", bg=C["panel"], fg=C["accent"], font=("Segoe UI", 12 if st["short"] else 15, "bold")).pack(
                side="left", padx=(16, 12), pady=pad)
            w.setup_league = self.league_combo(lb, width=30)
            w.setup_league.configure(font=("Segoe UI", 10 if st["short"] else 13, "bold"))
            w.setup_league.pack(side="left", pady=pad)
            tk.Label(lb, text="Prices come from this league.", bg=C["panel"], fg=C["text"], font=("Segoe UI", 10)).pack(
                side="left", padx=(12, 16))
            old_v = st["feats"]
            count_l = count_label(lg if st["compact"] else None)
            shown = self.pages_sections(body, P2, live=False, skip=("tracker",), prefix="setup:",
                                        flat=st["compact"], cols=4 if cw >= 800 else 3, width=cw - 24,
                                        lines=SR.page_line, pad=4 if st["compact"] else 8)
            st["feats"] = {k: v for k, v in shown.items() if k in feat_keys}
            if old_v:                                        # (back from screen 2: your ticks, not the saved ones)
                for k, v in st["feats"].items():
                    v.set(old_v[k])
            live_count(count_l, st["feats"], "pages")
            back.pack_forget()
            nxt.config(text="Next", command=lambda: go(1))

        def big(text, fn):
            """The step's one big button."""
            nxt.config(text=text, command=fn)

        def theme_picked(tid):
            """The theme goes on live; then this step is built again in its colors."""
            self.pick_theme(tid, wait=True)

            def when_on(tries=0):
                try:
                    if not w.winfo_exists():
                        return
                    if getattr(self, "_theme_job", None) is not None or getattr(self, "_theme_busy", False):
                        if tries < 100:
                            w.after(200, lambda: when_on(tries + 1))
                        return
                    w.config(bg=C["accent"])
                    if st["step"] == 1:
                        go(1)
                except tk.TclError:
                    buglog.caught()
            w.after(300, when_on)

        def theme_screen():
            """Owner, 23 Dec 2026: the app's theme, picked by picture."""
            clear()
            head(2, total(), "Pick a theme", "It changes the whole app.", "")
            from . import setup_look as SL, themes as _th
            w.setup_theme = SL.ThemeStep(body, _th.pick_id(SETTINGS.get("theme")),
                                         theme_picked, lambda: st["shape"].get(), cw - 8, st["short"])
            w.setup_theme.pack(fill="x")
            back.pack(side="right", padx=(0, 8), after=nxt)
            back.config(command=lambda: go(0))
            big("Use this theme", lambda: go(2))

        def look_screen():
            """Owner, 23 Dec 2026: the Overlay's layout and style, picked by picture."""
            clear()
            head(4, total(), "Pick your Overlay", "The Overlay is the app's window on top of the game.", "")
            from . import setup_look as SL
            w.setup_look = SL.LookStep(body, st["layout"], st["style"], lambda l, s: st.update(layout=l, style=s),
                                       lambda host, k, width, lay: self.ov_preview(host, k, width, layout=lay), cw - 8,
                                       st["short"])
            w.setup_look.pack(fill="both", expand=True)
            back.pack(side="right", padx=(0, 8), after=nxt)
            back.config(command=lambda: go(2))
            big("Use this Overlay", lambda: go(4))

        def overlay_screen():
            clear()
            head(3, total(), "Do you want the Overlay?",
                 "On the Overlay: a session timer, Notes, Calc, Regex and helpers that warn you in maps.",
                 "Off: the Overlay is hidden. Change it any time: Settings › General › "
                 "Features › Overlay. Its look: Quick settings on the Overlay.")
            for val, name, what in (("yes", "Yes", "Use the Overlay. Pick its look next."),
                                    ("no", "No", "No Overlay.")):
                r = tk.Frame(body, bg=P2)
                r.pack(fill="x", pady=(0, gap()))
                ttk.Radiobutton(r, text=name, value=val, variable=st["overlay"], style="Card.TRadiobutton",
                                command=paint_overlay).pack(anchor="w")
                tk.Label(r, text=what, bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w").pack(
                    fill="x", padx=(24, 0))
            st["log_line"] = log_l = tk.Label(body, text=GAME_LOG_LINE, bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w",
                     justify="left", wraplength=cw - 40)
            log_l.pack(fill="x", pady=(gap(), 0))
            back.pack(side="right", padx=(0, 8), after=nxt)
            back.config(command=lambda: go(1))
            paint_overlay()

        def paint_overlay():
            yes = st["overlay"].get() == "yes"
            step_l.config(text=f"Step 3 of {total()}")
            nxt.config(text="Next", command=(lambda: go(3)) if yes else (lambda: go(6)))

        def helpers_screen():
            clear()
            head(5, total(), setup_title(1, 1),
                 SETUP_HELPERS_LINE,                               # owner, 8 Dec 2026: say what these are
                 "Their switches: Quick settings. Their options: Settings › Overlay. Beta helpers still have rough edges.")
            live_count(count_label(), st["helpers"], "helpers")
            cols = tk.Frame(body, bg=P2)
            cols.pack(fill="x")
            from .alerts_page import helper_blurb
            n3 = 3 if st["compact"] and len(groups) > 2 else 2
            col3 = None
            for i, (group, ks) in enumerate(groups):     # (Quick settings' groups, two a row, in
                if n3 == 3 and i >= 2:                                  # its order: In maps, Play / Trading, Misc;
                    if col3 is None:                                    # compact: the small groups one under the
                        col3 = tk.Frame(cols, bg=P2)                    # other in a third column)
                        col3.grid(row=0, column=2, sticky="nw", padx=(24, 0))
                    box = tk.Frame(col3, bg=P2)
                    box.pack(fill="x", pady=(0 if i == 2 else gap(), 0))
                else:
                    box = tk.Frame(cols, bg=P2)
                    box.grid(row=i // 2, column=i % 2, sticky="nw", padx=(0 if i % 2 == 0 else 24, 0),
                             pady=(0 if i < 2 else gap(), 0))
                tk.Label(box, text=group.upper(), bg=P2, fg=C["muted"], font=("Segoe UI", 9, "bold"),
                         anchor="w").pack(fill="x", pady=(0, 4))
                for k in ks:
                    r = tk.Frame(box, bg=P2)
                    r.pack(fill="x", pady=(0, gap()))
                    hr = tk.Frame(r, bg=P2)
                    hr.pack(anchor="w")
                    hcb = ttk.Checkbutton(hr, text=self.HELPER_NAMES[k], variable=st["helpers"][k],
                                          style="Card.TCheckbutton")
                    hcb.pack(side="left")
                    if SR.HELPER_TIPS.get(k):                      # A115: Map Boss says where to press
                        hti = tk.Label(hr, text="ⓘ", bg=P2, fg=C["muted"], font=("Segoe UI", 9),
                                       cursor="question_arrow")
                        hti.pack(side="left", padx=(4, 0))
                        Tooltip(hti, SR.HELPER_TIPS[k])
                    if k == "temple" and TM.TEMPLE_LOCKED:           # 3.4.8 owner: grayed, can't be switched on
                        st["helpers"][k].set(False)
                        hcb.state(["disabled"])
                        Tooltip(hcb, TM.OFF_TIP)
                    line = ("Beta · " if k in FEAT.BETA_HELPERS else "") + SR.helper_line(k, helper_blurb(k, self.look_key_text()))
                    if k == "temple" and TM.TEMPLE_LOCKED:           # owner, 23 Dec 2026: his words
                        line = "Currently disabled, non working."
                    tk.Label(r, text=line, bg=P2,
                             fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left", wraplength=(cw - 24 * (n3 - 1)) // n3 - 32).pack(
                        fill="x", padx=(24, 0))
            # GGG policy: the helpers that read the screen need a Read Key - a key just for that (Ctrl+Shift+R as the
            # app comes). Shown here, while one of them is ticked, with Change…; the same setting as Settings › Keybinds.
            from .alerts_page import LOOK_HELPERS
            from .look_page import look_key_problem
            from .style import KeyCapture
            lk = tk.Frame(body, bg=P2)
            lk_top = tk.Frame(lk, bg=P2)
            lk_top.pack(fill="x")
            tk.Label(lk_top, text="Read Key", bg=P2, fg=C["text"], font=("Segoe UI", 10, "bold")).pack(side="left",
                                                                                                    padx=(0, 8))
            st.setdefault("look", tk.StringVar(value=self.look_key()))
            lk_msg = tk.Label(lk, text="", bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                              wraplength=cw - 40)

            def look_said(_t=None):
                why = look_key_problem(st["look"].get(), self.look_key_others())
                st["look_bad"] = why
                lk_msg.config(text=("✖ " + why) if why else
                              ("✔ Each press reads the screen once for the helpers you ticked." if st["look"].get()
                               else "○ No Read Key: the helpers above read nothing. Pick a key the game doesn't use."),
                              fg=C["red"] if why else C["muted"])
            kc = KeyCapture(lk_top, st["look"], width=16, on_change=look_said)
            kc.pack(side="left")
            chg = ttk.Button(lk_top, text="Change…", command=kc.start)
            chg.pack(side="left", padx=(8, 0))
            Tooltip(chg, "Press the key you want for the Read Key, one the game doesn't use.")
            Tooltip(kc, "Click, then press the key. Right-click clears it. Settings › Keybinds changes it later.")
            if st["compact"]:                            # (compact: the Read Key's line beside its key)
                lk_msg.config(wraplength=max(200, cw - 400))
                lk_msg.pack(in_=lk_top, side="left", padx=(12, 0))
            else:
                lk_msg.pack(fill="x", pady=(2, 0))
            look_said()

            def look_row(*_a):
                if not lk.winfo_exists():                    # (another screen is built: this row is gone)
                    return
                need = any(st["helpers"][k].get() for k in LOOK_HELPERS if k in st["helpers"])
                if need and not lk.winfo_manager():
                    if lr.master is body:
                        lk.pack(fill="x", pady=(gap() + 4, 0), before=lr)
                    else:
                        lk.pack(fill="x", pady=(gap() + 4, 0))
                elif not need and lk.winfo_manager():
                    lk.pack_forget()
            for var, tid in getattr(w, "look_traces", []):     # (a screen built before: its row is gone)
                try:
                    var.trace_remove("write", tid)
                except tk.TclError:
                    pass
            w.look_traces = [(st["helpers"][k], st["helpers"][k].trace_add("write", look_row))
                             for k in LOOK_HELPERS if k in st["helpers"]]
            w.look_capture = kc
            lr = tk.Frame(body, bg=P2)                   # (the Read Key's row goes above this)
            lr.pack(fill="x")
            look_row()
            back.pack(side="right", padx=(0, 8), after=nxt)
            back.config(command=lambda: go(3))
            nxt.config(text="Next", command=lambda: go(5))

        def price_screen():
            """Owner, 25 Dec 2026, on listings beside the item: "let's add the selection with a visual example to the
            startup cards for people to pick from"."""
            clear()
            from .pricecheck_page import pc_key_label
            head(6, total(), "Pick your price check layout",
                 f"Hover an item in game and press {pc_key_label()}: its price shows on the Overlay.", "")
            from . import setup_look as SL
            w.setup_price = SL.PriceStep(body, st["beside"], lambda on: st.update(beside=on), cw - 8, st["short"])
            w.setup_price.pack(fill="x")
            back.pack(side="right", padx=(0, 8), after=nxt)
            back.config(command=lambda: go(4))
            big("Use this price check", lambda: go(6))

        def window_screen():
            """The last question: the Drawer (suggested for one monitor) or a Full window (two or more). Done applies
            it."""
            clear()
            k = self.drawer_key_label()
            head(total() - 1, total(), "How should the app sit with the game?",
                 "The Drawer is a panel over the side of the game that one key shows and puts away. A Full window is "
                 "a normal window.",
                 "Change it any time: Settings › General › Window. The key: Settings › Keybinds.")
            from .pages import setup_parts as SP
            SP.section_head(body, SR.WINDOW_HEAD, pady=(0, gap()))      # A115: Window and Updates, a section each
            for val, name, what in (("drawer", "Drawer — suggested for one monitor", "A panel over the side of "
                                     "the game. The game keeps the keyboard when a price check opens it."),
                                    ("full", "Full window — suggested for two or more monitors",
                                     "The app as a normal window, where you left it.")):
                r = tk.Frame(body, bg=P2)
                r.pack(fill="x", pady=(0, gap()))
                ttk.Radiobutton(r, text=name, value=val, variable=st["shape"], style="Card.TRadiobutton").pack(anchor="w")
                tk.Label(r, text=what, bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left",
                         wraplength=cw - 64).pack(fill="x", padx=(24, 0))
            tk.Label(body, text=(f"{k} · check it's free in your game's keybinds · change it in Settings › Keybinds"
                                 if k else "Set a Drawer key in Settings › Keybinds to use the Drawer."),
                     bg=P2, fg=C["muted"], font=("Segoe UI", 9), anchor="w", justify="left", wraplength=cw - 40).pack(
                fill="x", pady=(gap(), 0))
            back.pack(side="right", padx=(0, 8), after=nxt)
            back.config(command=lambda: go(5 if st["overlay"].get() == "yes" else 2))
            nxt.config(text="Next", command=lambda: go(7))

        def name_box(parent):
            """The community name on Setup's last page: shown only while Community data sharing is ticked."""
            from .privacy import NAME_RULE
            from . import board as BRD
            box = tk.Frame(parent, bg=P2)
            tk.Label(box, text="Community name (optional): shown beside your strats and leaderboard times.", bg=P2,
                     fg=C["text"], font=("Segoe UI", 9), anchor="w").pack(fill="x")
            fieldmark.nolinks(ttk.Entry(box, textvariable=st["name"], width=30)).pack(anchor="w", pady=(2, 2))
            tk.Label(box, text=NAME_RULE, bg=P2, fg=C["accent"], font=("Segoe UI", 9), anchor="w", justify="left",
                     wraplength=cw - 88).pack(fill="x")

            def paint(*_a):
                want = bool(st["share"]["share"].get()) and BRD.configured() and not BRD.signed_in()
                if want and not box.winfo_manager():
                    box.pack(fill="x", padx=(8, 0), pady=(gap(), 0))
                elif not want and box.winfo_manager():
                    box.pack_forget()
                    parent.configure(height=1)               # an emptied frame keeps its height until it is told
            tr = st["share"]["share"].trace_add("write", paint)
            box.bind("<Destroy>", lambda _e: _untrace(st["share"]["share"], tr))
            paint()
            return box

        def share_screen():
            """3.4.0 owner: the last page, the data sharing question, each switch as set now. A115 owner: one Share
            info switch sets all 5; Settings › Privacy & community › Data sharing's own 5 rows fold under it."""
            from .pages import setup_parts as SP
            from .updates import FROZEN
            clear()
            head(total(), total(), SR.SHARE_TITLE, SR.SHARE_LINE,
                 "Change it any time: Settings › Privacy & community.", intro_more=_CM_SUB)
            SP.updates_section(self, body, st["updates"], FROZEN and sys.platform == "win32", gap(), head=not st["short"])
            if not st["short"]:
                SP.section_head(body, SR.SHARE_HEAD, pady=(gap() + 12, gap()))
            parts = SP.share_step(self, body, st["share"], share_rows(), gap(), cw - 88, name_box)
            w.setup_name_box, w.setup_share = parts["name_box"], parts
            back.pack(side="right", padx=(0, 8), after=nxt)
            back.config(command=lambda: go(6))
            nxt.config(text="Done", command=done)

        screens = (features_screen, theme_screen, overlay_screen, look_screen, helpers_screen, price_screen,
                   window_screen, share_screen)

        from .setup_look import LOOK_PLACE, THEME_PLACE
        places = {features_screen: ("Pages are in", ("Settings", "Features")),
                  theme_screen: ("Themes are in", THEME_PLACE), look_screen: ("Overlay looks are in", LOOK_PLACE),
                  overlay_screen: ("The Overlay switch is in", ("Settings", "Features")),
                  helpers_screen: ("Helpers are in", LOOK_PLACE), price_screen: ("This is in", LOOK_PLACE),
                  window_screen: ("This is in", ("Settings", "General")),
                  share_screen: ("Sharing is in", ("Settings", "Privacy & community"))}

        def go(i):
            st["step"] = i
            if area is not None:
                area.canvas.yview_moveto(0)
            if st["feats"]:                              # (screen 1's ticks kept while it isn't built)
                st["feats"] = {k: values(v) for k, v in st["feats"].items()}
            screens[i]()
            if screens[i] in places:
                from .setup_look import place_strip
                what, where = places[screens[i]]
                if st["short"]:
                    place_strip(where_f, what, where, P2, small=True).pack()
                else:
                    place_strip(body, what, where, P2).pack(side="bottom", fill="x", pady=(4 if st["compact"] else 12, 0))

        def apply(feats, overlay, helpers, layout, style, shape="drawer", how="Done"):
            lv = st.get("look")
            if how == SR.X_CLOSE_HOW:                            # A115: nobody chose a Read Key, it stays
                lv = None
            if overlay and lv is not None and lv.get().strip() != self.look_key() and not st.get("look_bad"):
                self.look_key_save(lv.get())                    # (the Read Key asked on the helpers step)
            for k, v in feats.items():
                FEAT.set_page(k, bool(v))
            FEAT.set_on("overlay", bool(overlay))
            SETTINGS["features_asked"] = "done"
            save_json("settings.json", SETTINGS)
            self.features_apply()
            if not overlay:                                      # 3.4.0 owner: the Overlay is off only with every
                helpers = {k: False for k in helpers}            # helper off
            for k, v in (helpers.items() if not overlay else ()):
                if self.helper_switch_on(k):
                    try:
                        self.alerts_toggle(k, False)
                    except Exception:
                        buglog.caught()
            if overlay:
                try:
                    if any(helpers.values()) and not self.ov_enabled():
                        self.ov_enable(True)                     # (3.4.0 owner: on when any helper is on)
                except Exception:
                    buglog.caught()
                for k, v in helpers.items():                     # (only a change: turning one on starts it)
                    if bool(v) != self.helper_switch_on(k):
                        try:
                            self.alerts_toggle(k, bool(v))
                        except Exception:
                            buglog.caught()
                self.setup_look_apply(layout, style)
            if how == "Done" and not fieldmark.ok_in(w):          # owner, 9 Dec: no links in the name
                return None
            from .pcpop import beside_on
            if how == "Done" and overlay and st["beside"] != beside_on():
                self.pcpop_beside(st["beside"])
            if how == "Done":                                    # the last page's answers (Skip leaves them unasked)
                self.setup_updates_apply(SR.updates_settings(st["updates"].get()))     # A115: ON sets both, OFF neither
                self.setup_share_apply(dict({k: v.get() for k, v in st["share"].items()}, name=st["name"].get().strip()))
            elif how == SR.X_CLOSE_HOW:                          # A115 owner: X or Esc on the first Setup
                self.setup_updates_apply(SR.X_CLOSE_UPDATES)
                self.setup_share_apply(SR.x_close_share(st["share"]))
            self.setup_log(how)
            self.features_close(w, answered=True)
            self._say("Saved. Change these any time: Settings › Features and Quick settings.", 8)
            try:
                self.drawer_setup_pick(shape)              # (the last screen: the Drawer or a Full window)
            except Exception:
                buglog.caught()
            if first and how != SR.X_CLOSE_HOW:                 # A115: after X, no sharing window
                self.root.after(600, self.setup_then_ask)

        def values(v):
            return v.get() if hasattr(v, "get") else v

        def done():
            feats = {k: values(v) for k, v in (st["feats"] or {}).items()}
            apply(feats, st["overlay"].get() == "yes", {k: v.get() for k, v in st["helpers"].items()}, st["layout"],
                  st["style"], st["shape"].get())

        def defaults():
            feats = {k: FEAT.page_on(k) if k in FEAT.OPT_IN else True for k in feat_keys}     # A103: opt-in stays
            apply(feats, True,
                  {k: (k not in FEAT.OPT_IN_HELPERS or self.helper_switch_on(k)) for k in st["helpers"]},
                  self.merged_layout(), self.ov_look(), st["shape"].get(), how="Skip")
        skip.bind("<Button-1>", lambda _e: self.features_close(w) if update else defaults())

        def x_close():
            """A115 owner: the first Setup's X or Esc: Skip's pages, Overlay and helpers, a Full window, updates looked
            for but not installed, all 5 sharing switches off, and Setup done. Run setup again: X cancels."""
            if not first:
                return self.features_close(w)
            feats = {k: FEAT.page_on(k) if k in FEAT.OPT_IN else True for k in feat_keys}
            return apply(feats, True,
                         {k: (k not in FEAT.OPT_IN_HELPERS or self.helper_switch_on(k)) for k in st["helpers"]},
                         self.merged_layout(), self.ov_look(), SR.X_CLOSE_SHAPE, how=SR.X_CLOSE_HOW)
        w.setup_x = x_close

        def page_heights():
            """Each page built once, as tall as it can get (every helper ticked: the Read Key row; sharing ticked:
            the name box), -> [the window height it asks for]. The ticks are put back while the page is built."""
            out = []
            for i in range(len(screens)):
                try:
                    go(i)
                except Exception:                            # (a page that can't be built isn't measured)
                    buglog.caught()
                    continue
                keep = []
                if screens[i] is helpers_screen:
                    keep = [(v, v.get()) for v in st["helpers"].values()]
                elif screens[i] is share_screen:
                    keep = [(st["share"]["share"], st["share"]["share"].get())]
                    w.setup_share["fold"].fold_open(True)    # A115: measured with the 5 switches showing
                for v, _was in keep:
                    v.set(True)
                w.update_idletasks()
                out.append(inner.winfo_reqheight() + 2)
                st["width"] = max(st.get("width", 0), inner.winfo_reqwidth() + 2)
                for v, was in keep:
                    v.set(was)
                if screens[i] is share_screen:
                    w.setup_share["fold"].fold_open(False)
            return out

        def fit():
            """Once, before Setup shows: the window's one size - its tallest page, within the screen's work area.
            Too tall: the compact layout (two columns of features, less space under each row); still too tall:
            the pages scroll."""
            nonlocal area, body
            room = min(int(SETUP_H * ui), mon[3] - mon[1] - int(SETUP_EDGE * ui))
            st["heights"] = page_heights() or [room]
            if max(st["heights"]) > room:
                st["compact"] = True
                step_l.pack_forget()                        # (the step at the right end of the title's row)
                step_l.pack(in_=top, side="right")
                step_l.tkraise()                            # (made before that row: it was drawn under it)
                inner.config(padx=12, pady=8)
                title_l.config(font=("Segoe UI", 12, "bold"))
                intro_l.pack_configure(pady=(0, 4))
                foot.pack_configure(pady=(8, 0))
                st["heights"] = page_heights() or [room]
            if max(st["heights"]) > room:                    # (a 720p or 768p screen: smaller pictures, one footer row)
                st["short"] = room
                inner.config(pady=4)
                nxt.pack_configure(ipadx=12, ipady=0)
                foot.pack_configure(pady=(4, 0))
                st["heights"] = page_heights() or [room]
            if max(st["heights"]) > room:
                st["scroll"] = True
                from .style import ScrollArea
                body.destroy()
                area = ScrollArea(holder, P2)
                area.pack(fill="both", expand=True)
                body = area.inner
                buglog.record("debug", "Setup scrolls", f"pages {st['heights']} px, room {room} px")
            ww = min(max(W, st.get("width", 0)), mon[2] - mon[0])
            st["size"] = (ww, min(max(st["heights"]), room))
        w.setup_go, w.setup_done, w.setup_skip, w.setup_state = go, done, defaults, st
        w.setup_next, w.setup_back, w.setup_skip_link = nxt, back, skip
        fit()
        go(0)
        sw, sh = st["size"]
        w.geometry(f"{sw}x{sh}+{mon[0] + max(0, (mon[2] - mon[0] - sw) // 2)}"
                   f"+{mon[1] + max(0, (mon[3] - mon[1] - sh - int(SETUP_EDGE * ui)) // 2)}")
        w.deiconify()
        self.popup_over_app(w)
        return w

    def setup_look_apply(self, layout, style):
        """Setup's Overlay step: the layout and style picked, as Quick settings sets them. No change, no
        rebuild."""
        from .merged_page import LAYOUTS
        from .ovlight import STYLES
        new_style = style in STYLES and style != self.ov_look()
        if new_style:
            cfg = self.tracker_cfg()
            cfg["look"] = style
            cfg.pop("lt_pos", None)
        if new_style or (layout in LAYOUTS and layout != self.merged_layout()):
            try:
                self.merged_set(layout=layout)
            except Exception:
                buglog.caught()

    def setup_updates_apply(self, picks):
        """Setup's Automatic updates: writes both settings and an open Settings › General › Updates shows them."""
        SETTINGS.update(picks)
        save_json("settings.json", SETTINGS)
        for var, key in (("auto_update_var", "auto_update"), ("auto_check_var", "auto_check_updates")):
            if getattr(self, var, None) is not None:
                getattr(self, var).set(bool(SETTINGS[key]))

    def setup_share_apply(self, picks):
        """Setup's last page: each one on only when ticked, through the functions Settings' switches use, so an open
        Settings page shows the same; all count as answered, so nothing asks again. A key not in picks is left as
        it is. Leaderboard times changes only when its box was changed (no name question: Setup asks for the name)."""
        from . import usage as US
        from .community_page import share_now
        now = share_now()

        def usage(on):
            US.set_on(on)
            uv = getattr(self, "usage_var", None)
            if uv is not None and bool(uv.get()) != on:
                uv.set(on)
        def stats(on):
            from .online import usagestats_send as USS
            USS.set_on(on)
            sv = getattr(self, "ustats_var", None)
            if sv is not None and bool(sv.get()) != on:
                sv.set(on)
        steps = (("share", self.cm_set_sharing), ("usage", usage), ("stats", stats), ("errors", lambda on: self.er_set(on, say=False)),
                 ("lb", lambda on: on != now["lb"] and self.cy_lb_set(on, ask=False)))
        for key, fn in steps:                        # (one that fails leaves the others to be set)
            if key in picks:
                try:
                    fn(bool(picks[key]))
                except Exception:
                    buglog.caught()
        try:
            SETTINGS.update(dash_share_asked=True, dash_usage_asked=True)     # (the Dashboard doesn't ask again)
            if picks.get("share"):
                # This page showed the name box, so the name question is answered. The join below runs in the
                # background; the later name checks must not open a second window while it is still running.
                SETTINGS["lb_name_asked"] = True
            save_json("settings.json", SETTINGS)
            if picks.get("share") and picks.get("name"):          # r93: the name typed on Setup's last page
                name = picks["name"]
                from . import board as BRD
                self.run_bg(lambda: BRD.join(name), lambda res: self.app_toast(
                    f"You're on the board as {res[1].get('name', name)}." if res[0] else str(res[1]), "Community"))
        except Exception:
            buglog.caught()

    def setup_then_ask(self):
        """After the start-up Setup: Community data sharing, its own question (one at a time; Error reports are
        asked at a later start - er_start)."""
        try:
            from . import board as BRD
            if not BRD.configured():
                return None
            if not self.cm_asked():                      # (3.4.0: Setup's last page asks it; this is for a Skip)
                return self.cm_ask()
            if self.cm_sharing():
                return self.cm_name_ask()
        except Exception:
            buglog.caught()
        return None

    def ask_unrated_set(self, on):
        """2.131.2: Ask me about mods I haven't rated - one switch (Settings › Price checking)."""
        SETTINGS["ask_unrated"] = bool(on)
        save_json("settings.json", SETTINGS)
        v = getattr(self, "ask_unrated_var", None)
        if v is not None and bool(v.get()) != bool(on):
            v.set(bool(on))
        rec = getattr(self, "shown_rec", None)
        if rec is not None:
            try:
                self.show_detail(rec)
            except Exception:
                buglog.caught()

    def popup_over_app(self, w):
        """2.131.1 (feedback: the picker got lost behind the app): Windows itself keeps it above the app's window, and
        it's on top when the app is (Settings › Always on top) - like the app's own pages."""
        try:
            from .shell import DeskWindow
            w.shell = self.shell
            DeskWindow.own_by_app(w)
            DeskWindow.follow_on_top(w)
            w.lift()
            w.focus_force()
        except Exception:
            buglog.caught()

    def setup_log(self, how):
        """3.3.2 (a new player's app was barebones after Setup): one log line - the version, how Setup was closed and
        each feature and helper's name with on / off. Names and on / off only."""
        try:
            from .config import APP_VERSION
            feats = ", ".join(f"{g['key']} {'on' if FEAT.on(g['key']) else 'off'}" for g in FEAT.ALL)
            helpers = ", ".join(f"{k} {'on' if self.helper_switch_on(k) else 'off'}"
                                for _g, ks in self.HELPER_GROUPS for k in ks)
            buglog.record("debug", "Setup closed", f"v{APP_VERSION}, by {how}. Features: {feats}. Helpers: {helpers}.")
        except Exception:
            buglog.caught()

    def features_close(self, w, answered=False):
        if not answered:                                 # 3.3.2: Run setup again's X or Esc, nothing applied
            self.setup_log("X or Esc")
        if SETTINGS.pop("setup_again", None):            # seen once: done, skipped or closed, it stays away
            save_json("settings.json", SETTINGS)
        try:
            if w.winfo_exists():
                w.destroy()
        except tk.TclError:
            pass
        self.feat_win = None

    # ---------------------------------------------------------------- Settings › Advanced › Data folder: Change…
    def data_dir_change(self):
        from tkinter import messagebox
        d = filedialog.askdirectory(parent=self.dlg_parent(), title="Where should StashOfExile2 keep your data?")
        if not d:
            return None
        from .config import move_data
        ok, note = move_data(d)
        self._say(note, 10)
        if ok and messagebox.askyesno("Restart now?", note + "\n\nRestart now?", parent=self.dlg_parent()):
            self.restart_app()
        return ok


def _untrace(var, tr):
    try:
        var.trace_remove("write", tr)
    except Exception:
        pass
