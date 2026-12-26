"""Light looks for the overlay (2.101.0, from the mockups - feedback: a lightweight one is badly needed).

Styles drawn with plain canvas lines and text - no Pillow artwork, nothing to re-render when the game window
changes size - each as a Panel (a card you place anywhere) and Split, in a set of colors. (Their Bar: ovbars.py.)
  hairline  no box: outlined text and one thin accent line, on one row
  micro     the smallest: the times, the rank and the switches as lettered squares
"Classic" is the stone-and-bronze look of before (hudart.py). Quick settings: Style, then
Colors ("Exile Gold" is the Bar's own colors; the others are the theme packs'; "Follow the app theme").
The same parts as Classic: the timer and its ⏸ / ▶, the map's time, where you are, its rank (click to rank), Maps,
Avg, the clock, the switches, Notes ▾ / Calc ▾ / Regex ▾ / Vendor ▾, the lock and ⚙ - each with its switch in
Settings › Overlay. The goal bar (Focus / Campaign) is drawn in the same style (ovparts.py).

(Split - two halves at the bottom - is a Layout now, in every style: ovsplit.py; the "flanks" style is gone.)
No box (hairline) needs Windows' see-through color key (-transparentcolor); on other systems they get the
color set's box. GGG ToS: looks only - windows of the app's own; nothing here touches the game."""
import sys
from tkinter import font as tkfont

from .overlaywin import CanvasText, _P

from .ovskins import FRAMED, FRAMED_NAMES, NAMES as _ORN_NAMES, ORNATE, palette as _ornate_palette

STYLES = {**FRAMED_NAMES, "classic": "Classic", "hairline": "Hairline", "micro": "Micro"}
STYLES.update(_ORN_NAMES)                                    # 2.110.0: Warbanner, Verdant, Gloom
_FM_CACHE = {}                   # 2.112.3: measuring fonts, kept (see _lt_fm)
LIGHT = ("hairline", "micro") + ORNATE + FRAMED
BOXLESS = ("hairline",)
KEY = "#010101"                    # a box-less look's see-through color (never used for anything that shows)
BADGE = "STASH OF EXILE 2"         # owner decision (GGG policy audit): the app's name on every overlay layout, in a
                                   # small badge under the clock (names.py: Name badge) - so it never reads as the game's
WARN = "#e0a352"

# id: (name, box, line, text, strong, muted, accent) - each theme pack's own surface_sunken, border, text,
# text_strong, text_muted and accent (themes/*.json); Exile Gold is the Classic Bar's (hudart.palette)
COLORS = {
    "theme": ("Follow the app theme",) + (None,) * 6,
    "exile": ("Exile Gold", "#0d0c0b", "#3a362f", "#d9cfb5", "#efe4c6", "#9a8f78", "#c4a05c"),
    "crypt": ("Gilded Crypt", "#080706", "#3a2e20", "#d9c9a6", "#f3e3be", "#8f7d5f", "#d2a24c"),
    "sunstep": ("Sunstep Temple", "#090705", "#3a3122", "#ecdfbf", "#fff6dd", "#a3926f", "#e8b53c"),
    "emberforge": ("Emberforge", "#070809", "#2d3237", "#e1e4e6", "#ffffff", "#8d959c", "#ff7b2e"),
    "ashen": ("Ashen Rite", "#060404", "#342222", "#ebdfd2", "#fff8f0", "#a08878", "#f0524a"),
    "daybreak": ("Daybreak Stalker", "#070c0a", "#26362e", "#e4e1cf", "#fffbea", "#929c88", "#ff9b54"),
    "midnight": ("Midnight Steel", "#0b111c", "#2b3d5f", "#dbe4f2", "#ffffff", "#7d8da8", "#ffa63d"),
    "hollow": ("Hollow Deep", "#040207", "#2a2238", "#e8e2ef", "#fbf8ff", "#8d82a0", "#b675ff"),
    "jade": ("Jade Circuit", "#050808", "#1f3030", "#cfe5de", "#effffa", "#6f8f86", "#3ee6b8"),
    "neon": ("Neon Chassis", "#0b0e11", "#2d343c", "#cdd6de", "#f4f8fb", "#8c98a4", "#39e58c"),
}
DEFAULT_COLORS = "exile"


