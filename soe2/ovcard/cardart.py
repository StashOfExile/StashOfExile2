"""The Card layout's look (owner, 5 Dec: "go with the design style of compare.png"): square panels with cut
corners, a soft drop shadow, a bronze bevel lit from the top left, sunken wells, and a thin rule with rivets.
Pillow draws each panel's edge once per size; Tk lays the text and controls on its flat middle.

Panel(parent, kind) is a frame: put widgets in panel.body. The edge picture sits behind the body, is drawn again
only when the panel's size changes, and is cached per size, so a refill changes nothing on screen but the text.
No game art: every line here is drawn by this file."""
import tkinter as tk

from .. import buglog
from . import tokens as T

S = 2                                     # drawn at twice the size, then scaled down: smooth cut corners
SHADOW = 4                                # px of drop shadow right and below a raised panel
EDGE = 3                                  # px of bevel inside the panel's outline
K = (0, 0, 0)
BRZ, BRZ_HI, BRZ_LO = (104, 90, 66), (128, 110, 80), (52, 44, 32)
# (kind: middle color, cut corner px, raised, notch dots)
GOLD_KINDS = {"frame": (T.FRAME_LINE, T.FRAME_TICK), "well": (T.WELL_LINE, None)}   # owner, 5 Dec: the only frames
KINDS = {"frame": (T.BG_PANEL, 0, False, False), "raised": ("#1c1b1d", 5, True, True),
         "plate": ("#252326", 5, True, True), "sunken": ("#111112", 2, False, False),
         "tile": ("#222225", 6, True, False), "well": (T.BG_PANEL, 0, False, False),
         "strip": ("#2a2827", 4, True, False)}
_CACHE = {}


def _keep_tokens():
    """owner d60: the Card design's colors are never re-colored by an app theme, in ttk styles too."""
    from .. import themes as _th
    for v in vars(T).values():
        for c in (v if isinstance(v, (tuple, list)) else v.values() if isinstance(v, dict) else (v,)):
            if isinstance(c, str) and _th.is_hex(c) and c.lower() not in ("#000000", "#ffffff"):
                _th.KEEP.add(c.lower())


_keep_tokens()


def palette(P):
    """The Card layout's colors and type over the overlay style's (owner, 5 Dec: the locked design system in
    tokens.py). The other layouts keep the overlay style."""
    body = head = T.sans()                         # owner, 5 Dec: one font for the whole window
    return dict(P, bg=T.BG_PANEL, bg_base=T.BG_BASE, band=T.BG_PANEL, field=T.BG_CONTROL, box=T.BG_PANEL,
                head=T.HEAD, text=T.TEXT, sub=T.TEXT, muted=T.MUTED, line=T.CONTROL_LINE, leather=T.CONTROL_LINE,
                cell_bg=T.BG_PANEL, cell_line=T.DIVIDER, big=T.PRICE_NUM, accent=T.HEAD, font=body, body=body,
                hfont=head, look="card", divider=T.DIVIDER, mod_ink=T.MOD, unit=T.PRICE_UNIT,
                primary_bg=T.PRIMARY[0], primary_line=T.PRIMARY[1], primary_fg=T.PRIMARY[2],
                off_bg=T.SECONDARY[0], btn_line=T.SECONDARY[1], btn_fg=T.SECONDARY[2], btn_px=T.BUTTON_PX,
                corrupted=T.CORRUPTED, tier=T.TIER)


def combo_style(root):
    """A dropdown in the design system's control colors: its fill, its 1 px border, light text."""
    from tkinter import ttk
    name = "CardLook.TCombobox"
    st = ttk.Style(root)
    st.configure(name, fieldbackground=T.BG_CONTROL, background=T.BG_CONTROL, foreground=T.TEXT,
                 bordercolor=T.CONTROL_LINE, lightcolor=T.CONTROL_LINE, darkcolor=T.CONTROL_LINE,
                 arrowcolor=T.HEAD, selectbackground=T.BG_CONTROL, selectforeground=T.TEXT)
    st.map(name, fieldbackground=[("readonly", T.BG_CONTROL)], foreground=[("readonly", T.TEXT)],
           selectbackground=[("readonly", T.BG_CONTROL)], selectforeground=[("readonly", T.TEXT)],
           background=[("readonly", T.BG_CONTROL), ("active", T.BG_CONTROL)])
    return name


def combo_list(cb, font):
    """The dropdown's open list in the same colors: control fill, light text, the price gold when picked."""
    try:
        pd = cb.tk.eval(f"ttk::combobox::PopdownWindow {cb}")
        cb.tk.call(f"{pd}.f.l", "configure", "-background", T.BG_CONTROL, "-foreground", T.TEXT,
                   "-selectbackground", T.DIVIDER, "-selectforeground", T.PRICE_NUM, "-font", (font, -T.BODY_PX),
                   "-borderwidth", 0, "-highlightthickness", 0)
        cb.tk.call(f"{pd}.f", "configure", "-borderwidth", 1, "-relief", "solid")
        cb.tk.call(pd, "configure", "-background", T.CONTROL_LINE)
    except tk.TclError:
        buglog.caught()


def fill(kind):
    return KINDS[kind][0]


def _rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _chamfer(x0, y0, x1, y1, c):
    return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c),
            (x0, y0 + c)]


