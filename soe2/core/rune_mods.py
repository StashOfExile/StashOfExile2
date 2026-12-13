"""Runes that let gear roll a mod family of its own: Kolr's Hunt lets gloves roll Marksman prefixes and suffixes.

The item shows it as a line, "Can roll Marksman modifiers"; the game data gives those mods the spawn tag "marksman".
No tkinter here: gearbook, Add mod, Make an Item, Mod Lab and Game Search call it with their own data."""
import re

CAN_ROLL = re.compile(r"Can roll (\w+) modifiers", re.I)
RUNE_GROUP = "Soul Cores & Runes"                   # game text: the group Game Search files runes under
SLOT_LINE = re.compile(r"^\s*([A-Za-z ]+?):\s*Can roll (\w+) modifiers", re.I)


def tags_in(lines):
    """The spawn tags an item's own lines open up: {"marksman"} for "Can roll Marksman modifiers"."""
    return {m.group(1).lower() for line in lines or () for m in CAN_ROLL.finditer(str(line or ""))}


def runes(rows):
    """[{"name", "slot", "tag"}] from Game Search rows {n, g, t}: a rune whose text is "Gloves: Can roll Marksman
    modifiers Limit: 1"."""
    out = []
    for r in rows or ():
        if r.get("g") != RUNE_GROUP:
            continue
        m = SLOT_LINE.match(str(r.get("t") or ""))
        if m:
            out.append({"name": r.get("n") or "", "slot": m.group(1).strip(), "tag": m.group(2).lower()})
    return out


def slot_classes(slot, classes):
    """A rune's slot -> the gear class keys it fits. classes: [(class key, kind)], kind "armour" / "weapon" / ...
    "Gloves" -> gloves, "Body Armour" -> body_armour, "Martial Or Caster Weapon" -> every weapon class."""
    s = str(slot or "").strip().lower()
    key = s.replace(" ", "_")
    have = [k for k, _kind in classes]
    if key in have:
        return [key]
    if "weapon" in s.split():
        return [k for k, kind in classes if kind == "weapon"]
    return []


def opens(spawn, tag):
    """Does this spawn list let the tag roll the mod? A family mod lists its tag with a weight above 0."""
    return any(t == tag and w > 0 for t, w in spawn or ())


def family(mods, tag):
    """[(template, side, [ranges of each tier])] of the mods a tag opens, from tierdata's {template: [entries]}.
    side is "Prefix" or "Suffix"; the tiers lowest item level first."""
    out = []
    for tpl, entries in (mods or {}).items():
        fit = sorted((e for e in entries if opens(e.get("s"), tag)), key=lambda e: e.get("l", 0))
        if fit:
            out.append((tpl, "Prefix" if fit[0].get("k") == "p" else "Suffix", [e.get("r") for e in fit]))
    out.sort(key=lambda x: (x[1] != "Prefix", x[0].lower()))
    return out


def span(ranges):
    """Every tier's ranges -> one range per number from the lowest low to the highest high."""
    ranges = [r for r in ranges or () if r]
    if not ranges:
        return []
    n = min(len(r) for r in ranges)
    out = []
    for i in range(n):
        lows = [min(r[i]) for r in ranges]
        highs = [max(r[i]) for r in ranges]
        out.append([min(lows), max(highs)])
    return out
