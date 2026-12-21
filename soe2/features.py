"""2.131.0 Feature Picker, now Setup (feedback: ask the player which features they want, with menu options to
enable or disable them - a disabled feature does not listen for its hotkey): the app's features in a few
groups, each one switch. Off: its pages leave the menu and its keys do nothing (the game gets them); its data is
kept. Setup asks on a new install, one question a screen (features_page.py): closed without choosing, it comes back
at the next start. The same switches live in Settings › General › Features (one place in Settings). The beta features are a cluster of their own - this replaces the single "Show beta features" switch.
Only app pages and features are here; every overlay helper's one switch is in Overlay › Helpers (HELPER_SWITCHES)."""
from .config import SETTINGS
from .names import PAGES

GROUPS = (
    {"key": "price", "name": "Price checking", "keys": "pc_key",
     "what": "Hover an item in game and press the key: its price from the trade site's listings. Pages: "
             "Price Checks, Mod Lab, Mod Book.",
     "modules": ("pricecheck", "modbook", "ratemods", "library")},
    {"key": "bulk", "name": "Bulk Pricing", "keys": "Ctrl+Alt+C",
     "what": "Add many items in game with Ctrl+Alt+C, under Manually Add: they're priced as a list, in the "
             "background. Best for tablets, waystones and jewels; price expensive gear with Price Checks.",
     "modules": ("checks",)},
    # nav phase 1: named as the sidebar names it (was "Game Overlay"); the Regex page is no longer in it - switching
    # the overlay off hides the overlay's Regex part and the Regex keys, not the Regex page
    {"key": "overlay", "name": "Overlay", "keys": "",
     "what": "On the Overlay: a session timer, Notes, Calc, Regex and the helpers (Breach, Ritual, "
             "Expedition, Trade whispers...).",
     "modules": ("notes",)},                  # (nav phase 2: its page, Overlay, is in SHARED - Overlay Settings is gone)
    {"key": "planning", "name": "League tools", "keys": "",             # nav phase 1: the sidebar's group name (was
                                                                  # "Planning & Farming")
     "what": "League Plan for your goals and farm plan, Map Library to rank every map, and Leaderboards for fastest "
             "runs).",
     "modules": ("plan", "maps", "leaderboards", "bossledger", "stats")},
    {"key": "rates", "name": "Exchange Rates", "keys": "",
     "what": "What each currency is worth in divines, from poe.ninja, a converter, and the Rates menu on the Overlay.",
     "modules": ("rates",)},
    {"key": "wealth", "name": "Wealth",
     "what": "What your stash is worth in divines: Scan stash reads your currency and league tabs from the screen; "
             "each scan adds a point to your worth over time.",
     "modules": ("wealth",)},
    {"key": "insights", "name": "Market Insights",
     "what": "From your own price checks: your most valuable items and the priciest listings seen - by kind of "
             "item. Nothing extra is searched.",
     "modules": ("insights",)},
    {"key": "search", "name": "Game Search",                  # (2.143.0: these three out of BETA)
     "what": "Look up any skill, item, mod or keyword in the game's own data, on your PC.", "modules": ("search",)},
)
BETA = (
    {"key": "money", "name": "Farming Strategies",
     "what": "Farming strategies from the community: pick one, run it, see what it made.",
     "modules": ("money",)},
    {"key": "crafthelper", "name": PAGES["crafthelper"],
     "what": "Copy a tablet or jewel: each mod gets a letter, S to F, and the item a next step - worth pricing, craft "
             "on, reforge or vendor. No prices are shown.",
     "modules": ("crafthelper",)},
)
# Features owner feedback (the overlay-related helpers do not belong in this features menu: group them with the
# overlay settings helpers and only there): these helpers are no features - each has ONE switch,
# its own row in Overlay › Helpers (the helper's own setting below). Their old feature keys are gone
# (migrations._helpers_one_switch).
HELPER_SWITCHES = {       # Helpers-table key -> (its settings dict, its on key, its name - names.FEATURES)
    "topup": ("topup", "on", "Top Up Reminders"),
    "breaks": ("breaks", "on", "Break reminders"),
    "mapprofit": ("map_profit", "on", "Map profit"),
    "temple": ("temple", "on", "Temple Helper"),
    "music": ("music", "on", "Music Controls"),                    # 2.134.0
    "sekhemas": ("sekhemas", "on", "Trial of the Sekhemas"),       # the trial map's legend (BETA)
    "mapboss": ("map_boss", "on", "Map Boss"),                     # 3.3.0 the map's boss on a Read Key press (BETA)
    "linkcatch": ("link_catcher", "on", "Link Catcher"),           # BETA: web links from chat, core/linkcatch.py
}
# the BETA helpers (Overlay › Helpers and Setup say "Beta · " in their gray line). (Owner: Break reminders, Top Up
# Reminders and Music Controls are out of beta.)
BETA_HELPERS = ("temple", "mapprofit", "sekhemas", "mapboss", "linkcatch")
# helpers Setup's Skip leaves as they are: off by default, turned on only by the player
OPT_IN_HELPERS = ("linkcatch", "whispers", "focus")   # A100: League Plan and the whisper watcher start off
ALL = GROUPS + BETA
# the Overlay page (its tabs: Helpers, On the Overlay, Look, Options, Sessions): shown while the overlay feature is on
SHARED = {"tracker": ("overlay",)}          # (UI overhaul: the planning pages are their own now)


