"""Card C's flag strip: can the item still be modified, and if not, why. Owner's rules, A100 canvas:
corrupted or sanctified items can't be modified; no catalysts on such rings and amulets; no new anoint on such
amulets or on corrupted Raven-Touched helmets; a fractured item keeps one mod; mirrored can't be modified.
No tkinter here: pcpop draws the line this returns."""

CAN = "✓ Can be modified"
CANT = "✕ Can't be modified"


def verdict(flags, gclass="", text=""):
    """-> (ok, line). flags: the item's flags, such as {"corrupted"}; gclass: its gear class key, such as "ring";
    text: the item's copied text, read only for Raven-Touched."""
    f = {str(x).lower() for x in flags or ()}
    cls = str(gclass or "").lower()
    if "mirrored" in f:
        return False, CANT
    if f & {"corrupted", "twice_corrupted", "sanctified"}:
        if cls == "ring":
            return False, CANT + ": no catalysts"
        if cls == "amulet":
            return False, CANT + ": no catalysts; amulet: no new anoint"
        if cls == "helmet" and "raven-touched" in str(text or "").lower():
            return False, "✕ Its anoint can't change"
        return False, CANT
    if "fractured" in f:
        return True, CAN + " · 1 mod stays"
    return True, CAN


def mod_count(mods):
    """"6 mods" or "6 mods, 1 crafted": the item's prefixes and suffixes. A hybrid's two lines are one mod."""
    affixes, seen = [], set()
    for m in mods or ():
        if m.get("kind") in ("Prefix", "Suffix") and (m.get("mid") is None or m["mid"] not in seen):
            seen.add(m.get("mid"))
            affixes.append(m)
    if not affixes:
        return ""
    crafted = sum(1 for m in affixes if "crafted" in (m.get("flags") or ())
                  or str(m.get("sid") or "").startswith("crafted."))
    n = len(affixes)
    return f"{n} mod{'s' if n != 1 else ''}" + (f", {crafted} crafted" if crafted else "")


def value_range(m):
    """A mod's tier range for its value, "100–119", or "" when the copy had none or it is one number."""
    lo, hi = m.get("lo"), m.get("hi")
    if lo is None or hi is None or lo == hi:
        return ""
    return f"{lo:g}–{hi:g}"
