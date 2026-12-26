"""The older styles' Bar, Split and Panel (owner, 24 and 25 Dec 2026): Bloodsteel's layout, in each style's own frame,
letters and colors. ovframes lays every page out and draws its words; a Skin draws what is under them.

GGG ToS: looks only - nothing here touches the game."""
from .ovframes import Bloodsteel, mix, square


class Skin(Bloodsteel):
    """One older style, from its palette (ovlight.palette; Classic: hudart.palette)."""

    def __init__(self, style, P):
        self.style, self.P = style, P
        self.TEXT, self.SOFT, self.HEAD, self.LIT = P["text"], P["muted"], P.get("accent") or P["head"], P["big"]
        self.GLOW = self.HEAD                                # an open tool is the Name badge's color
        self.WARN, self.PRESS = P.get("warn") or "#e0a352", P["head"]
        self.FAM, self.BODY = P["font"], P.get("body") or P["font"]
        self.well = P.get("cell_bg") or P.get("field") or P["bg"]
        self.bare = bool(P.get("boxless"))                   # Hairline on Windows: outlined words, no box
        self.HALO = "#000000" if self.bare else None
        self.BADGE_BOX = (P["line"], "#0d0c0b" if self.bare else self.well)
        self.border = 5 if style == "classic" else 0 if self.bare else min(4, int(P.get("border") or 1))
        self.side = 14 + self.border
        self.key = (P["bg"], P["line"], P["accent"], self.bare)
        if self.bare:
            self.SOFT = "#cfc6b2"                            # the quiet words read over a bright map too

    def tone(self, r):
        return self.WARN if r["tone"] == "warn" else self.TEXT

    def plate(self, a, W, H):
        """The frame: Classic's stone and pewter, a skin's trim, or a flat box."""
        P = self.P
        if self.style == "classic":                          # (its end caps and crest are the Bar's)
            from . import hudart
            w, h = round(W * a.k), round(H * a.k)
            im = hudart.plate_image(w, h, cap=round(10 * a.k)) if W > 500 else hudart.panel_image(w, h)
            a.im.paste(im.resize(a.im.size).convert("RGBA"))
            return
        if self.bare:
            a.box(8, H - 3.5, W - 8, H, "#000000")
            a.grad(square(9, H - 2.5, W - 9, H - 1), ("#4a3d24", P["accent"], "#4a3d24"), across=True)
            return
        b = self.border
        a.box(0, 0, W, H, P["edge"])
        a.box(.75, .75, W - .75, H - .75, P["leather"])
        if P.get("frame2"):
            a.box(b, b, W - b, H - b, P["frame2"])
            b += 1
        if b == 1:                                           # (a flat box: its one line in the style's line color)
            b = 1.75
        a.box(b, b, W - b, H - b, P["bg"])
        if P.get("corners"):
            for x, sx in ((b + 1, 1), (W - b - 1, -1)):
                for y, sy in ((b + 1, 1), (H - b - 1, -1)):
                    a.box(min(x, x + 8 * sx), min(y, y + 1.5 * sy), max(x, x + 8 * sx), max(y, y + 1.5 * sy), P["corners"])
                    a.box(min(x, x + 1.5 * sx), min(y, y + 8 * sy), max(x, x + 1.5 * sx), max(y, y + 8 * sy), P["corners"])
        if self.style == "hairline":
            a.grad(square(8, H - 4, W - 8, H - 2.5), (P["bg"], P["accent"], P["bg"]), across=True)

    def panel_frame(self, a, W, H):
        """The style's own frame, with its title band over the top."""
        P, b = self.P, self.border
        if self.style == "classic":
            from . import hudart
            a.im.paste(hudart.panel_image(round(W * a.k), round(H * a.k)).resize(a.im.size).convert("RGBA"))
        else:
            self.plate(a, W, H)
        if self.bare:
            self.across(a, 16, W - 16, 38)
            return
        if P.get("band_grad"):
            b += 1 if P.get("frame2") else 0
            a.grad(square(b, b, W - b, 38), P["band_grad"])
        a.box(max(8, b), 38, W - max(8, b), 39, P.get("frame2") or P["line"])

    def across(self, a, x0, x1, y):
        if self.bare:
            a.box(x0, y - 1, x1, y + 2, "#000000")
        a.line(x0, y, x1, y, mix(self.P["line"], self.P["accent"], .45) if self.bare else self.P["line"])

    def socket(self, a, x, y, s, on):
        P = self.P
        if self.bare and not on:
            return
        a.box(x, y, x + s, y + s, P["accent"] if on else P["line"])
        a.box(x + 1, y + 1, x + s - 1, y + s - 1, mix(self.BADGE_BOX[1], P["accent"], .18) if on else self.well)

    def button(self, a, x0, y0, x1, y1):
        P = self.P
        band = P.get("band_grad") or (mix(P["line"], "#ffffff", .06), P["line"])
        a.box(x0, y0, x1, y1, P.get("corners") or P["accent"])
        a.grad(square(x0 + 1, y0 + 1, x1 - 1, y1 - 1), band)

    def tool(self, a, p, x, y, w, h, n, ic, on):
        P = self.P
        if on or self.style in ("classic", "micro"):         # those two: their tools sit in sockets
            a.box(x, y, x + w, y + h, P["accent"] if on else P["line"])
            a.box(x + 1, y + 1, x + w - 1, y + h - 1, mix(self.BADGE_BOX[1], P["accent"], .18) if on else self.well)
        a.icon(ic, x + w / 2, y + h / 2, h * .72, self.HEAD if on else self.TEXT)      # (lit: the Name badge's color)

    def rule(self, a, x, y0, y1):
        if self.bare:
            a.box(x - 1, y0, x + 2, y1, "#000000")
        a.line(x, y0, x, y1, mix(self.P["line"], self.P["accent"], .45) if self.bare else self.P["line"])
