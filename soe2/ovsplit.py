"""The Split layout (owner decision): the overlay in two small halves beside the game's orbs - the middle of the
screen stays clear. Layout (Bar | Panel | Split) and Style are separate choices: every style draws both halves in its
own frame, colors and fonts (ovframes.draw_split); ovframed.py builds the windows.

  run half    the step or the map, its values, the Session and its button
  tools half  the tools, the Name badge, the clock, Quick settings and the lock, the hide key

By default the run half sits left of the league's army bar and the tools half right of it, on the experience bar (a
half too wide for that: over the game's own panel, by the orb). Both scale with the game's height like the rest of the overlay. Each half can be dragged while unlocked; picking Split again, or Reset
position, puts them back.

Split replaces the old "flanks" style (a saved one becomes Layout Split, Style Hairline - the same box-less look:
ovlight.RETIRED_LOOKS / retire_look).
GGG ToS: the app's own windows only; nothing here reads or touches the game."""
import tkinter as tk
from tkinter import font as tkfont

from .overlaywin import CanvasText

# where the halves go, as parts of the game window's height: (from that side's edge, its bottom edge up from the
# game's bottom) - measured on the owner's 1440p screenshot: left x 288-678 / y 1158-1230, right x 1870-2255 / y
# 1143-1228. The orbs are anchored to the game's edges, so an ultrawide game keeps them by the orbs.
SPOTS = {"left": (0.200, 0.146), "right": (0.212, 0.147)}
# r238 owner: the halves left and right of the 0.5 league's army bar. It is centered on the game's bottom edge; HALF_ARMY
# is half its width and HUD_END where the game's own panels end, from the center and from each side of the game window,
# measured on the owner's 1440p screenshot (army bar x 1032-1526, panels to x 703 and from x 1857)
HALF_ARMY, HUD_END, GAP, ON_XP = 0.1715, 0.488, 0.004, 0.0153


def place(side, ww, wh, rect, top=False, widest=0):
    """A half's top-left corner on the game window rect (x, y, w, h): side "left" / "right", its size ww x wh. Beside
    the army bar, on the experience bar; a half too wide for the space there goes over the game's own panel. widest: the wider half's width, so both go the same way."""
    gx, gy, gw, gh = rect
    a, bottom = SPOTS[side]
    off = gw / 2 - (HALF_ARMY + GAP) * gh - ww               # from that side's edge of the game to the half
    if not top and off - max(0, widest - ww) >= (HUD_END - 0.004) * gh:
        a, bottom = off / gh, ON_XP
    x = gx + a * gh if side == "left" else gx + gw - a * gh - ww
    y = gy + gh * 0.012 if top else gy + gh - bottom * gh - wh
    return int(x), int(y)


class _After(CanvasText):
    """A value whose ⓘ (follow) sits right after it, cut to `width` px when set."""
    follow, gap, width, font = None, 4, None, None

    def config(self, **kw):
        if "text" in kw and self.width and self.font is not None:
            t = " ".join(str(kw["text"] or "").split())
            try:
                f = tkfont.Font(root=self.canvas, font=self.font)
                while len(t) > 2 and f.measure(t) > self.width:
                    t = t[:-2].rstrip() + "…"
            except tk.TclError:
                pass
            kw["text"] = t
        super().config(**kw)
        if self.follow is not None and "text" in kw:
            try:
                bb = self.canvas.bbox(self.item)
                x0 = self.canvas.coords(self.item)[0]
                y = self.canvas.coords(self.follow.item)[1]
                self.follow.place((bb[2] if bb and kw["text"] else x0) + self.gap, y)
            except (tk.TclError, ValueError, TypeError, IndexError):
                pass
    configure = config


class SplitOverlay:
    """Mixed into App (MergedOverlay builds the Split layout here, in any style)."""

    def split_side(self, half):
        """-> "left" / "right": where a half ("run" / "tools") goes."""
        return "left" if half == "run" else "right"

    # ---------------------------------------------------------------- the windows
    # ---------------------------------------------------------------- one half
