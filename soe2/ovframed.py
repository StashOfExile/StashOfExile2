"""The framed styles over the game (Bloodsteel and Ledger, and every style's Bar): their windows, what they say, and their clicks.

ovframes.py draws a page from a dict; this builds the windows for the picked Layout, fills that dict from the session,
the campaign and the map each second, and turns the page's spots into clicks and hovers - the same actions as the
other styles' Bar, Panel and Split. Ledger's Panel is two windows, Campaign and Tools: each is dragged on its own and
keeps its own place.

GGG ToS: the app's own windows only; nothing here touches the game."""
import tkinter as tk

from . import buglog
from .overlaywin import OPACITY_DEFAULT, OverlayWindow
from .ovskins import FRAMED

BUTTON = {"idle": "START SESSION", "paused": "RESUME SESSION"}
STATE = {"idle": "NOT TRACKING", "paused": "PAUSED", "hideout": "HIDEOUT", "town": "TOWN", "map": "IN MAP",
         "zone": "CAMPAIGN", "other": "TRACKING"}
GAP = 8                          # between Ledger's two windows, at 1080p
BAR_W = 774                      # the Bar at 1080p: as wide as the game's experience bar on a 16:9 screen


class FramedOverlay:
    """Mixed into App (MergedOverlay calls _fr_build when a framed style is picked)."""

    def ov_framed(self):
        """Drawn whole by ovframes: every style, in every layout."""
        return True

    # ---------------------------------------------------------------- what the page says
    def fr_tools_on(self):
        """The tools whose window is open now: drawn lit."""
        out = set()
        for k in self.bar_buttons():
            try:
                if self.mg_tool_table()[k][1]():
                    out.add(k)
            except Exception:
                buglog.caught()
        return frozenset(out)

    def fr_data(self, n):
        """What the page says now -> ovframes' dict."""
        from .ova8 import chip_key
        n = n or {}
        s = getattr(self, "tk_session", None)
        cfg, ln = self.tracker_cfg(), self.ov_lines()
        live = s is not None and getattr(s, "ended", None) is None
        camp = self.ov_camp_mode()
        key = chip_key(s, camp)
        clock = ""
        if live and cfg.get("clock", True):
            from .shell import clock_text
            clock = (str(clock_text()).splitlines() or [""])[0]
        ses = ""
        if ln.get("session", True):
            ses = str(n.get("time") or "0:00").split("  ")[0] if live else "--:--"
        d = {"state": STATE.get(key, STATE["other"]), "clock": clock, "session": ses,
             "button": BUTTON.get(key, "PAUSE SESSION"), "tools": tuple(self.bar_buttons()), "on": self.fr_tools_on(),
             "locked": bool(cfg.get("mlocked")), "hide": self.fr_hide_key(), "camp": camp, "step": "", "next": "", "at": "", "rows": ()}
        d.update(self.fr_camp_part() if camp else self.fr_map_part(n, live, ln))
        return d

    def fr_hide_key(self):
        """The key that hides and shows the Overlay, as Settings › Keybinds has it now ("": none)."""
        from .tracker_page import key_label
        return key_label(self.tracker_cfg().get("key_overlay")) or ""

    def fr_camp_part(self):
        from . import campaign as CP
        from .ovframes import row
        c = CP.line() or {}
        run = CP.char()
        you = self.camp_you_text()
        warn = "under" in you or "over" in you
        you = you.lstrip("✓! ")
        got = self.camp_got_text("short")
        num = got.replace("Points", "").replace("/", " / ").strip()
        return {"step": c.get("do") or "", "next": f"then {c['then']}" if c.get("then") else "",
                "at": c.get("step") or "",
                "rows": (row("Zone", run.get("hub") or run.get("zone") or "-"),
                         row("You", you.replace("Lvl", "Level"), "warn" if warn else "text", you, you),
                         row("Rewards", f"Points {num}" if "Points" in got else got, bar=num,
                             split=f"Pts {num}" if "Points" in got else got))}

    def fr_map_part(self, n, live, ln):
        from .ova8 import place_texts
        from .ovframes import row
        label, place, timer = place_texts(n, getattr(self, "tk_session", None), live)
        rows, nxt = [], ""
        if not live:
            return {"step": "Start a session", "rows": ()}
        if label == "THIS MAP":
            try:
                nxt = self.rank_text(n.get("where") if getattr(self, "_mr_in", None) else None) or ""
            except Exception:
                buglog.caught()
        else:
            nxt = "Last map"
        if ln.get("maps", True):
            maps = n.get("maps", "0")
            rows.append(row("Maps", maps, split=f"{maps} maps"))
        if ln.get("avg", True):
            avg = n.get("avg")
            avg = "–" if avg in (None, "-", "") else avg
            rows.append(row("Average", avg, split=f"Avg {avg}"))
        try:
            prof = self.mp_bar_text() if self.mp_on() else ""
        except Exception:
            buglog.caught()
            prof = ""
        if prof:
            rows.append(row("Profit", prof.replace("Profit", "").strip()))
        place = place if ln.get("where", True) else ""
        brief = f"Last map: {place}" if nxt == "Last map" else f"{place} · {nxt}" if nxt else ""     # (nxt: its rank)
        return {"step": place, "brief": brief if place else "", "next": nxt,
                "at": timer if ln.get("map", True) else "", "rows": tuple(rows)}

    # ---------------------------------------------------------------- the windows
    def _fr_window(self, moved):
        """A window that is only its page: no border of its own, see-through outside the frame's outline."""
        from .ovlight import KEY
        cfg = self.tracker_cfg()
        P = dict(self.mg_P, leather=KEY, edge=KEY, bg=KEY, border=0, frame2=None, corners=None,
                 band_grad=None, skin=None, boxless=True)
        w = OverlayWindow(self.root, "Session", "⏱", (0, 0, None, None), opacity=int(cfg.get("opacity", OPACITY_DEFAULT)),
                          locked=bool(cfg.get("mlocked")), min_size=(40, 16), on_close=self.merged_close,
                          on_lock=lambda on: self.overlay_lock(on), on_moved=moved, follow_game=True, no_activate=True,
                          resizable=False, titlebar=False, palette=P)
        w.withdraw()
        w.configure(highlightthickness=0)
        w.inner.pack_configure(padx=0, pady=0)
        try:
            w.attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass                                             # (Linux and Mac have no see-through color)
        cv = w.canvas_body()
        cv.configure(bg=KEY)
        if not cfg.get("mlocked"):
            w.draggable(cv)
        self._fr_clicks(w, cv)
        return w, cv

    def _fr_build(self, want):
        from . import themes as TH
        from .overlaywin import _seed
        from .ovframes import pieces
        P = self.ov_palette()
        _seed(TH, P)
        self.mg_P = P
        self.hud_spots("xpbar")                              # (sizes follow the game window's height)
        self.tk_ov_lbls, self.tk_ov_alerts, self.tk_ov_clock, self.tk_ov_cv = {}, {}, None, None
        layout = self.merged_layout()
        parts = {"xpbar": ("bar",), "split": ("run", "tools")}.get(layout) or pieces(self.ov_look())
        self.fr_wins = []
        for part in parts:
            w, cv = self._fr_window(lambda x, y, _w, _h, part=part: self.fr_moved(part, x, y))
            self.fr_wins.append((part, w, cv))
        self.mg_win = self.fr_wins[0][1]
        self.mg_win2 = self.fr_wins[1][1] if len(self.fr_wins) > 1 else None
        self.mg_notes_host = self.fr_wins[-1][1]
        self.tk_overlay = self.mg_win if want["timer"] else None
        self.tk_helpers = None
        self._fr_size = None
        self.fr_paint(self.tracker_numbers())
        self.tracker_helpers_paint()
        for _p, w, _cv in self.fr_wins:
            w.hide() if getattr(self, "mg_hidden", False) else w.show()
        return self.mg_win

    def fr_paint(self, n=None):
        """The page again, with what is true now. Only what changed is drawn."""
        from . import ovframes as F
        wins = getattr(self, "fr_wins", None)
        if not wins:
            return
        d, style = self.fr_data(n if n is not None else self.tracker_numbers()), self.ov_look()
        k = getattr(self, "_hud_k", 1.0)
        layout = self.merged_layout()
        kp = max(.77, k * (F.SPLIT if layout == "split" else F.SIZE.get(style, F.SIZE["bloodsteel"])))      # (smaller can't be read)
        for part, _w, cv in wins:
            if getattr(cv, "_fr_said", None) == d:
                continue
            cv._fr_said = d
            if part == "bar":
                room = self.hud_spots("xpbar")[0][2]         # a 16:10 screen has a shorter experience bar: drawn smaller
                p = F.draw_bar(cv, style, k if room > BAR_W * k * .99 else max(k * .74, room / BAR_W), d, P=self.fr_skin(style))
            elif part in ("run", "tools") and layout == "split":
                p = F.draw_split(cv, style, kp, part, d, P=self.fr_skin(style))
            else:
                p = F.draw_panel(cv, style, kp, d, part, P=self.fr_skin(style))
            self._fr_spots(cv, p.spots)
        size = [(int(cv.cget("width")), int(cv.cget("height"))) for _p, _w, cv in wins]
        if size != self._fr_size:                            # a longer step or another number of tools
            self._fr_size = size
            self.fr_place(size)

    def fr_skin(self, style):
        """An older style's palette for its Bar (None: Bloodsteel and Ledger have their own colors)."""
        if style in FRAMED:
            return None
        if style == "classic":
            from . import hudart
            from .overlaywin import theme_palette
            return hudart.palette(theme_palette())
        from .ovlight import palette
        return palette(style, self.ov_look_colors())

    # ---------------------------------------------------------------- where they go
    def fr_place(self, size):
        """Each window to where you dragged it, or to its layout's own place."""
        from .alerts_page import game_rect
        cfg, layout = self.tracker_cfg(), self.merged_layout()
        r = game_rect() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        got = self.fr_saved(r)
        if layout == "panel":
            gap = self._u(GAP)
            tall = sum(h for _w, h in size) + gap * (len(size) - 1)
            x, y = self.ov_panel_xy(max(w for w, _h in size), tall)
            if "mx" in cfg:
                x, y = cfg["mx"], cfg.get("my", y)
            home = {}
            for (part, _w, _cv), (_ww, hh) in zip(self.fr_wins, size):
                home[part] = (x, y)
                y += hh + gap
        elif layout == "split":
            from .ovsplit import place
            got = got or self.fr_old_kept(r, self.fr_old_split(r, size))
            home = {part: place(self.split_side(part), ww, hh, r, top=self.ov_spot() == "top", widest=max(w for w, _h in size))
                    for (part, _w, _cv), (ww, hh) in zip(self.fr_wins, size)}
        else:
            sx, sy, sw, sh = self.hud_spots("xpbar")[0]
            (ww, hh), = size
            home = {"bar": (sx + (sw - ww) // 2, sy if self.ov_spot() == "top" else sy + sh - hh)}
            got = got or self.fr_old_kept(r, self.fr_old_bar(r, sh, ww, hh))
        for i, (part, w, _cv) in enumerate(self.fr_wins):
            x, y = got.get(part) or home[part]
            if layout == "panel" and i == 0:
                x, y = home[part]
            up = getattr(self, "_gb_h", 0) if i == 0 and layout != "xpbar" else 0        # (the lines on its top)
            w.geometry(f"+{int(x)}+{int(y) - up}")

    def fr_old_kept(self, r, got):
        """A place from an older build, saved once as this layout's own, so the next style has it too."""
        if got:
            self.tracker_cfg().setdefault("fr_xy", {})[self.merged_layout()] = {
                "res": [int(r[2]), int(r[3])], **{k: [int(v) for v in xy] for k, xy in got.items()}}
            self.tracker_save()
        return got

    def fr_old_bar(self, r, was_h, ww, hh):
        """An older style's Bar you had dragged before it was drawn here: the same place, its bottom edge kept.
        (Classic's is hud_spots' own.)"""
        cfg, style = self.tracker_cfg(), self.ov_look()
        xy = ((cfg.get("lt_pos") or {}).get(style) or [None])[0]
        if (cfg.get("lt_res") or {}).get(style) != [int(r[2]), int(r[3])] or not isinstance(xy, (list, tuple)) or len(xy) != 2:
            return {}
        x = max(r[0], min(int(xy[0]), r[0] + r[2] - ww))     # (Micro's was narrower)
        return {"bar": (x, int(xy[1]) + was_h - hh)}

    def fr_old_split(self, r, size):
        """Halves you had dragged before every style was drawn here: the same places, their bottom edges kept."""
        cfg = self.tracker_cfg()
        old = cfg.get("sp_pos") or {}
        if cfg.get("sp_res") != [int(r[2]), int(r[3])]:
            return {}
        was = int(54 * getattr(self, "_hud_k", 1.0))
        return {part: (int(old[part][0]), int(old[part][1]) + was - hh) for (part, _w, _cv), (_ww, hh) in zip(self.fr_wins, size)
                if isinstance(old.get(part), (list, tuple)) and len(old[part]) == 2}

    def fr_saved(self, r):
        """{part: (x, y)} you dragged, for this layout on this game size: every style's (A157, owner)."""
        got = (self.tracker_cfg().get("fr_xy") or {}).get(self.merged_layout()) or {}
        if self.merged_layout() != "panel" and got.get("res") != [int(r[2]), int(r[3])]:
            return {}                                        # (another game size: fitted again)
        return {k: tuple(v) for k, v in got.items() if k != "res" and isinstance(v, (list, tuple)) and len(v) == 2}

    def fr_moved(self, part, x, y):
        """A window was dragged: it stays there, and so does the other one."""
        from .alerts_page import game_rect
        cfg = self.tracker_cfg()
        r = game_rect() or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        was = (cfg.get("fr_xy") or {}).get(self.merged_layout()) or {}
        got = dict(was) if was.get("res") == [int(r[2]), int(r[3])] else {"res": [int(r[2]), int(r[3])]}    # (another style's window too)
        for i, (p, w, _cv) in enumerate(self.fr_wins):
            up = getattr(self, "_gb_h", 0) if i == 0 and self.merged_layout() != "xpbar" else 0
            try:
                px, py = (x, y) if p == part else (w.winfo_x(), w.winfo_y())
            except tk.TclError:
                continue
            got[p] = [int(px), int(py) + up]
        cfg.setdefault("fr_xy", {})[self.merged_layout()] = got
        if self.merged_layout() == "panel":                  # (every style's Panel shares its first window's place)
            here = {p for p, _w, _cv in self.fr_wins}
            nx, ny = got[self.fr_wins[0][0]]
            for p in [p for p in got if p != "res" and p not in here]:       # another style's second window goes along
                if "mx" in cfg:
                    got[p] = [got[p][0] + nx - cfg["mx"], got[p][1] + ny - cfg.get("my", ny)]
                else:
                    got.pop(p)
            cfg["mx"], cfg["my"] = got[self.fr_wins[0][0]]
        self.tracker_save()

    # ---------------------------------------------------------------- clicks and hovers
    def fr_do(self, tag, w, e):
        """What a click on a spot does."""
        if tag == "mg_cog":
            return self.ov_quick_toggle(e)
        if tag == "mg_lock":
            return w._toggle_lock()
        if tag == "fr_play":
            return self.tracker_play_click()
        if tag == "fr_you":
            return self.camp_you_menu(e)
        if tag == "fr_profit":
            return self.mp_list_open()
        if tag == "fr_step":
            return self.camp_route_show() if self.ov_camp_mode() else self.maprank_click()
        if tag == "fr_hide":                                  # (no key yet: hidden, nothing would bring it back)
            return self.overlay_hide_toggle() if self.fr_hide_key() else self.hotkeys_open("tracker:key_overlay")
        if tag.startswith("mg_"):
            return self.mg_tool_table()[tag[3:]][2]()
        return None

    def fr_tip(self, tag):
        """What a spot says on hover ("": nothing). A text the page ends in "…" is said whole, first."""
        tip = self._fr_tip(tag)
        pages = [getattr(cv, "_page", None) for _p, _w, cv in self.fr_wins]
        whole = next((p.cuts[tag] for p in pages if p and tag in p.cuts), "")
        return tip if not whole or whole in tip else f"{whole}\n{tip}".strip()

    def _fr_tip(self, tag):
        if tag == "fr_step":
            d = getattr(self.fr_wins[0][2], "_fr_said", None) or {}
            if not d.get("camp"):
                return d.get("step") or ""
            from . import campaign as CP
            tip = (CP.line() or {}).get("tip") or ""
            return "\n".join(t for t in (" ".join(x for x in (d["step"], d["next"]) if x), tip) if t)
        if tag == "fr_session":
            tip = self.a8_session_tip()
            return f"{tip}\nAct time: {self.camp_act_text()}" if self.ov_camp_mode() else tip
        if tag == "fr_hide":
            key = self.fr_hide_key()
            return (f"{key} hides or shows the Overlay.\n" if key else "") + "Set the key in Settings › Keybinds."
        fixed = {"mg_cog": "Quick settings", "mg_lock": "Lock or unlock the overlay"}
        calls = {"fr_play": self.a8_chip_tip, "fr_zone": self.camp_zone_tip, "fr_you": self.camp_you_tip,
                 "fr_rewards": self.camp_got_tip}
        if tag in fixed:
            return fixed[tag]
        if tag in calls:
            return calls[tag]()
        if tag == "fr_profit":
            return "\n".join(self.mp_breakdown())
        return self.mg_tool_tip(tag[3:]) if tag.startswith("mg_") else ""

    CLICKS = ("fr_play", "fr_you", "fr_profit", "fr_step", "fr_hide")

    def _fr_spots(self, cv, spots):
        """The page's spots on its canvas: unseen boxes the tips and Quick settings' click-through hole find by tag."""
        zones = getattr(cv, "_ov_zones", None) or {}
        for tag in [t for t in zones if t not in spots]:
            cv.delete(tag)
            zones.pop(tag, None)
        for tag, box in spots.items():
            if cv.find_withtag(tag):
                cv.coords(tag, *box)
            else:
                cv.create_rectangle(*box, outline="", fill="", tags=("mg", tag))
                self.ov_tip(cv, tag, lambda t=tag: self.fr_tip(t), hand=tag.startswith("mg_") or tag in self.CLICKS)
        cv._fr_at = dict(spots)

    def _fr_clicks(self, w, cv):
        """One press and release on the canvas: the spot under it, unless the press became a drag."""
        st = {}

        def press(e=None):
            if e is not None:
                st.update(x=e.x_root, y=e.y_root)

        def release(e=None, right=False):
            if e is None or not st or abs(e.x_root - st["x"]) > 4 or abs(e.y_root - st["y"]) > 4:
                st.clear()
                return
            st.clear()
            for tag, (x0, y0, x1, y1) in (getattr(cv, "_fr_at", None) or {}).items():
                if x0 <= e.x <= x1 and y0 <= e.y <= y1 and (not right or tag == "mg_cog"):
                    self.ov_tip_hide()
                    self.fr_do(tag, w, e)
                    return
        for b in (1, 3):
            cv.bind(f"<ButtonPress-{b}>", press, add="+")
            cv.bind(f"<ButtonRelease-{b}>", lambda e=None, b=b: release(e, b == 3), add="+")

    # ---------------------------------------------------------------- Settings' and Setup's preview
    def fr_preview(self, host, style, layout, scene, width):
        """The style's own page with sample words, in host. -> its canvases"""
        from . import ovframes as F
        out = []

        def page(draw, **pack):
            cv = tk.Canvas(host, bg=scene, highlightthickness=0)
            draw(cv).behind(scene)
            cv.pack(**pack)
            out.append(cv)
        if layout == "xpbar":
            d = dict(F.SAMPLE, hide=self.fr_hide_key())
            page(lambda cv: F.draw_bar(cv, style, min(1.0, width / BAR_W), d, P=self.fr_skin(style)))
        elif layout == "split":
            k = min(1.0, (width - 16) / 608)
            for half in ("run", "tools"):
                page(lambda cv, half=half: F.draw_split(cv, style, k, half, P=self.fr_skin(style)), side=self.split_side(half), anchor="s")
        else:
            for piece in F.pieces(style):
                page(lambda cv, piece=piece: F.draw_panel(cv, style, 1.0, piece=piece, P=self.fr_skin(style)), side="left", anchor="n", padx=(0, GAP))
        return out