def picture(w, h, kind, under, mid=None):
    """The panel's edge as a PIL image w x h over the color under it: shadow, cut outline, bevel, middle."""
    from PIL import Image, ImageDraw, ImageFilter
    mid0, cut, raised, notch = KINDS[kind]
    mid = mid or mid0
    W, H = w * S, h * S
    img = Image.new("RGBA", (W, H), _rgb(under) + (255,))
    sh = SHADOW * S if raised else 0
    x0, y0, x1, y1 = 0, 0, W - 1 - sh, H - 1 - sh
    c = cut * S
    if raised:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).polygon(_chamfer(x0 + sh, y0 + sh, x1 + sh, y1 + sh, c), fill=(0, 0, 0, 190))
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(3 * S)))
    d = ImageDraw.Draw(img)
    if kind in GOLD_KINDS:                          # 1 px, square, no shadow; small sharp brackets on the frame
        line, tick = GOLD_KINDS[kind]
        d.rectangle((x0, y0, x1, y1), fill=_rgb(mid) + (255,), outline=_rgb(line), width=S)
        if tick:
            n = 7 * S
            for px, py, sx, sy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
                d.line((px, py, px + sx * n, py), fill=_rgb(tick), width=2 * S)
                d.line((px, py, px, py + sy * n), fill=_rgb(tick), width=2 * S)
        return img.resize((w, h), Image.LANCZOS)
    d.polygon(_chamfer(x0, y0, x1, y1, c), fill=_rgb(mid) + (255,), outline=K)
    pts = _chamfer(x0 + S, y0 + S, x1 - S, y1 - S, max(0, c - S // 2))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        lit = (a[1] == b[1] and a[1] < cy) or (a[0] == b[0] and a[0] < cx)
        col = (BRZ_HI if lit else BRZ_LO) if raised else (BRZ_LO if lit else BRZ)
        d.line((a, b), fill=col, width=S)
    if not raised:                                    # a sunken well: shade under its top edge
        for i in range(5 * S):
            d.line((x0 + 2 * S, y0 + 2 * S + i, x1 - 2 * S, y0 + 2 * S + i), fill=(0, 0, 0, int(120 * (1 - i / (5 * S)))))
    if notch and c:
        for px, py in ((x0 + c, y0), (x1 - c, y0), (x0 + c, y1), (x1 - c, y1)):
            d.ellipse((px - 1.5 * S, py - 1.5 * S, px + 1.5 * S, py + 1.5 * S), fill=BRZ_HI)
    return img.resize((w, h), Image.LANCZOS)


def photo(root, w, h, kind, under, mid=None):
    key = (w, h, kind, under, mid)
    ph = _CACHE.get(key)
    if ph is None:
        from PIL import ImageTk
        ph = _CACHE[key] = ImageTk.PhotoImage(picture(w, h, kind, under, mid), master=root)
        if len(_CACHE) > 400:                          # (a long session of resizes: drop the oldest)
            _CACHE.pop(next(iter(_CACHE)))
    return ph


def rule(root, w, rivets=False, under="#121214"):
    """A thin bronze rule fading at both ends; with rivets, a straight rule with small round heads."""
    key = ("rule", w, rivets, under)
    if key not in _CACHE:
        from PIL import Image, ImageDraw, ImageTk
        W = max(2, w) * S
        img = Image.new("RGBA", (W, 4 * S), _rgb(under) + (255,))
        d = ImageDraw.Draw(img)
        for x in range(W):
            a = 1.0 if rivets else min(1.0, (1 - abs(x / W * 2 - 1)) * 4)
            col = tuple(int(u + (v - u) * a) for u, v in zip(_rgb(under), (70, 62, 50)))
            d.line((x, S, x, 2 * S - 1), fill=col)
            d.point((x, 2 * S), fill=tuple(int(u * (1 - a)) for u in _rgb(under)))
        if rivets:
            for x in range(60 * S, W, 120 * S):
                d.ellipse((x - 3 * S, 0, x + 3 * S, 4 * S - 1), fill=(40, 34, 26), outline=K)
                d.ellipse((x - 1.5 * S, S // 2, x, 2 * S), fill=BRZ_HI)
        _CACHE[key] = ImageTk.PhotoImage(img.resize((max(2, w), 4)), master=root)
    return _CACHE[key]


class Panel(tk.Frame):
    """A frame with the Card layout's edge. Widgets go in .body, which has the panel's middle color."""

    def __init__(self, parent, kind="raised", pad=(8, 8), mid=None):
        under = parent["bg"]
        super().__init__(parent, bg=under, bd=0, highlightthickness=0)
        self.kind, self.under, self.mid = kind, under, mid
        mid0, cut, raised, _n = KINDS[kind]
        mid = mid or mid0
        self._bg = tk.Label(self, bg=under, bd=0, highlightthickness=0)
        self._bg.place(x=0, y=0, relwidth=1, relheight=1)
        sh = SHADOW if raised else 0
        px, py = pad
        self.body = tk.Frame(self, bg=mid, bd=0, highlightthickness=0)
        self.body.pack(fill="both", expand=True, padx=(EDGE + px, EDGE + px + sh), pady=(EDGE + py, EDGE + py + sh))
        self._size = None
        self.bind("<Configure>", self._paint, add="+")

    def _paint(self, e):
        size = (e.width, e.height)
        if size == self._size or e.width < 8 or e.height < 8:
            return
        self._size = size
        try:
            ph = photo(self, e.width, e.height, self.kind, self.under, self.mid)
            self._bg.configure(image=ph)
            self._bg.image = ph
        except Exception:                              # (no Pillow: the flat middle still reads as a panel)
            buglog.caught()
