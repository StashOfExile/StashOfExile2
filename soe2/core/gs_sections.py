"""The sections of every Game Search result row, r225: the r223 passive layout for every category. No tkinter;
soe2/cardlist.py draws them, top to bottom, in ORDER.

    head     the name, its kind tags, its change marks and in muted words who it is for: soe2/core/gs_rowhead.py
    base     the item's properties, label and value: Armour, Evasion, Block, Spirit, Grants skill
    req      "Requires Level N", muted
    stats    the stats in their inset block: a mod's text, a passive's effect, a rune's slot effects
    details  every other label and value: Item Level, Rolls on, Limit, Flavor, tiers
    chips    the tag chips

The item card order holds: properties, then requirements, then mods. A rune, soul core or idol lists each slot's
effect as a stat line, "Gloves: Gain 3 Life", since a slot name is not a detail.

    sections(row, card) -> {pills, marks, who, base, req, stats, slots, muted, details}; marks: [(change
    kind, its words)]; slots: how many first stats
    are slot lines"""
from ..gamecards import PROP_LABELS
from . import changemark, gs_rowhead

ORDER = ("head", "base", "req", "stats", "details", "chips")
BASE = PROP_LABELS + ("Grants skill",)
REQ = ("Requires level", "Required level")
SOCKETS = "Soul Cores & Runes"                       # game text
SOCKET_DETAILS = ("Limit", "Series", "Stack size", "Drop level")


def _base_group(row):
    """Item rows have base properties; elsewhere an Armour label is a rune slot or a passive's stat."""
    return not row.get("db") and row.get("g") != SOCKETS


def renamed_words(names):
    return f"Renamed from {', '.join(names)}"


def sections(row, card):
    pills, who, props = gs_rowhead.head(row, card["kind"], card["props"])
    marks = []                                                 # r229 owner: marked as Compare does, core/changemark.py
    status = row.get("chg_status") if row.get("chg") is not None else None
    if status:                                                 # Changed in 1.0, Removed in 1.0: the same mark, then
        marks.append((changemark.STATUS[status], status))      # the patch in muted words
        who = who.removeprefix(f"{status} in ")
    if row.get("gone") and status != "Removed":                # A133: marked on its first line, in every category
        marks.append(("removed", "Removed"))
        pills = tuple(p for p in pills if p != "Removed")
    if row.get("was"):
        more = f" +{len(row['was']) - 1}" if row["was"][1:] else ""
        marks.append(("changed", renamed_words(row["was"][:1]) + more))
    base, details, slots = [], [], []
    req = card.get("req") or ""
    for lab, val in props:
        if lab in REQ and not req:
            req = f"Requires Level {val}"
        elif lab in REQ:
            continue
        elif lab in BASE and _base_group(row):
            base.append((lab, val))
        elif row.get("g") == SOCKETS and lab not in SOCKET_DETAILS:
            slots.append(f"{lab}: {val}")
        else:
            details.append((lab, val))
    stats = slots + [x for x in card["lines"] if x not in slots and not (status and changemark.of(x))]
    return {"pills": pills, "marks": [(k, changemark.say(k, w)) for k, w in marks], "who": who, "base": base,
            "req": req, "stats": stats, "slots": len(slots), "muted": list(card["muted"]), "details": details}
