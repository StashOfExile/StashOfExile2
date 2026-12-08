"""Jewel mods the game stopped rolling in 1.0.0 (GGG's 1.0.0 patch notes, Item Changes). Kept in code, not in a data
file, so a data update can never drop or rename them. Jewels that already have them keep them, so they exist only
in Standard and Hardcore. There they price as before. In any other league such a mod is not one the app knows:
it is left out of the search and shown as "Unknown mod". The list is checked against the game's own 1.0 data after
launch; a wording the notes do not clearly name is not on it. No UI code here."""
import re

UNKNOWN = "Unknown mod"
UNKNOWN_BULK = "Unknown mod: price it with a single check"

# the wording as the item shows it, numbers as "#", lower case
REMOVED_JEWEL = frozenset((
    "#% increased critical hit chance",
    "#% increased critical hit chance for attacks",
    "#% increased critical hit chance for spells",
    "#% chance to inflict bleeding on hit",
    "small passive skills in radius also grant #% chance to inflict bleeding on hit",
    "#% chance to blind enemies on hit with attacks",
    "#% chance to daze on hit",
    "#% chance for attack hits to apply incision",
    "#% chance to poison on hit",
    "#% increased attack speed with bows",
    "#% increased attack speed with crossbows",
    "#% increased attack speed with quarterstaves",
    "#% increased attack speed with spears",
    "#% increased critical damage bonus with spears",
))

_NUM = re.compile(r"[+-]?\d+(?:\.\d+)?(?:\s*\(\s*[+-]?\d+(?:\.\d+)?\s*[-—–]\s*[+-]?\d+(?:\.\d+)?\s*\))?")


def wording(text):
    """A mod line -> its wording with every number as "#", lower case, one space between words."""
    from ..mods import strip_markup
    t = re.sub(r"\s*\((?:augmented|unscalable value|crafted|fractured|desecrated)\)\s*$", "", strip_markup(str(text or "")),
               flags=re.I)
    return re.sub(r"\s+", " ", _NUM.sub("#", t)).strip().lower()


def old_league(league):
    """Standard and Hardcore, with their SSF and private versions: the leagues that keep jewels from before 1.0."""
    low = str(league or "").strip().lower()
    low = re.sub(r"\s*\(pl\d+\)\s*$", "", low)
    for lead in ("ssf ", "solo self-found ", "hc ssf ", "ssf hc "):
        if low.startswith(lead):
            low = low[len(lead):]
    for tail in (" ssf", " solo self-found"):
        if low.endswith(tail):
            low = low[:-len(tail)]
    return low in ("standard", "hardcore", "hc standard", "hardcore standard", "standard hardcore")


def removed(item_class, text):
    """Is this a jewel mod that no longer rolls?"""
    return str(item_class or "").lower() in ("jewel", "jewels") and wording(text) in REMOVED_JEWEL


def mark(item, league):
    """Flag each removed jewel mod as unknown for this league, or clear the flags in Standard. -> how many."""
    n, old = 0, old_league(league)
    for m in (item or {}).get("mods") or []:
        hit = not old and removed(item.get("class"), m.get("text"))
        if hit:
            m["unknown"] = True
            n += 1
        else:
            m.pop("unknown", None)
    return n
