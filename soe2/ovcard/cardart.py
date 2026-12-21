"""The Card layout's colors and dropdowns (owner, 5 Dec: the locked design system in tokens.py). The card itself
is drawn on one canvas: ovcard/canvascard.py."""
import tkinter as tk

from .. import buglog
from . import tokens as T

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