def _keep_colors():
    """The color sets keep their own colors in every app theme (like the Classic looks: overlaywin)."""
    from . import themes as _th
    for c in COLORS.values():
        _th.KEEP.update(v.lower() for v in c[1:] if v and _th.is_hex(v))
    _th.KEEP.update({KEY, WARN})
    _th.KEEP.difference_update({"#000000", "#ffffff"})


_keep_colors()


# a style taken out: a saved setting falls back to this one. "flanks" (removed - it is the Split layout now): the
# same box-less look is Hairline, and its layout becomes Split (RETIRED_LAYOUT, retire_look)
# Owner, 25 Dec 2026: "Slate and Micro styles are nearly identical, remove slate, keep micro. Herald is awful, remove
# it." Herald's players get what a new install starts with
RETIRED_LOOKS = {"slate": "micro", "herald": "bloodsteel", "gilded": "bloodsteel", "flanks": "hairline",   # (styles removed)
                 "guildhall": "bloodsteel"}
RETIRED_LAYOUT = {"flanks": "split"}                             # (removed: the style's layout now)


def look_valid(v):
    """The saved overlay style, or the one that replaces a retired style, or Classic when unknown."""
    v = RETIRED_LOOKS.get(v, v)
    return v if v in STYLES else "classic"


def retire_look(cfg):
    """A saved retired style in the overlay's settings (tracker) -> its replacement, and the layout that came with
    it ("flanks" -> Layout Split, Style Hairline). -> True when something changed."""
    old = cfg.get("look")
    if old not in RETIRED_LOOKS:
        return False
    cfg["look"] = look_valid(old)
    if old in RETIRED_LAYOUT:
        cfg["layout"] = RETIRED_LAYOUT[old]
    cfg.pop("lt_pos", None)
    cfg.pop("lt_res", None)
    xy = cfg.get("fr_xy")
    for key in [k for k in xy if k.startswith(old + ":")] if isinstance(xy, dict) else ():      # (windows you dragged stay put)
        xy.setdefault(cfg["look"] + key[len(old):], xy.pop(key))
    return True


def new_install_look(cfg):
    """A new install starts with Bloodsteel as Split (r238 owner). A look or layout saved before stays."""
    if "look" not in cfg and "layout" not in cfg:
        cfg["look"], cfg["layout"] = "bloodsteel", "split"


def can_see_through():
    return sys.platform == "win32"


def palette(style, cid, boxed=False):
    """The colors, font and shape of a light look. "theme" takes the app theme's (a light theme's dark text can't
    be read over the game without a box, so the box-less styles use Exile Gold then)."""
    from .overlaywin import theme_palette
    if style in ORNATE + FRAMED:                             # 2.110.0: its own colors (Colors doesn't apply)
        return _ornate_palette(style)
    c = COLORS.get(cid) or COLORS[DEFAULT_COLORS]
    if cid == "theme":
        b = theme_palette()
        if b.get("light") and style in BOXLESS:
            c = COLORS["exile"]
        else:
            c = ("Follow the app theme", b["field"], b["line"], b["text"], b["big"], b["muted"], b.get("accent", b["head"]))
    _name, box, line, text, strong, muted, acc = c
    boxless = style in BOXLESS and can_see_through() and not boxed   # (windows - Notes, Calc… - always get a box)
    bg = KEY if boxless else box
    return dict(_P, leather=bg if boxless else line, edge=bg if boxless else "#000000", border=0 if boxless else 1,
                bg=bg, band=bg, field=bg, box=box, head=acc, accent=acc, text=text, big=strong, icon=strong, sub=text,
                muted=muted, line=line, on=acc, off=muted, warn=WARN, cell_bg=bg, cell_line=line, rim=line,
                rim_hi=line, rim_lo=line, bg_top=bg, font="Segoe UI", hfont="Segoe UI", on_icon="◆",
                off_icon="◇", halo="#000000" if boxless else None, boxless=boxless, look=style)


