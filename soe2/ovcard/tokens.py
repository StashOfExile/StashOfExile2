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

NAME_FONT = "Cinzel"        # no longer used in the card: owner, 5 Dec - one font, Segoe UI, everywhere in the window
NAME_PX, NAME_PX_LONG = 17, 15
PRICE_PX, HEAD_PX, BODY_PX = 18, 12, 14         # body: Segoe UI 14 px, owner 5 Dec - the serif was hard to read
PRICE_NUM, PRICE_UNIT = "#e2c07d", "#58b4c4"
HEAD = "#c8ad78"            # section headers, uppercase
MOD = "#7aa6da"             # crafted, implicit and explicit mods
MUTED = "#a8a298"           # iLvl, Q, cheapest first, times; #8a867e -> #a8a298: owner, 5 Dec
CORRUPTED = "#d13b3b"
GOOD = "#7fc98f"             # card C: Can be modified, the owner's A100 board
TEXT = "#d6cfc2"            # plain text the spec doesn't name: the button text color
RARITY = {"Unique": "#af6025", "Rare": "#ffff77", "Magic": "#8888ff"}

ICON_PX = 44
ROW_PAD = 3                 # px above and below each mod and listing row: owner, 5 Dec, more line spacing
HEIGHT_PART = 0.8           # the window's height: 80% of the monitor's, from the first draw
BUTTON_PX = 28
PRIMARY = ("#4a2314", "#8f4a2b", "#e8d8c3")     # Search again: fill, border, text
SECONDARY = ("#18181c", "#4a4235", "#d6cfc2")   # Trade Site, Open in app
# the open listing (owner, 5 Dec): a title band, then layers a step apart, split by crisp 1 px lines
WELL_TITLE_BG = "#211f24"
WELL_BLOCK_BG = ("#1a191d", "#141417", "#1a191d")   # properties and requirements, mods, flags
WELL_RULE = "#34302a"
SANS_PX = 14                # its text: a clean sans
SANS_TEXT = "#e4ddd0"
SANS_MUTED = "#b8b2a6"
TIER = "#c8ad78"            # P1, S1: the section header gold, bold
HAIR = " "             # wide tracking: Tk has no letter spacing, so a hair space between letters


def tracked(text):
    """A section header: uppercase, in the one font."""
    return text.upper()


def sans():
    """Segoe UI on Windows; a crisp sans that Linux has everywhere."""
    import sys
    return "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
