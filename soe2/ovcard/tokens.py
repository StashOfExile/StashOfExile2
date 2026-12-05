"""The Price Check overlay's design system, locked by the owner on 5 Dec 2026 - claude/price-check-design-system.md
holds the full text. Every color and size of the Card layout comes from here; change it only with the owner."""

BG_BASE = "#0e0e11"         # the window
BG_PANEL = "#151519"        # the card inside the frame
BG_CONTROL = "#111114"      # inputs and the picture box
CONTROL_LINE = "#3a352c"
FRAME_LINE = "#6e5a38"      # the outer frame: 1 px, square
FRAME_TICK = "#9c804e"      # its corner brackets
DIVIDER = "#262529"         # every section inside: a 1 px hairline
WELL_LINE = "#5c4b30"       # an open listing's thin frame

NAME_FONT, BODY_FONT = "Cinzel", "EB Garamond"
NAME_PX, NAME_PX_LONG = 16, 15
PRICE_PX, HEAD_PX, BODY_PX = 18, 11, 13
PRICE_NUM, PRICE_UNIT = "#e2c07d", "#58b4c4"
HEAD = "#c8ad78"            # section headers, uppercase
MOD = "#7aa6da"             # crafted, implicit and explicit mods
MUTED = "#8a867e"           # iLvl, Q, cheapest first, times
CORRUPTED = "#d13b3b"
TEXT = "#d6cfc2"            # plain text the spec doesn't name: the button text color
RARITY = {"Unique": "#af6025", "Rare": "#ffff77", "Magic": "#8888ff"}

ICON_PX = 44
BUTTON_PX = 28
PRIMARY = ("#4a2314", "#8f4a2b", "#e8d8c3")     # Search again: fill, border, text
SECONDARY = ("#18181c", "#4a4235", "#d6cfc2")   # Trade Site, Open in app
HAIR = " "             # wide tracking: Tk has no letter spacing, so a hair space between letters


def tracked(text):
    return HAIR.join(text.upper())
