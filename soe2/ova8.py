"""2.139.0 The overlay's Map First layout (the mockup the user picked - "I like a8 yeah, make sure it works for all
themes"), in every style, Bar and Panel:

  [● IN MAP]  📍 THIS MAP · ★ A          | SESSION ⓘ | LAST MAP'S PROFIT ⓘ    ...  tools  clock  🔒 ⚙
              Penitentiary   3:41        | 17:04:33  | +5.5 chaos

The chip says where you are with a mark and a word (In map, Paused, Hideout, Town, Campaign, Start) and pauses /
resumes the session; the map you're in leads; maps run and the average are one hover away on SESSION; the profit's hover shows
how it was worked out. Each style keeps its own frame, colors, fonts and dividers - this draws the parts.

In the campaign (the Campaign Bar, pack 4) the parts after the chip are the campaign's:

  [● CAMPAIGN]  ZONE ⓘ          | YOU ⓘ         | REWARDS ⓘ                          | ACT TIME ⓘ   ...  tools  clock
                Clearfell · lvl 2 | ✓ Lvl 4 · OK | Points 0/24 · Spirit 0/100 · Res 0/30% | 0:05:45

each worked out on hover; the Panel shows them in its card under the campaign's line (act · zone, step, what to do
now, then → where next) - the step is never shown twice.

GGG ToS: the app's own windows only; nothing here touches the game."""
import tkinter as tk

from . import buglog
from .overlaywin import CanvasText

CHIPS = {"map": ("●", "IN MAP"), "paused": ("❚❚", "PAUSED"), "hideout": ("⌂", "HIDEOUT"), "town": ("⌂", "TOWN"),
         "idle": ("▶", "START SESSION"), "zone": ("●", "CAMPAIGN"), "other": ("●", "TRACKING")}
CHIP_TIPS = {"paused": "Resume the session", "idle": "Start a session"}
BAR_VALUE = 10                         # The Bar's value text: the map's name, its timer, SESSION, LAST MAP'S PROFIT.
LONGEST_CHIP = "● TRACKING"           # (a running session's longest; START SESSION has the bar to itself)


def chip_key(session, camp=False):
    """The chip's state from the session: idle (none running), paused, campaign, or where you are."""
    if session is None or getattr(session, "ended", None) is not None:
        return "idle"
    if getattr(session, "paused_at", None):
        return "paused"
    if camp:
        return "zone"
    kind = (getattr(session, "where", None) or {}).get("kind")
    return kind if kind in ("map", "hideout", "town") else "other"


def chip_text(key):
    mark, word = CHIPS.get(key, CHIPS["other"])
    return f"{mark} {word}"


def place_texts(n, session, live, camp=False, zone_time=None):
    """-> (label, place, timer): what the map part says. In a map: THIS MAP / its name / its time; out of one: NOW /
    Hideout, Town or Between maps; the campaign: ZONE / the zone / its time."""
    if camp:
        return "ZONE", "", zone_time or ""
    kind = (getattr(session, "where", None) or {}).get("kind") if live else None
    t = n.get("map")
    t = "" if t in (None, "-") else str(t)
    if live and kind == "map":
        where = n.get("where")
        return "THIS MAP", ("" if where in (None, "-") else str(where)), t
    if not live:
        return "NOW", "Not tracking", ""
    # 2.139.1 (feedback: "TOWN" in the chip and "NOW · Town" beside it said the same twice): out of a map the chip
    # says where you are,
    # and the map part shows your last map
    last = None
    for m in reversed(getattr(session, "maps", None) or []):
        if m.get("name"):
            last = m
            break
    if last is None:
        return "LAST MAP", "None yet", ""
    from .tracker import fmt_time
    return "LAST MAP", str(last["name"]), fmt_time(last.get("time") or 0)