def cfg():
    """{feature: on} - every group on and the beta ones as the old Beta features switch was, until you choose."""
    c = SETTINGS.setdefault("features", {})
    for g in GROUPS:
        c.setdefault(g["key"], True)
    for g in BETA:
        c.setdefault(g["key"], True)
    return c


def on(key):
    """Is this feature on? Its own switch, and the page its key belongs to (Settings › Features)."""
    if not cfg().get(key, True):
        return False
    page = PRIMARY.get(key)
    return page is None or page not in (SETTINGS.get("pages_off") or ())


def group_of(module_key):
    for g in ALL:
        if module_key in g["modules"]:
            return g["key"]
    return None


def module_on(module_key):
    """Is this page's feature on? (A page in no group - Settings, the Overlay page's own - always is.)"""
    if module_key in SHARED:
        return any(on(k) for k in SHARED[module_key])
    if module_key in (SETTINGS.get("pages_off") or ()):
        return False
    g = group_of(module_key)
    return True if g is None else bool(cfg().get(g, True))


def helper_on(key):
    """One of HELPER_SWITCHES' helpers: its own switch (Overlay › Helpers) - its one setting (defaults filled in)."""
    import importlib
    d, k, _name = HELPER_SWITCHES[key]
    if key == "temple":                                  # 3.4.8 owner: locked off (temple.TEMPLE_LOCKED)
        from . import temple
        if temple.TEMPLE_LOCKED:
            return False
    if key == "linkcatch":                               # its logic lives in soe2/core
        from .core import linkcatch
        return linkcatch.active()
    try:
        return bool(importlib.import_module("." + key, __package__).cfg().get(k))
    except Exception:
        return bool((SETTINGS.get(d) or {}).get(k))


def any_beta():
    """A BETA feature or a BETA helper is on (their notes in What's new show then)."""
    return any(on(g["key"]) for g in BETA) or any(helper_on(k) for k in BETA_HELPERS)


def shown(key):
    """A feature as Setup shows it: on while its own switch is on and one of its pages still shows."""
    if not cfg().get(key, True):
        return False
    mods = next((g["modules"] for g in ALL if g["key"] == key), ())
    rows = [m for m in mods if m in page_keys()]
    off = SETTINGS.get("pages_off") or ()
    return not rows or any(m not in off for m in rows)


def set_on(key, value):
    """A feature's own switch (Setup). Turned on from off, all its pages come back."""
    was = shown(key)
    cfg()[key] = bool(value)
    if value and not was:
        off = SETTINGS.get("pages_off")
        if isinstance(off, list):
            for m in next((g["modules"] for g in ALL if g["key"] == key), ()):
                while m in off:
                    off.remove(m)


def asked():
    """Setup (features_page.py): None (ask at the next start), "done" (answered or skipped) or "never" (an older
    build's Never ask again)."""
    return SETTINGS.get("features_asked")