class LightOverlay:
    """Mixed into App (with MergedOverlay, which calls _mg_light_build when a light style is chosen)."""

    # ---------------------------------------------------------------- 2.118.0: the real bar as a preview
    def ov_preview(self, host, style, width=700, scene="#17130f", layout=None):
        """Draw the bar of `style` into `host` (a Frame) with the very code that draws it over the game - its palette,
        frame, fonts and parts, sample numbers, at `width` px (a 1440p game's XP bar, scaled) - so Settings ›
        Appearance shows what you'll get (feedback: the old mock-up previews had wrong colors and shapes). The
        Colors you picked apply, as over the game. A see-through style shows `scene` (a dark bit of game) behind it.
        Nothing in it answers clicks. The overlay over the game is left as it was. -> [canvas]"""
        for c in host.winfo_children():
            c.destroy()
        return self.fr_preview(host, style, layout or self.merged_layout(), scene, width)

    # ---------------------------------------------------------------- settings
    def ov_look(self):
        cfg = self.tracker_cfg()
        retire_look(cfg)                                     # (a retired style saved since the migration ran)
        return look_valid(cfg.get("look", "classic"))

    def ov_look_colors(self):
        """2.111.0: no Colors picker any more - every light style uses its default set (Exile Gold)."""
        return DEFAULT_COLORS

    def ov_light(self):
        return self.ov_look() in LIGHT

    def ov_palette(self):
        """2.109.0: the one look of everything over the game - the bar's Style, Colors and Layout. Notes, Calc,
        Regex favorites, Rates, the goal bar and every card take it (they used the app theme or the Classic colors
        before, so none matched)."""
        from . import hudart, themes as TH
        from .overlaywin import theme_palette, _seed
        if self.ov_light():
            P = palette(self.ov_look(), self.ov_look_colors(), boxed=True)
        else:
            base = theme_palette()
            P = hudart.palette(base) if self.merged_layout() == "xpbar" else hudart.panel_palette(base)
        _seed(TH, P)
        return P

    def ov_look_set(self, style=None, colors=None):
        """Quick settings: Style picked - the overlay is built again."""
        cfg = self.tracker_cfg()
        if style in STYLES and style != cfg.get("look"):
            cfg["look"] = style
            cfg.pop("lt_pos", None)                        # (a new shape starts fitted to the game)
        if colors in COLORS:
            cfg["look_colors"] = colors
        self.merged_set()

    # ---------------------------------------------------------------- small parts
    def _u(self, n):
        return max(1, int(round(n * getattr(self, "_hud_k", 1.0))))

    @staticmethod
    def _lt_family(P, size):
        """Legibility pass: small text (9 pt and under) is drawn in a skin's body font - its display font (Cinzel,
        Marcellus SC...) is all-caps / small-caps and blurs at that size (Hellfire's "Regex" read "Reqex")."""
        return (P.get("body") or P["font"]) if size <= 9 else P["font"]

    def _lt_fm(self, cv, P, size, bold=False, family=None):
        """A font to measure with - one per family / size / weight for the whole run (2.112.3: every chip and
        label made a new one each time the overlay was built, and Windows makes fonts slowly)."""
        key = (family or self._lt_family(P, size), self._hf(size), bool(bold))
        cache = _FM_CACHE.get(key)
        if cache is None:
            cache = _FM_CACHE[key] = tkfont.Font(root=cv.winfo_toplevel().nametowidget("."), family=key[0],
                                                 size=key[1], weight="bold" if bold else "normal")
        return cache

    def _lt_text(self, cv, P, x, y, text, size, fill, anchor="w", bold=False, key=None, cls=CanvasText, tags=()):
        fam = self._lt_family(P, size)
        f = (fam, self._hf(size), "bold") if bold else (fam, self._hf(size))
        it = cv.create_text(x, y, text=text, anchor=anchor, fill=fill, font=f, tags=("mg",) + tuple(tags))
        t = cls(cv, it, P["bg"], halo=P.get("halo"))
        if key:
            self.tk_ov_lbls[key] = t
        return t
