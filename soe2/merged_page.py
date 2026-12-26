"""One overlay (2.55.0, from the mockups): the Session timer, the Mechanic Helper and Notes in ONE window
over the game. 2.67.0: two looks, both the game's own - the Panel (a card like the game's vendor windows: header
plate, stats in a grid, the switches) and the Bar (on the XP bar, in the HUD's own frame). 2.67.0: the four
switches are in both whenever the timer shows. Notes opens as its own window from Notes ▾.

Which parts show: the timer while a session runs (2.70.1: each part - the timer, each number, where you are, the clock,
Notes, the switches - has its switch in Quick settings), the switches while their switch is on. One window holds whatever is on; when nothing is, it's gone. ToS: it only shows
things - the same reading as the separate windows."""
import tkinter as tk
from tkinter import ttk

from . import buglog
from .config import SETTINGS, save_json
from .overlaywin import CanvasText, OverlayWindow, pal

# 2.66.0: one look (the app's theme); the layout says the shape - Minimal moved here from the old Style list
# 2.67.0 (feedback: drop all the other options): the Panel in the game's vendor-window style (the
# Treasurer's ledger) and the Bar on the XP bar. Strip, Minimal and beside-the-orbs are gone (-> Panel).
# owner decision: Split - two halves beside the orbs (ovsplit.py) - is a Layout, in every style (it was the "flanks"
# style). Layout and Style are separate choices.
LAYOUTS = {"xpbar": "Bar", "panel": "Panel", "split": "Split"}     # 2.74.0: "Bar"
TOOL_GAP = 8                     # 3.4.0 owner (room for SESSION on the Bar): the space after each tool (was 12)

# Where the game's bottom bar leaves room, as parts of the game window's height (PoE2 at 16:9, UI scale 100 %;
# the orbs' panels are anchored to the left and right edges, the XP bar runs between them). (x0, x1, bottom, h)
#   x0 / x1 >= 0: from the left edge, < 0: from the right edge; bottom: up from the bottom edge.
# 2.79.1: as wide as the XP bar (measured at 1440p), over it. 2.118.0: one row (no switches above it) - 0.036 high
# (was 0.056 for two rows); a bar you moved keeps its bottom edge where you put it (OLD_HUD_H)
# 2.130.1 (feedback: bottom alignment sat a few px above the xp bar): measured on a 1440p
# screenshot, the XP bar's top is 22 px (0.0153) up from the bottom - the Bar's bottom edge sits on it (was 0.0205)
HUD_SPOTS = {"xpbar": [(0.531, -0.531, 0.0153, 0.040)]}     # 2.139.1: 0.046 was too tall
OLD_HUD_H = 0.056


def click_not_drag(cv, item, fn):
    """2.112.5: fn() on a click of a canvas item - not when the press became a drag (the Campaign line opened its
    route card when you dragged the line by its text)."""
    st = {}
    # (Tk can call a tag binding without its event while the overlay is rebuilt under the mouse: nothing then)
    cv.tag_bind(item, "<ButtonPress-1>", lambda e=None: e is not None and st.update(x=e.x_root, y=e.y_root), add="+")

    def release(e=None):
        if e is not None and st and abs(e.x_root - st.get("x", e.x_root)) <= 4 and abs(e.y_root - st.get("y", e.y_root)) <= 4:
            fn()
        st.clear()
    cv.tag_bind(item, "<ButtonRelease-1>", release, add="+")



def hud_k(game_h):
    """2.78.3 (feedback: detect the player's resolution and scale the overlay to fit): how much
    bigger than at 1080 px the overlay is drawn - the game window's height / 1080 (720p 0.67, 1440p 1.33, 4K 2.0)."""
    return max(0.6, min(3.0, (game_h or 1080) / 1080))


def _canvases(w):
    """Every canvas inside w (not in its own top windows)."""
    out = []
    for c in w.winfo_children():
        if isinstance(c, tk.Toplevel):
            continue
        if isinstance(c, tk.Canvas):
            out.append(c)
        out += _canvases(c)
    return out


def set_click_through(w, on, _tries=0):
    """Windows: mouse clicks pass through the window to whatever is under it (WS_EX_TRANSPARENT on a layered window).
    GGG ToS: a window style of the app's own window - nothing is sent to the game.
    2.133.1 (feedback: crashes after a theme change): no update_idletasks - it runs layout jobs until none
    are left, and a theme change that keeps a page laying itself out never let it return (12 s+, "not responding").
    A window not on screen yet has no frame: tried again in 50 ms, up to 1 s.
    The style change and the window's see-through color (a boxless Style) + opacity are set together (layered.apply) -
    changing the style alone could drop the color key."""
    import sys
    if sys.platform != "win32":
        from .overlaywin import linux_click_through          # i0560: Linux, X Shape input area
        if linux_click_through(w, on):
            return True
        if _tries < 20:
            w.after(50, lambda: w.winfo_exists() and set_click_through(w, on, _tries + 1))
        return False
    from . import layered
    try:
        got = layered.apply(w, click_through=on)
        if got is None and _tries < 20:
            w.after(50, lambda: w.winfo_exists() and set_click_through(w, on, _tries + 1))
        return True
    except Exception:
        return False



def when_laid_out(w, fn, inner=None, tries=0):
    """2.133.1: run fn once the window is laid out - shown (its width known) and, given inner, at least as big as
    it - checking once per idle round, up to 60 rounds. Never update_idletasks: that runs layout jobs until none are
    left, and a theme change that keeps a page laying itself out never let it return. The window stays responsive
    between rounds whatever the page does."""
    try:
        if not w.winfo_exists():
            return
        ok = w.winfo_width() > 1 and (inner is None or (w.winfo_reqwidth() >= inner.winfo_reqwidth() and
                                                         w.winfo_reqheight() >= inner.winfo_reqheight()))
        if ok or tries >= 60:
            fn()
        else:
            w.after_idle(lambda: when_laid_out(w, fn, inner, tries + 1))
    except tk.TclError:
        pass


