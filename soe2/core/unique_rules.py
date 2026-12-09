"""Uniques whose price depends on a line the usual rules leave out of the search.

No tkinter here: trade.mod_impact reads it.
"""

# Owner, 6 Dec, n20261206q: a runeforged Runeseeker's Call is priced by its implicit roll, so the search always
# includes the implicit with its value. Key: the unique's name. Value: the start of its base line on the copy.
IMPLICIT_ALWAYS = {
    "runeseeker's call": "runemastered",
}


def implicit_always(item, mod):
    """True when this implicit is always searched on this unique."""
    if (item or {}).get("rarity") != "Unique" or (mod or {}).get("kind") != "Implicit" or not mod.get("sid"):
        return False
    want = IMPLICIT_ALWAYS.get(str(item.get("name") or "").strip().lower())
    return want is not None and str(item.get("base") or "").strip().lower().startswith(want)
