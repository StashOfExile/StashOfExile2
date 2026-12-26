"""Setup's words and what its answers write, A115, owner's OK 21 Dec 2026. No tkinter here: features_page.py and
pages/setup_parts.py draw them."""

# Step 1: one line for each page, shown on its row. {pc_key} is the price check key's own name.
PAGE_LINES = {
    "dashboard": "See prices, your league and what's new.",
    "pricecheck": "Price the item under your mouse with {pc_key}.",
    "checks": "Price many items you queue with Ctrl+Alt+C.",
    "rates": "See what each currency is worth now.",
    "wealth": "Track your stash's worth over time.",
    "regex": "Get stash search text, ready to paste.",
    "plan": "Set league goals and a farm plan.",
    "stats": "See your time, maps and profit this league.",
    "bossledger": "Log runs and chase drops for each boss.",
    "money": "Pick a community strat, run it, see profit.",
    "leaderboards": "Compare your run times with everyone's.",
    "search": "Search the game's skills, items and mods.",
    "crafthelper": "Grade a tablet or jewel's mods S to F.",
    "maps": "Rank every map you run, S to Avoid.",
}
NO_PC_KEY = "your price check key"

# Step 3: one line for each helper. Desecration Helper keeps the line Quick settings shows.
HELPER_LINES = {
    "breach": "Warns you when your Hiveblood store fills up.",
    "ritual": "Prices the Favours window on a Read Key press.",
    "remnant": "Prices remnant rewards, explains Runeshapes and rumors.",
    "temple": "Reads your crystal count from the Temple Console.",
    "sekhemas": "Shows which rooms, boons and afflictions to pick.",
    "mapboss": "Shows the map's boss, resistances, mechanics and ranks.",
    "campaign": "Shows your route, next step and missed rewards.",
    "topup": "Warns when items you picked run low.",
    "breaks": "Reminds you to rest every 60 minutes.",
    "mapprofit": "Shows what each map earned from your inventory.",
    "whispers": "Shows a card when someone whispers to buy.",
    "linkcatch": "Shows links from chat on the Overlay.",
    "music": "Adds previous, play, pause and next buttons.",
}
HELPER_TIPS = {"mapboss": "Press the Read Key in a map, or over a map on the Atlas."}

SKIP_TIP = "Uses the defaults: most pages and helpers on, sharing off."

# Step 4
WINDOW_HEAD = "Window"
UPDATES_HEAD = "Updates"
UPDATES_NAME = "Automatic updates"
UPDATES_LINE = "Installs each new version when the app starts."
UPDATES_TIP_INSTALLS = "Downloads a new version while the app runs. It installs at the next start."
UPDATES_TIP_ASKS = "At each start, downloads a new version; you start the new file."

# Step 5
UPDATE_HEAD = "Don't skip this. There are new options to pick from."
UPDATE_LINE = "New: themes by picture, and 2 new Overlay styles. Go through every step. Your current picks are already set."
UPDATE_SKIP = "Skip - keep my current picks"
SHARE_TITLE = "Updates and sharing"
SHARE_LINE = "Sharing is off until you turn it on. Nothing is sold or used for ads."
SHARE_HEAD = "Sharing"
SHARE_ALL_NAME = "Share info"
SHARE_ALL_LINE = "Sends the 5 things below from this PC to the app's own server."
# Owner, 23 Dec 2026: "Too vague, a new user has no idea what any of this means". Each: what is sent, what it is for.
SHARE_PLAIN = (("The app is open", "Counts how many people use the app. Sent with a random ID, not your name."),
               ("Pages and tools you used", "Shows which parts of the app get used, once a week."),
               ("Your ratings and new finds", "Your mod ratings, map ranks and mods the app doesn't know. They build the lists every player sees."),
               ("Your best run times", "For Leaderboards, with your class, level and deaths, under a name you make up."),
               ("Error reports", "Where the app broke, so it can be fixed."))
SHARE_NEVER = "Never sent: your account name, character names, stash or wealth."
SHARE_FOLD = "Show the 5 switches"

# X or Esc on the first Setup: nobody chose, so updates are looked for but not installed
X_CLOSE_UPDATES = {"auto_check_updates": True, "auto_update": False}
X_CLOSE_SHAPE = "full"
X_CLOSE_HOW = "X or Esc"


def page_line(key, pc_key=""):
    """A page's line on Setup's step 1, or "" for a page with none."""
    return PAGE_LINES.get(key, "").replace("{pc_key}", pc_key or NO_PC_KEY)


def helper_line(key, fallback=""):
    """A helper's line on Setup's step 3; fallback for a helper that keeps its Quick settings line."""
    return HELPER_LINES.get(key, fallback)


def updates_settings(on):
    """Automatic updates ON: look for a new version at each start and install it. OFF: neither."""
    on = bool(on)
    return {"auto_check_updates": on, "auto_update": on}


def updates_tip(installs_itself):
    """The ⓘ under Automatic updates: the Windows app installs; Linux and a run from source ask you to start it."""
    return UPDATES_TIP_INSTALLS if installs_itself else UPDATES_TIP_ASKS


def share_mix(values):
    """The 5 sharing switches -> Share info's state and the line beside it. True: all on; False: all off, with "";
    None: a mix, with "3 of 5 on"."""
    values = [bool(v) for v in values]
    n, total = sum(values), len(values)
    if n == total and total:
        return True, ""
    if n == 0:
        return False, ""
    return None, f"{n} of {total} on"


def x_close_share(keys):
    """X or Esc: every sharing switch off."""
    return {k: False for k in keys}