# ---------------------------------------------------------------- one switch per page (owner, 8 Dec 2026)
# Settings › Features: every page, grouped like the sidebar. (group head, ((page key, one line), ...)). Dashboard is
# always on. A new page joins this list, and with it the Features tab. Child pages follow their parent's feature.
PAGE_ROWS = (
    ("MAIN", (("dashboard", "Always on"),
              ("tracker", "Timer, Notes, Calc, Regex and the helpers"))),
    ("TRADE", (("pricecheck", "{pc_key} prices the item under your mouse"),
               ("checks", "Ctrl+Alt+C adds items to a priced list"),
               ("rates", "Currency worth in divines, from poe.ninja"),
               ("insights", "Your priciest checks, by kind of item"))),
    ("STASH", (("wealth", "Your stash's worth over time"),
               ("regex", "Stash search strings, pasted by a key"))),
    ("LEAGUE", (("plan", "Your goals and farm plan"),
                ("stats", "Your time, maps and profit this league"),
               ("bossledger", "Runs and chase drops per boss"),
                ("money", "Pick a strat, run it, see what it made"),
                ("leaderboards", "Your fastest runs"))),
    ("CODEX", (("search", "Any skill, item or mod in the game's data"),
               ("ratemods", "Rate mods S to F"),
               ("crafthelper", "A letter, S to F, for each mod"),
               ("maps", "Rank every map"))),
)
ALWAYS_ON = ("dashboard",)
# A103: pages a player ticks on. Setup's Skip leaves them as they are; migrations._mod_lab_opt_in_a103 starts them off
OPT_IN = ("ratemods", "plan")                 # A100: League Plan starts off
# a feature with a key of its own listens only while this page is on
PRIMARY = {"price": "pricecheck", "bulk": "checks", "rates": "rates", "wealth": "wealth", "insights": "insights",
           "search": "search", "money": "money", "crafthelper": "crafthelper"}


def pages_off():
    off = SETTINGS.get("pages_off")
    if not isinstance(off, list):
        off = SETTINGS["pages_off"] = []
    return off


def page_keys():
    return [k for _head, rows in PAGE_ROWS for k, _what in rows]


def page_on(key):
    """Is this page's switch on (Settings › Features)?"""
    return key in ALWAYS_ON or module_on(key)


def set_page(key, value):
    """One page on or off. On: its feature comes on with it, and the feature's other pages keep the state they
    showed. Off: the page hides; a feature whose key belongs to this page stops listening."""
    if key in ALWAYS_ON:
        return
    off = pages_off()
    if key in SHARED:                                   # the Overlay page is the Overlay feature
        for k in SHARED[key]:
            set_on(k, value)
        return
    g = group_of(key)
    if value:
        if g is not None and not cfg().get(g, True):
            rows = page_keys()
            for sib in next(x["modules"] for x in ALL if x["key"] == g):
                if sib != key and sib in rows and sib not in off:
                    off.append(sib)                     # (they were hidden with the feature: they stay hidden)
            cfg()[g] = True                             # (pages with no row of their own follow their feature)
        while key in off:
            off.remove(key)
    elif key not in off:
        off.append(key)


# ---------------------------------------------------------------- the new-feature line (owner, 8 Dec 2026)
# Dashboard, top of the page: one line, once per new feature. It never opens over the game.
def page_what(key, pc_key=""):
    """A page's one line. pc_key: the price check key's own name, for the line that says it."""
    what = next((what for _h, rows in PAGE_ROWS for k, what in rows if k == key), "")
    return what.replace("{pc_key}", pc_key or "Your price check key")


def new_asks(new_pages):
    """The new pages still to ask about, in the Features tab's order: [(page key, its one line)]. [] after ×.
    A page that is already on is never asked about: there is nothing to turn on."""
    if SETTINGS.get("new_ask_never"):
        return []
    asked = SETTINGS.get("new_asked") or []
    return [(k, page_what(k)) for k in page_keys() if k in new_pages and k not in asked and not page_on(k)]


def new_answered(keys):
    """Turn on or Not now: never asked about these again."""
    asked = SETTINGS.setdefault("new_asked", [])
    for k in keys:
        if k not in asked:
            asked.append(k)


def new_never():
    """×: never ask about new features again. Settings › Features still marks them NEW."""
    SETTINGS["new_ask_never"] = True