class _Time(CanvasText):
    """2.69.2: the session time. "(paused)" is not part of the big number any more (it ran into Map / the next
    cell): a small muted PAUSED tag sits beside it (XP bar) or under it (Panel)."""
    tag = None          # (canvas item, "right" / "below")
    num = False         # the Panel: "not tracking" -> --:--
    dim = None          # 2.119.0 (XP bar): (normal, paused) colors - paused dims the time instead of a PAUSED tag

    def config(self, **kw):
        if "text" in kw:
            t = str(kw["text"])
            paused = "(paused)" in t
            t = t.replace("(paused)", "").rstrip()
            if self.num and "tracking" in t:
                t = "--:--"
            kw["text"] = t
            if self.dim:
                kw["fg"] = self.dim[1] if paused else self.dim[0]
            super().config(**kw)
            if self.tag:
                item, where = self.tag
                cv = self.canvas
                try:
                    cv.itemconfigure(item, text="PAUSED" if paused else "")
                    bb = cv.bbox(self.item)
                    if bb:
                        if where == "right":
                            cv.coords(item, bb[2] + 6, (bb[1] + bb[3]) // 2)
                        else:
                            cv.coords(item, bb[0], bb[3] + 1)
                except Exception:
                    buglog.caught()
            return
        super().config(**kw)
    configure = config


class MergedOverlay:
    """Mixed into App (with TrackerPage, which builds the separate windows)."""

    # ---------------------------------------------------------------- settings
    def merged_layout(self):
        v = self.tracker_cfg().get("layout", "xpbar")      # 2.74.0: the Bar by default
        return v if v in LAYOUTS else "panel"            # (2.67.0: an old Strip / Minimal is the Panel now)

    def merged_embeds_notes(self):
        """2.67.0: the note always opens as its own window, from the overlay's Notes ▾."""
        return False

    def hud_spots(self, layout=None):
        """2.65.0: the Bar windows' places -> [(x, y, w, h)]: fitted to the game window (or the main screen),
        or where you dragged them (Settings › Appearance › Fit to the game puts them back)."""
        layout = layout or self.merged_layout()
        from .alerts_page import game_rect
        r = game_rect()
        if r is None:
            r = (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        gx, gy, gw, gh = r
        self._hud_k = hud_k(gh)                            # 2.78.3: no 0.8-1.6 cap - 4K and 720p fit too
        cfg = self.tracker_cfg()
        saved = (cfg.get("hud_pos") or {}).get(layout) or []
        if saved and (cfg.get("hud_res") or {}).get(layout) != [int(gw), int(gh)]:   # 2.79.1: another resolution -
            saved = []                                                             # fitted again, bottom center
        out = []
        for i, (a, b, bot, hh) in enumerate(HUD_SPOTS[layout]):
            x0 = gx + (a * gh if a >= 0 else gw + a * gh)
            x1 = gx + (b * gh if b >= 0 else gw + b * gh)
            h = max(26, int(hh * gh))
            w = max(160, int(x1 - x0))
            x, y = int(x0), int(gy + gh - bot * gh - h)
            if self.ov_spot() == "top":                      # 2.130.0: Quick settings › Place › Top
                y = int(gy + gh * 0.012)
            if i < len(saved) and isinstance(saved[i], (list, tuple)) and len(saved[i]) == 2:
                x, y = int(saved[i][0]), int(saved[i][1])
                if not cfg.get("hud_one_row"):                # (moved while it had two rows: same bottom edge)
                    y += max(26, int(OLD_HUD_H * gh)) - h
            out.append((x, y, w, h))
        return out

    def merged_wants(self):
        oc = self.overlay.cfg
        if not self.ov_enabled():                         # 2.92.2: the master switch is off - nothing over the game
            return {"bar": False, "timer": False, "helpers": False, "notes": False}
        # 2.118.0 (feedback: the helpers' switches were screen clutter): no switches on the bar - every helper
        # is on or off in Quick settings. The bar itself (menus, clock, lock, ⚙) shows while the
        # overlay is on; "helpers" stays False for the drawing code that used to lay the switches out.
        return {"bar": True, "timer": bool(getattr(self, "mg_timer", False)), "helpers": False,
                "notes": self.merged_embeds_notes() and bool(oc.get("notes_enabled")) and bool(oc.get("notes_visible"))}

    # 2.73.0: what sits on the overlay's bar - each menu has an "on the bar" switch (Quick settings).
    # 2.118.0: menus only - the helpers' switches are gone (their old keys are left as they were, unread).
    def bar_cfg(self):
        b = self.tracker_cfg().setdefault("bar", {})
        b.setdefault("notes", True)
        b.setdefault("calc", True)                       # 2.74.0: Calc ▾ (the calculator over the game)
        b.setdefault("stopwatch", True)                  # the Stopwatch, beside Notes and Calc
        b.setdefault("vendor", True)                     # 2.77.0: Vendor ▾ in town (campaign)
        b.setdefault("regex", True)                      # 2.92.2: Regex ▾ (your favorites)
        b.setdefault("app", True)                        # drawer build: App ▸ (opens the Drawer)
        return b


    def notes_on_bar(self):
        return bool(self.overlay.cfg.get("notes_enabled")) and bool(self.bar_cfg().get("notes", True))

    def _focus_click(self, cv, ft):
        """2.73.4: a click on the focus line opens Game Plan (where its goal is set)."""
        try:
            click_not_drag(cv, ft.item, lambda: self.ov_intro_setup("focus"))
            cv.tag_bind(ft.item, "<Enter>", lambda e=None: cv.configure(cursor="hand2"))
            cv.tag_bind(ft.item, "<Leave>", lambda e=None: cv.configure(cursor=""))
        except (AttributeError, tk.TclError):
            pass

    def focus_line(self):
        """-> (text, progress 0-1 or None) for the overlay's focus line, or ("", None)."""
        from . import focus as F
        try:
            return F.line_text(self.gp_worth() if hasattr(self, "gp_worth") else None)
        except Exception:
            return "", None

    def ov_camp_mode(self):
        """2.124.0 (feedback: in campaign areas it should say Zone, no tier rank or average): the Campaign Helper is
        on and its line shows (the campaign, hideouts on the way included - Vendor ▾ is on the bar then, and the map
        numbers had no room) - the overlay shows the act line, the session and the zone's time only."""
        if getattr(self, "_ov_previewing", False):         # (Settings' preview shows a map, as its sample says)
            return False
        try:
            from . import campaign as CP
            return bool(CP.shown())                         # (Round 18: never in a hideout)
        except Exception:
            return False

    def ov_lines(self):
        """The overlay's parts that show (Options › On the overlay) - in a campaign zone without the map's rank, its
        name, Maps and Avg."""
        ln = dict(self.tracker_cfg()["lines"])
        # 3.4.6 owner, 1 Dec: Map name has its own switch (it was forced off here since 2.132.6, yet the Bar and the
        # Panel still showed the name under Map timer's switch)
        if self.ov_camp_mode():
            ln.update(rank=False, where=False, maps=False, avg=False)
        return ln

    def merged_set(self, layout=None):
        """Settings › Appearance: the style or the Layout changed - rebuild the overlay (and a dropped-down note)."""
        cfg = self.tracker_cfg()
        timer = getattr(self, "mg_timer", False)
        notes_on = bool(self.overlay.cfg.get("notes_enabled")) and bool(self.overlay.cfg.get("notes_visible"))
        self.merged_destroy()
        self.tracker_helpers_destroy()
        if self.overlay.notes is not None:
            try:
                self.overlay._store_geometry()
                self.overlay.notes.destroy()
            except tk.TclError:
                pass
            self.overlay.notes = None
        if layout in LAYOUTS:
            if layout != cfg.get("layout"):                 # (A157: the place you dragged it to stays, in fr_xy. An older
                cfg.pop("lt_pos", None)                      # build's was used, and saved there, as it was drawn)
            cfg["layout"] = layout
        self.tracker_save()
        self.mg_timer = timer
        self.merged_build()
        if notes_on and not self.merged_embeds_notes():
            self.overlay.show_notes()
        if getattr(self, "ovr_win", None) is not None:      # 2.91.0: the rates window takes the new look too
            self.ovr_build()
        try:                                                # 2.109.0: Calc and Regex favorites too
            self.calc_ov_restyle()
            self.music_restyle()                            # 2.134.0
            self.temple_pad_restyle()                       # 2.136.0
            if self.rx_ov_shown():
                self.rx_ov_show()
        except Exception:
            self.log_error("restyling the overlay's windows")
        try:
            self.ov_cards_restyle()
        except Exception:
            self.log_error("restyling the cards on the Overlay")

    def ov_cards_restyle(self):
        """2.125.5 (feedback: every tool over the game follows the overlay's style): the open cards are built again
        in the new style, where they were - the route card (its page, act and size), Vendor search, the price check
        card."""
        def spot(w):
            try:
                return w.winfo_x(), w.winfo_y()
            except (tk.TclError, AttributeError):
                return None

        def put(w, xy):
            if w is not None and xy:
                try:
                    w.geometry(f"+{xy[0]}+{xy[1]}")
                except tk.TclError:
                    pass
        w = getattr(self, "camp_win", None)
        if w is not None:
            xy, page, act = spot(w), self.camp_page, self.camp_view
            self.camp_route_close()
            put(self.camp_route_show(page=page, act_key=act), xy)
        w = getattr(self, "camp_vendor_win", None)
        if w is not None:
            xy = spot(w)
            self.camp_vendor_show()
            put(getattr(self, "camp_vendor_win", None), xy)
        w = getattr(self, "pp_win", None)
        rid = getattr(self, "pp_rid", None)
        if w is not None and rid is not None and rid in getattr(self, "records", {}):
            # 3.4.8 owner: an overlay rebuild closed and opened the card again. Same colors: the card stays and is
            # filled in place. New colors: built again, where it was.
            if self.pcpop_palette() == getattr(self, "pp_P", None):
                self.pcpop_show(self.records[rid])
            else:
                xy = spot(w)
                self.pcpop_close()
                put(self.pcpop_show(self.records[rid]), xy)

    # ---------------------------------------------------------------- the window
    def merged_destroy(self):
        lines_h = getattr(self, "_gb_h", 0)                           # (2.124.0: the lines on top - the bar is under them)
        self.fr_wins = []
        self.goalbar_destroy(keep_place=False)
        w2, self.mg_win2 = getattr(self, "mg_win2", None), None      # 2.65.0: the second Bar half
        if w2 is not None:
            try:
                w2.destroy()
            except tk.TclError:
                pass
        w, self.mg_win = getattr(self, "mg_win", None), None
        if w is None:
            MergedOverlay.merged_strays(self)
            return
        if getattr(self, "mg_notes_in", False):
            self.overlay._keep_text()
            self.overlay.notes_text = None
            self.overlay.notes_tabbar = None
        self.mg_notes_in = False
        try:
            # 3.4.0 owner (the Panel opened on the right): only a drag (on_moved) saves the Panel's place in mx / my.
            # Saving it here on every rebuild kept any place it was ever put, so its own place and Reset position
            # never came back. A dragged Panel is saved again here, where it is now.
            if w.winfo_ismapped() and w.winfo_width() > 1 and getattr(self, "mg_built_layout", None) == "panel":
                cfg = self.tracker_cfg()
                if "mx" in cfg:
                    cfg.update(mx=w.winfo_x(), my=w.winfo_y() + lines_h)
                if w.winfo_height() > 1 and getattr(self, "mg_built", {}).get("notes"):
                    cfg.update(mw=w.winfo_width(), mh=w.winfo_height())
        except tk.TclError:
            pass
        finally:                                             # B-1, 19 Dec 2026: the window goes even when its
            try:                                             # place can't be read, so no copy stays behind
                w.destroy()
            except tk.TclError:
                pass
            MergedOverlay.merged_strays(self)
        if getattr(self, "tk_overlay", None) is w:
            self.tk_overlay = None
        self.tk_ov_lbls, self.tk_ov_alerts, self.tk_ov_clock, self.tk_ov_cv = {}, {}, None, None

    def merged_strays(self):
        """B-1, 19 Dec 2026: a player saw a second overlay after Unlock and a drag, one he couldn't close. Every
        rebuild and every × clears any Session or SESSION window with the overlay's lock that the app no longer holds, so
        a copy can never outlive the one overlay. The end-of-session ask window has no lock of its own and stays."""
        from .overlaywin import _ALL
        keep = {id(getattr(self, k, None)) for k in ("mg_win", "mg_win2")}
        for w in list(_ALL):
            try:
                if (getattr(w, "_title", "") in ("Session", "SESSION") and getattr(w, "on_lock", None) is not None
                        and id(w) not in keep and w.winfo_exists()):
                    w.destroy()
            except tk.TclError:
                pass

    def merged_build(self):
        """(Re)build the one window from what's on. -> the window, or None when nothing is on. 2.74.0: then
        click-through, as the lock says."""
        w = self._merged_build()
        if w is not None:                                    # 2.124.0: the NOW / Campaign lines, on top -
            def gb():                                        # 2.133.1: once the window is laid out (after_idle), so
                if getattr(self, "mg_win", None) is not w:   # nothing forces a layout flush (a theme change froze
                    return                                   # Windows in one)
                try:
                    self.goalbar_build(settled=True)
                except Exception:
                    self.log_error("the goal bar")
            try:
                inner = next((c for c in w.body.winfo_children() if isinstance(c, tk.Canvas)), None)
            except (tk.TclError, AttributeError):
                inner = None
            when_laid_out(w, gb, inner)
        else:
            self.goal_rows = []
        self.overlay_click_through()
        return w

    def click_through_on(self):
        """Settings › Appearance › Overlay › Click-through: clicks go through the overlay's bar to the game.
        2.74.3 (feedback: a toggle not tied to being locked): its own switch, off by default."""
        return bool(self.tracker_cfg().get("click_through", False))

    def overlay_hide_capture(self):
        """Settings › Overlay › Hide all overlay information from screen captures (3.0.6: one switch for every window
        over the game; off = screenshots, recordings and streams show it all. A Read Key read sees through the
        overlay by itself - screenread.see_through - so no area hides it any more)."""
        cfg = self.tracker_cfg()
        if not cfg.get("hidecap_2891"):
            cfg["hide_capture"], cfg["hidecap_2891"] = False, True      # (2.89.1: off for everyone, once)
        return bool(cfg.get("hide_capture", False))

    def overlay_click_through(self):
        """The overlay's bar windows (not Notes or the calculator - you type in those)."""
        from .remnant_page import capture_affinity, capture_rule_all, capture_rule_install
        capture_rule_install(self.root)
        if self.overlay_hide_capture() != getattr(self, "_cap_hidden", None):
            capture_rule_all(self.root)
        on, hide = self.click_through_on(), self.overlay_hide_capture()
        for w in (getattr(self, "mg_win", None), getattr(self, "mg_win2", None), getattr(self, "gb_win", None)):
            if w is None:
                continue
            w.click_through = on
            set_click_through(w, on)
            capture_affinity(w, hide)
            self.cog_hole(w, on)
        self._cap_hidden = hide

    def cog_hole(self, w, on):
        """3.4.1 owner (Finish Line 7): with click-through on, the ⚙ still opens Quick settings - a small window of
        its own over it that takes the click (never the keyboard: no-activate). It follows the bar. Off: it goes."""
        old = getattr(w, "_cog_hole", None)
        if old is not None:
            try:
                old.destroy()
            except tk.TclError:
                pass
            w._cog_hole = None
        if not on:
            return None
        cv = next((c for c in _canvases(w) if c.find_withtag("mg_cog")), None)
        if cv is None:
            return None
        hole = tk.Toplevel(w)
        hole.overrideredirect(True)
        try:
            hole.attributes("-topmost", True)
            hole.attributes("-alpha", 0.01)          # (all but invisible: the ⚙ under it shows, the click is ours)
        except tk.TclError:
            pass
        hole.configure(cursor="hand2")
        hole.bind("<Button-1>", lambda e: self.ov_quick_toggle(e))
        hole.bind("<Button-3>", lambda e: self.ov_quick_toggle(e))
        w._cog_hole = hole

        def place(_e=None):
            try:
                b = cv.bbox("mg_cog")
                if not b:
                    return
                x, y = cv.winfo_rootx() + b[0] - 3, cv.winfo_rooty() + b[1] - 3
                hole.geometry(f"{b[2] - b[0] + 6}x{b[3] - b[1] + 6}+{x}+{y}")
                hole.lift()
            except tk.TclError:
                pass
        w.bind("<Configure>", place, add="+")
        w.after(80, place)
        try:
            from .alertcard import no_focus
            hole.after(100, lambda: no_focus(hole))
        except Exception:
            buglog.caught()
        return hole

    def overlay_capture_sync(self):
        """2.88.3: a watcher started or stopped - put the bar in / out of captures to match."""
        if self.overlay_hide_capture() != getattr(self, "_cap_hidden", None):
            self.overlay_click_through()

    def _merged_build(self):
        cfg = self.tracker_cfg()
        self.merged_destroy()
        self._ov_camp_built = self.ov_camp_mode()
        self.mg_built_layout = self.merged_layout()          # (merged_destroy: the layout this window was built for)
        want = self.merged_wants()
        self.mg_built = dict(want)
        if not any(want.values()):
            return None
        return self._fr_build(want)

    def overlay_hide_toggle(self):
        """2.59.0: F6 (Settings › Keybinds) hides the whole overlay - timer, switches, Notes - and shows it
        again, as it was. Nothing is switched off; it's only out of sight."""
        self.mg_hidden = not getattr(self, "mg_hidden", False)
        w = getattr(self, "mg_win", None)
        note = self.overlay.notes if getattr(self.overlay, "notes", None) is not None else None
        for win in (w, getattr(self, "mg_win2", None), note):
            if win is None:
                continue
            try:
                win.hide() if self.mg_hidden else win.show()
            except tk.TclError:
                pass
        if not self.mg_hidden and w is not None and self.merged_layout() == "panel":
            self._mg_on_screen(w)
        return self.mg_hidden

    def _mg_on_screen(self, w):
        """2.56.1 (feedback: a locked strip past the screen's edge couldn't be reached): always all on the screen it
        is on - moved in, and a strip wider than the screen made narrower (never under its minimum). 2.133.1: once
        the layout jobs already waiting are done (after_idle), never a forced update_idletasks."""
        when_laid_out(w, lambda: self._mg_on_screen_now(w))

    def _mg_on_screen_now(self, w):
        from .style import monitor_rect
        cfg = self.tracker_cfg()
        try:
            x, y = w.winfo_x(), w.winfo_y()
            ww, hh = max(w.winfo_width(), w.winfo_reqwidth()), max(w.winfo_height(), w.winfo_reqheight())
            l_, t, r, b = monitor_rect(self.root, x + 10, y + 10, full=True)
        except Exception:
            return
        nx, ny = max(l_, min(x, r - ww)), max(t, min(y, b - hh))
        if (nx, ny) != (x, y):
            w.geometry(f"+{nx}+{ny}")
            if "mx" in cfg:                                 # (a dragged place only: its own place is never saved)
                cfg.update(mx=nx, my=ny)
            self.tracker_save()

    def merged_close(self):
        """× on the one window: everything in it goes (the timer, the switches' bar, the note) - each comes back from
        its own place (the next session, Quick settings)."""
        cfg = self.tracker_cfg()
        cfg["overlay"] = False                     # (2.96.1: the helpers' switches stay as they are)
        self.mg_timer = False
        if self.overlay.cfg.get("notes_visible"):
            self.overlay.cfg["notes_visible"] = False
            self.overlay.save_settings()
        self.tracker_save()
        self.merged_destroy()
        self._say("Overlay closed. The numbers come back with your next session; the Mechanic Helper switches with "
                  "their switch in Quick settings.", 8)

    # ---------------------------------------------------------------- pieces
    def _mg_halo(self, P):
        return P.get("halo") if (P.get("texture") or P.get("boxless")) else None     # 2.101.0: box-less looks

    def _mg_text(self, cv, P, x, y, key, font, fill=None, anchor="w", cls=CanvasText):
        it = cv.create_text(x, y, text="", anchor=anchor, fill=fill or P["text"], font=font, tags=("mg",))
        t = cls(cv, it, P["bg"], halo=self._mg_halo(P))
        self.tk_ov_lbls[key] = t
        return t


    # ---------------------------------------------------------------- 2.92.2: the master switch
    def ov_enabled(self):
        """Overlay Enabled | Overlay Disabled (Overlay page, top). An install that already had the overlay keeps it on;
        3.4.0 owner: a new install starts enabled when any Overlay helper is on (they all are, on a new install)."""
        cfg = self.tracker_cfg()
        if "ov_on" not in cfg:
            try:
                helpers = any(self.helper_switch_on(k) for _g, ks in self.HELPER_GROUPS for k in ks)
            except Exception:
                helpers = False
            cfg["ov_on"] = not getattr(self, "_fresh_install", False) or helpers
        from . import features as FEAT
        return bool(cfg["ov_on"]) and FEAT.on("overlay")      # 2.131.0: Features › Game Overlay

    def ov_enable(self, on):
        """On: the bar, the calculator and the rates window come back as you left them - then, the first time, which
        switches go on the bar. Off: all of it goes (each helper's own setting is kept)."""
        on = bool(on)
        self.tracker_cfg()["ov_on"] = on
        self.tracker_save()
        v = getattr(self, "tk_ov_master", None)
        if v is not None and v.get() != ("on" if on else "off"):
            v.set("on" if on else "off")
        if on:
            self.merged_build()
            self.calc_ov_restore()
            self.sw_restore()
            self.ovr_restore()
            self.music_sync()
            return None
        self.calc_ov_close(remember=False)
        self.sw_close(remember=False)
        self.music_close()
        self.ovr_close()
        self.rx_ov_close()
        self.camp_vendor_close()
        try:
            if getattr(self.overlay, "notes", None) is not None and not self.overlay._embedded():
                self.overlay.hide_notes(remember=False)
        except Exception:
            buglog.caught()
        self.merged_build()
        return None

    # ---------------------------------------------------------------- 2.90.0: which switches on the bar


    def overlay_settings_go(self):
        """2.89.1 (feedback): the app comes forward on Settings › Overlay."""
        try:
            self.app_show(focus=True, why="overlay")
            self.ovh_open("Helpers")
        except Exception:
            self.log_error("opening the overlay's settings")

    # ---------------------------------------------------------------- 2.139.0 Grouped (the mockup the user picked:
    # "A. grouped looks sick"): the tools are icons - their name on hover - and an open one carries ▴
    TOOL_ICONS = {"notes": "\uE70B", "calc": "\uE8EF", "stopwatch": "\uE916", "regex": None, "rates": "\uE9D2", "vendor": "\uE7BF",
                  "linkcatch": "\uE71B", "app": None}
    TOOL_TIPS = {"notes": "Notes", "calc": "Calc", "stopwatch": "Stopwatch", "regex": "Regex favorites", "rates": "Exchange Rates",
                 "vendor": "Vendor", "linkcatch": "Link Catcher",
                 "app": "Open the Drawer"}
    TOOL_NAMES = {"notes": "Notes", "calc": "Calc", "stopwatch": "Stopwatch", "regex": "Regex", "rates": "Rates", "vendor": "Vendor",
                  "linkcatch": "Link Catcher", "app": "App ▸"}                              # (drawer build: words, not an icon font)

    def merged_tool_mark(self, what):
        """r75 owner (a click made the whole overlay flicker): a tool opened or closed - only its icon's color
        changes, in place. Falls back to drawing the bar again when the icon isn't there or shows ▾ / ▴ in words."""
        if getattr(self, "fr_wins", None):
            return self.fr_paint()
        tag = "mg_notes" if what == "notes" else "mg_" + what
        shown = {"notes": lambda: self.overlay.notes_shown(), "calc": lambda: self.calc_ov_shown(),
                 "stopwatch": lambda: self.sw_shown(),
                 "regex": lambda: self.rx_ov_shown(), "rates": lambda: self.ovr_shown(),
                 "vendor": lambda: getattr(self, "camp_vendor_win", None) is not None,
                 "linkcatch": lambda: self._lc_bar()[0](self)}.get(what, lambda: False)()
        P = pal()
        fill = P.get("accent", P["text"]) if shown else P["muted"]
        found, words = False, False

        def walk(w):
            nonlocal found, words
            for ch in w.winfo_children():
                if isinstance(ch, tk.Canvas):
                    for it in ch.find_withtag(tag):
                        if ch.type(it) != "text":
                            continue
                        if any(m in str(ch.itemcget(it, "text")) for m in ("▾", "▴")):
                            words = True
                        else:
                            ch.itemconfigure(it, fill=fill)
                            found = True
                walk(ch)
        try:
            walk(self.root)
        except tk.TclError:
            words = True
        if words or not found:
            self.merged_build()

    def mg_tool_tip(self, what):
        """A tool's name on hover. App ▸ says where it opens the app (the Drawer or the full window)."""
        tip = self.TOOL_TIPS[what]
        if what == "app" and getattr(self, "drawer_eff", lambda: "drawer")() == "full":
            tip = "Open the app in the full window"
        return tip

    def ov_tip(self, cv, tag, text, hand=True):
        """A name / line on hover over the game (an icon-only control's tooltip), in the overlay's colors. text: a
        string, or a function giving it (worked out when the mouse comes)."""
        # 3.4.1 owner (r114: the Bar's small icons showed no name): the tip shows anywhere within TIP_PAD pixels of
        # the item, not only over the glyph's own pixels - one Motion handler per canvas finds the item under the mouse
        zones = getattr(cv, "_ov_zones", None)
        if zones is None:
            zones = cv._ov_zones = {}
            cv._ov_zone_on = None
            cv.bind("<Motion>", lambda e: self._ov_zone_move(cv, e), add="+")
            cv.bind("<Leave>", lambda _e=None: self._ov_zone_off(cv), add="+")
            cv.bind("<Destroy>", lambda _e=None: self._ov_zone_off(cv), add="+")     # (redrawn under the mouse: no Leave)
        zones[tag] = (text, hand)

    TIP_PAD = 6

    def _ov_zone_move(self, cv, e):
        hit = None
        try:
            for tag, (text, hand) in cv._ov_zones.items():
                bb = cv.bbox(tag)
                if bb and bb[0] - self.TIP_PAD <= e.x <= bb[2] + self.TIP_PAD and \
                        bb[1] - self.TIP_PAD <= e.y <= bb[3] + self.TIP_PAD:
                    hit = (tag, text, hand)
                    break
        except tk.TclError:
            return
        if hit is None:
            self._ov_zone_off(cv)
            return
        if cv._ov_zone_on == hit[0]:
            return
        cv._ov_zone_on = hit[0]
        cv.configure(cursor="hand2" if hit[2] else "")
        text = hit[1]
        self.ov_tip_show(text() if callable(text) else text, e.x_root, e.y_root)
        if getattr(self, "_ov_tip_win", None) is not None:
            cv.after(400, lambda w=self._ov_tip_win: self._ov_tip_watch(cv, w))

    def _ov_zone_off(self, cv):
        if getattr(cv, "_ov_zone_on", None) is not None:
            cv._ov_zone_on = None
            try:
                cv.configure(cursor="")
            except tk.TclError:
                pass
            self.ov_tip_hide()

    def _ov_tip_watch(self, cv, w):
        """The tip goes once the mouse is off its item: a redraw under a still mouse sends no Leave."""
        if getattr(self, "_ov_tip_win", None) is not w:
            return
        try:
            tag, (px, py) = cv._ov_zone_on, cv.winfo_pointerxy()
            bb = cv.bbox(tag) if tag and cv.winfo_viewable() else None
            x, y, pad = px - cv.winfo_rootx(), py - cv.winfo_rooty(), self.TIP_PAD
            if bb and bb[0] - pad <= x <= bb[2] + pad and bb[1] - pad <= y <= bb[3] + pad:
                cv.after(400, lambda: self._ov_tip_watch(cv, w))
                return
            self._ov_zone_off(cv)
        except (tk.TclError, AttributeError):
            self.ov_tip_hide()

    def ov_tip_show(self, text, x, y):
        self.ov_tip_hide()
        if not str(text or "").strip():                      # owner, 23 Dec 2026: a step without a tip left an empty box
            return
        from .overlaywin import pal
        P = pal()
        w = self._ov_tip_win = tk.Toplevel(self.root)
        w.overrideredirect(True)
        try:
            w.attributes("-topmost", True)
        except tk.TclError:
            pass
        tk.Label(w, text=text, bg=P.get("bg", "#151311"), fg=P.get("text", "#efe6d2"), padx=8, pady=4, justify="left",
                 highlightthickness=1, highlightbackground=P.get("rim") or P.get("line", "#3a3226"),
                 font=(P.get("body") or P.get("font") or "Segoe UI", 10)).pack()
        w.update_idletasks()
        w.geometry(f"+{int(x - w.winfo_reqwidth() // 2)}+{int(y - w.winfo_reqheight() - 14)}")
        try:                                    # (over a full-screen game, like the alert card)
            from .alerts_page import force_topmost
            force_topmost(w)
        except Exception:
            buglog.caught()

    def ov_tip_hide(self, _e=None):
        w, self._ov_tip_win = getattr(self, "_ov_tip_win", None), None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass

    def bar_buttons(self):
        """2.92.2: the menus on the bar, left to right: Notes ▾, Calc ▾, Regex ▾, Rates ▾, Vendor ▾ (each only when
        it's on). 2.104.1: Rates ▾ (the exchange rates window)."""
        app = bool(self.bar_cfg().get("app", True))      # drawer build: App ▸ - one switch
        return [k for k, on in (("notes", self.notes_on_bar()), ("calc", self.calc_on_bar()),
                                ("stopwatch", self.stopwatch_on_bar()),
                                ("regex", self.regex_on_bar()), ("rates", bool(self.ovr_cfg()["on"])),
                                ("vendor", self.vendor_on_bar()), ("linkcatch", self.linkcatch_on_bar()),
                                ("app", app)) if on]

    def linkcatch_on_bar(self):
        """Link Catcher's button sits on the bar while Link Catcher is switched on."""
        from .core import linkcatch as LC
        try:
            return bool(LC.active())
        except Exception:
            buglog.caught()
            return False

    @staticmethod
    def _lc_bar():
        """-> (is_shown, toggle) of Link Catcher's box on the Overlay."""
        from .helpers import linkcatch_box as LB
        return LB.is_shown, LB.toggle

    def regex_on_bar(self):
        return bool(self.bar_cfg().get("regex", True))

    def vendor_on_bar(self):
        """2.92.2 (feedback: the Vendor switch did nothing): Vendor ▾ sits with the other menus, not on the campaign
        line. 2.96.1 (feedback): on the bar the whole campaign, in town or not, until the campaign is done."""
        from . import campaign as CP
        try:
            return bool(CP.cfg()["vendor"]) and bool(self.bar_cfg().get("vendor", True)) and CP.shown()
        except Exception:
            return False

    START_TEXT = "Start session"

    def mg_tool_table(self):
        """{tool: (name, is its window open?, what a click does)}"""
        return {
            "notes": ("Notes", self.overlay.notes_shown, self.merged_notes_drop),
            "calc": ("Calc", self.calc_ov_shown, self.calc_ov_toggle),
            "stopwatch": ("Stopwatch", lambda: self.sw_shown(), lambda: self.sw_toggle()),
            "regex": ("Regex", self.rx_ov_shown, self.rx_ov_toggle),
            "rates": ("Rates", self.ovr_shown, self.ovr_toggle),
            "vendor": ("Vendor", lambda: getattr(self, "camp_vendor_win", None) is not None, self.camp_vendor_toggle),
            "linkcatch": ("Link Catcher", lambda: self._lc_bar()[0](self), lambda: self._lc_bar()[1](self)),
            # drawer build: our process got the click, so the app may take the keyboard (focus=True)
            "app": ("App", lambda: False, lambda: self.app_show(focus=True, why="app")),
        }

    # 2.92.2 (feedback): your Regex favorites over the game, beside Notes and Calc
    def rx_ov_shown(self):
        return getattr(self, "rx_ov_win", None) is not None

    def rx_ov_toggle(self, show=None):
        show = (not self.rx_ov_shown()) if show is None else bool(show)
        if show:
            self.rx_ov_show()
        else:
            self.rx_ov_close()
        if getattr(self, "mg_win", None) is not None:
            self.merged_tool_mark("regex")               # (r75: its icon only - no flicker)
        return show

    def rx_ov_favs(self):
        out = []
        for f in getattr(self, "rx_favs", None) or []:
            try:
                s = self.rx_fav_search(f)
            except Exception:
                s = ""
            if s:
                out.append((f.get("name") or "Favorite", s))
        return out

    def rx_ov_spot(self):
        """2.127.0: where the Regex favorites window goes - where you last left it, else centered near the top."""
        c = SETTINGS.setdefault("rx_ov", {})
        if c.get("x") is not None and c.get("y") is not None:
            return int(c["x"]), int(c["y"])
        from .alerts_page import game_rect
        r = game_rect() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        return r[0] + (r[2] - self.ov_px(380)) // 2, r[1] + int(r[3] * 0.14)

    def rx_ov_show(self):
        """2.127.0 (feedback: Notes, Calc and Rates have a lock, Regex didn't): the overlay's one lock locks it too,
        and it stays where you drag it."""
        self.rx_ov_close()
        P = pal()

        def moved(x, y, _w, _h):
            SETTINGS.setdefault("rx_ov", {}).update(x=int(x), y=int(y))
            save_json("settings.json", SETTINGS)
        x, y = self.rx_ov_spot()
        w = OverlayWindow(self.root, "Regex favorites", "★", (x, y, self.ov_px(380), None), palette=P,
                          locked=bool(self.tracker_cfg().get("mlocked")), on_lock=self.overlay_lock,
                          on_close=lambda: self.rx_ov_toggle(False), on_moved=moved, follow_game=True, no_activate=True)
        body = tk.Frame(w.body, bg=P["bg"], padx=16, pady=8)
        body.pack(fill="both", expand=True)
        bg = P["bg"]
        favs = self.rx_ov_favs()
        tip = "Click one to copy it, then paste it into the stash or shop search with Ctrl+V" if favs else \
            "No favorites yet. Build a search on the Regex page, then press ☆ Add to Favorites."
        tk.Label(body, text=tip, bg=bg, fg=P["muted"], font=(P.get("body") or P["font"], self.ov_font(9)), anchor="w",
                 justify="left",
                 wraplength=self.ov_px(340)).pack(fill="x")
        self.rx_ov_btns = {}
        for name, rx in favs[:12]:
            b = ttk.Button(body, text=name, style=self.ov_btn(), command=lambda n=name, rx=rx: self.rx_ov_copy(n, rx))
            b.pack(fill="x", pady=1)
            self.rx_ov_btns[name] = b
        if len(favs) > 12:
            tk.Label(body, text=f"+{len(favs) - 12} more on the Regex page", bg=bg, fg=P["muted"],
                     font=(P.get("body") or P["font"], self.ov_font(8)), anchor="w").pack(fill="x", pady=(4, 0))
        self.rx_ov_msg = tk.Label(body, text="", bg=bg, fg=P["on"], font=(P.get("body") or P["font"], self.ov_font(9)),
                                  anchor="w")
        self.rx_ov_msg.pack(fill="x", pady=(8, 0))
        self.rx_ov_win = w
        w.show()
        return w

    def rx_ov_copy(self, name, rx):
        self.root.clipboard_clear()
        self.root.clipboard_append(rx)
        try:
            self.rx_ov_msg.config(text=f"Copied: {name}")
        except (AttributeError, tk.TclError):
            pass
        return rx

    def rx_ov_close(self):
        w, self.rx_ov_win = getattr(self, "rx_ov_win", None), None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass

    # 2.74.3 (feedback: a small pause / play toggle for the session tracker on the overlay)
    def play_glyph(self):
        s = getattr(self, "tk_session", None)
        running = s is not None and s.ended is None and s.paused_at is None
        return "⏸" if running else "▶"

    def _play_draw(self, cv, x0, y0, d, col):
        tag = f"mg_play_g{x0}_{y0}"
        cv.delete(tag)
        c, r = (x0 + d / 2, y0 + d / 2), d * 0.24
        if self.play_glyph() == "⏸":                      # two bars
            w = max(2, d * 0.13)
            for dx in (-r * 0.55, r * 0.55):
                cv.create_rectangle(c[0] + dx - w / 2, c[1] - r, c[0] + dx + w / 2, c[1] + r, fill=col, outline="",
                                    tags=("mg", "mg_play", tag))
        else:                                              # a triangle, a little right of center
            cv.create_polygon(c[0] - r * 0.7, c[1] - r, c[0] - r * 0.7, c[1] + r, c[0] + r, c[1], fill=col,
                              outline="", tags=("mg", "mg_play", tag))
        cv.itemconfigure(tag, state="disabled")            # (the button underneath takes the click)

    def tracker_play_click(self):
        s = getattr(self, "tk_session", None)
        if s is None or s.ended is not None:
            self.tracker_start()
        else:
            self.tracker_pause_toggle()
        self.play_refresh()

    def play_refresh(self):
        g = self.play_glyph()
        if g == getattr(self, "_play_last", None) and getattr(self, "_play_drawn", 0) == len(getattr(self, "_play_spots", [])):
            return
        self._play_last, live = g, []
        for cv, x0, y0, d, col in getattr(self, "_play_spots", []):
            try:
                if cv.winfo_exists():
                    self._play_draw(cv, x0, y0, d, col)
                    live.append((cv, x0, y0, d, col))
            except tk.TclError:
                pass
        self._play_spots = live
        self._play_drawn = len(live)

    def merged_notes_drop(self):
        """The note under the strip / Minimal card (opened there each time, so it drops down from it)."""
        ov = self.overlay
        if ov.notes_shown():
            ov.hide_notes()
        else:
            w = getattr(self, "mg_win2", None) or getattr(self, "mg_win", None)
            try:
                if w is not None and w.winfo_ismapped() and self.merged_layout() != "panel":   # opens above the bar
                    ov.cfg.update(notes_x=w.winfo_x() + max(0, w.winfo_width() - int(ov.cfg.get("notes_w", 300))),
                                  notes_y=max(0, w.winfo_y() - int(ov.cfg.get("notes_h", 220)) - 6))
                elif w is not None and w.winfo_ismapped():
                    ov.cfg.update(notes_x=w.winfo_x() + max(0, w.winfo_width() - int(ov.cfg.get("notes_w", 300))),
                                  notes_y=w.winfo_y() + w.winfo_height() + 4)
            except tk.TclError:
                pass
            ov.show_notes()
        if getattr(self, "mg_win", None) is not None:
            self.merged_tool_mark("notes")                   # (r75: its icon only - no flicker)

    # ---------------------------------------------------------------- 2.66.1: the Panel (the game's Treasurer window)
    # ---------------------------------------------------------------- 2.65.0: Bar (on the XP bar / beside the orbs)
    # 2.78.3: the cards over the game (map rank, campaign, feature tips) follow the game's size too
    def ov_k(self):
        from .alerts_page import game_rect
        r = game_rect() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        return hud_k(r[3])

    def ov_font(self, n):
        return max(7, round(n * self.ov_k()))

    def ov_px(self, n):
        return int(round(n * self.ov_k()))

    def ov_btn(self, style="TButton"):
        """A button style for a card over the game: its text at the game's size.
        2.125.5 (feedback: every tool that opens over the game should follow the same styling rules):
        in the overlay's style too - its colors and font, not the app's (the app's orange and blue showed on every
        card). Primary = the one picked: the style's accent edge and strong text (Quick settings' chips)."""
        from .overlaywin import pal
        from .style import mix
        P = pal()
        size = self.ov_font(10)
        kind = style.split(".")[0] if "." in style else "TButton"
        sig = "|".join(str(P.get(k)) for k in ("bg", "text", "muted", "line", "head", "accent", "cell_bg", "font", "body",
                                               "poe"))
        name = f"Ov{size}x{abs(hash(sig)) % 10 ** 6}.{style}"
        acc = P["head"] if P.get("poe") else (P.get("accent") or P["head"])
        face = P.get("cell_bg") or P["bg"]
        on = kind == "Primary"
        bg = mix(face, acc, 0.22) if on else face
        from .style import own_colors
        try:
            st = ttk.Style(self.root)
            # (the app's buttons are drawn from images in its colors - these use the plain frame in the overlay's)
            st.layout(name, [("Button.border", {"sticky": "nswe", "border": "1", "children": [
                ("Button.focus", {"sticky": "nswe", "children": [("Button.padding", {"sticky": "nswe", "children": [
                    ("Button.label", {"sticky": "nswe"})]})]})]})])
            with own_colors():                    # r189 owner: the mixed shades stay the overlay style's
                st.configure(name, font=(P.get("body") or P.get("font") or "Segoe UI", size, "bold" if on else "normal"),
                             anchor="center",
                             padding=(self.ov_px(8), self.ov_px(4)), background=bg,
                             foreground=P["text"] if on else (P["text"] if kind != "Quiet" else P["text"]),
                             bordercolor=acc if on else P["line"], lightcolor=bg, darkcolor=bg,
                             focuscolor=acc, relief="solid", borderwidth=1)
                hov = mix(bg, P["text"], 0.10)
                st.map(name, background=[("disabled", P["bg"]), ("pressed", mix(bg, acc, 0.35)), ("active", hov),
                                         ("!disabled", bg)],          # (the last: the app's own Primary orange never shows)
                       foreground=[("disabled", P["muted"]), ("!disabled", P["text"])],
                       bordercolor=[("active", acc), ("!disabled", acc if on else P["line"])],
                       lightcolor=[("active", hov), ("!disabled", bg)], darkcolor=[("active", hov), ("!disabled", bg)])
        except tk.TclError:
            return style
        return name

    def ov_combo(self, cb):
        """2.125.5: a list (combobox) on a card over the game in the overlay's style - its field and its dropdown."""
        from .overlaywin import pal
        P = pal()
        face = P.get("field") or P.get("cell_bg") or P["bg"]
        sig = "|".join(str(P.get(k)) for k in ("bg", "text", "line", "field", "cell_bg", "font", "body"))
        name = f"Ov{abs(hash(sig)) % 10 ** 6}.TCombobox"
        from .style import own_colors
        try:
            st = ttk.Style(self.root)
            with own_colors():                    # r191 owner: the field stays the overlay Style's, on every app theme
                self._ov_combo_look(cb, st, name, P, face)
        except tk.TclError:
            pass
        return cb

    def _ov_combo_look(self, cb, st, name, P, face):
        """ov_combo's colors and font; the caller holds own_colors()."""
        st.configure(name, fieldbackground=face, background=P.get("cell_bg") or face, foreground=P["text"],
                     arrowcolor=P["text"], bordercolor=P.get("cell_line") or P["line"], lightcolor=face,
                     darkcolor=face, selectbackground=face, selectforeground=P["text"])
        st.map(name, fieldbackground=[("readonly", face)], foreground=[("readonly", P["text"])],
               selectbackground=[("readonly", face)], selectforeground=[("readonly", P["text"])])
        cb.configure(style=name, font=(P.get("body") or P.get("font") or "Segoe UI", self.ov_font(10)))
        pd = cb.tk.call("ttk::combobox::PopdownWindow", str(cb))
        cb.tk.call(f"{pd}.f.l", "configure", "-background", P["bg"], "-foreground", P["text"],
                   "-selectbackground", P.get("cell_bg") or P["line"], "-selectforeground", P["head"],
                   "-font", (P.get("body") or P.get("font") or "Segoe UI", self.ov_font(10)))

    def _hf(self, n):
        """A font size for the Bar, grown with the game window (made for 1080 px high)."""
        return max(7, round(n * getattr(self, "_hud_k", 1.0)))

    def _hud_frame(self, cv, P, W, H, cap=None):
        """The game bar's plate (hudart: carved stone, bevelled bronze frame, end caps with an amber gem, a
        recessed well). -> the left / right edges of the well, where content goes."""
        from . import hudart
        img = hudart.plate(cv, W, H, P, ends=getattr(self, "_hud_ends", ("gold", "gold")), cap=cap)
        m = (cap or hudart.cap_width(H)) + 14
        if img is not None:
            cv.create_image(0, 0, image=img, anchor="nw", tags=("hudbg",))
            cv._hud_img = img
            return m, W - m
        from .themes import mix                              # (no Pillow: a plain shaded bar)
        for i in range(max(1, H)):
            cv.create_line(0, i, W, i, fill=mix(P["bg_top"], P["bg"], i / max(1, H)), tags=("hudbg",))
        cv.create_line(0, 0, W, 0, fill=P["rim"], tags=("hudbg",))
        cv.create_line(1, 1, W - 1, 1, fill=P["rim_hi"], tags=("hudbg",))
        cv.create_line(0, H - 1, W, H - 1, fill=P["rim_lo"], tags=("hudbg",))
        return 16, W - 16