class _Fit(CanvasText):
    """Text cut to a width in pixels (a map's long name); the map's time (follow) sits right after it. With limit
    (an x), the name and the time after it end there whatever the time's length."""
    width, font, follow, gap, limit, full = 200, None, None, 8, None, ""

    def config(self, **kw):
        if "text" in kw:
            self.full = kw["text"]
        if "text" in kw and self.font is not None:
            from tkinter import font as tkfont
            t = " ".join(str(kw["text"] or "").split())
            try:
                f = tkfont.Font(root=self.canvas, font=self.font)
                width = self.width
                if self.limit is not None and self.follow is not None:
                    width = self.limit - self.canvas.coords(self.item)[0] - self.gap - \
                        f.measure(self.canvas.itemcget(self.follow.item, "text"))
                while len(t) > 2 and f.measure(t) > width:
                    t = t[:-2].rstrip() + "…"
            except tk.TclError:
                pass
            kw["text"] = t
        super().config(**kw)
        if self.follow is not None and "text" in kw:
            try:
                bb = self.canvas.bbox(self.item)
                x, y = self.canvas.coords(self.follow.item)
                nx = (bb[2] if bb and kw["text"] else self.canvas.coords(self.item)[0]) + self.gap
                self.follow.canvas.move(self.follow.item, nx - x, 0)
                for h, _dx, _dy in getattr(self.follow, "halos", []):
                    self.follow.canvas.move(h, nx - x, 0)
            except (tk.TclError, ValueError, TypeError):
                pass
    configure = config


class _After(CanvasText):
    """The map's time after its name (_Fit.follow): a new length fits the name again."""
    lead = None

    def config(self, **kw):
        was = self.canvas.itemcget(self.item, "text") if self.lead is not None else None
        super().config(**kw)
        if self.lead is not None and "text" in kw and len(str(kw["text"] or "")) != len(was or ""):
            self.lead.config(text=self.lead.full)
    configure = config


class OverlayA8:
    """Mixed into App."""

    # ---------------------------------------------------------------- what it says (tracker_overlay_draw)
    def a8_texts(self, n, live, camp=False):
        s = getattr(self, "tk_session", None)
        zt = None
        if camp:
            try:
                from . import campaign as CP
                from .tracker import fmt_time
                z = CP.zone_time()
                zt = fmt_time(z) if z is not None else ""
            except Exception:
                buglog.caught()
        label, place, timer = place_texts(n, s, live, camp, zt)
        if camp:
            try:
                from . import campaign as CP
                # UI overhaul (feedback: the campaign step was shown twice): the step is on the campaign line above
                # the bar - this part says where you are
                place = CP.char().get("zone") or "Campaign"
            except Exception:
                place = "Campaign"
        rank = ""
        try:
            rank = self.rank_text(n.get("where") if live and getattr(self, "_mr_in", None) else None) or ""
        except Exception:
            buglog.caught()
        if rank and label == "THIS MAP":
            label = f"THIS MAP · {rank}"
        if not camp:                                        # 3.4.6 owner, 1 Dec: Map name and Map timer, one switch each
            ln = self.ov_lines()
            place = place if ln.get("where", True) else ""
            timer = timer if ln.get("map", True) else ""
        out = {"a8_chip": chip_text(chip_key(s, camp)), "a8_label": label, "a8_place": place, "a8_timer": timer}
        if camp:                                            # the campaign card's parts
            try:
                out.update(c_zone=self.camp_zone_text(), c_you=self.camp_you_text(), c_got=self.camp_got_text(),
                           c_act=self.camp_act_text(), c_lvl=self.camp_zone_text().rpartition(" · ")[2].capitalize())
            except Exception:
                buglog.caught()
        return out

    def a8_session_tip(self):
        """SESSION's hover: maps run and the average - each as its switch (Overlay options' Maps / Average) says."""
        n = self.tracker_numbers() or {}
        ln = self.ov_lines()
        maps, avg = n.get("maps", "0"), n.get("avg", "-")
        parts = []
        if ln.get("maps", True):
            parts.append(f"{maps} maps this session")
        if ln.get("avg", True) and avg not in (None, "-", ""):
            parts.append(f"{avg} on average")
        return ", ".join(parts) or "This session's time"

    def a8_chip_tip(self):
        return CHIP_TIPS.get(chip_key(getattr(self, "tk_session", None)), "Pause the session")

    # ---------------------------------------------------------------- the parts
    def _a8_label(self, cv, P, x, y, text, key=None, anchor="w"):
        """A part's small label (SESSION ⓘ ...) above its value."""
        return self._lt_text(cv, P, x, y, text, 8, P["muted"], anchor=anchor, bold=True, key=key)

    # ---------------------------------------------------------------- the Campaign Bar
