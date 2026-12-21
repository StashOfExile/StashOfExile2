"""Runes, soul cores and idols for The Forge's sockets: what each one adds to a given kind of gear.

Game Search rows for the group "Soul Cores & Runes" hold the text "Armour: 16% increased Armour, Evasion and Energy
Shield | Martial Weapon: 16% increased Physical Damage | Wand or Staff: 40% increased Spell Damage".
A rune's line adds to the item like any other local mod: real copies with rune lines match the game's numbers.
No tkinter here: the Forge page calls it with its own rows."""
import re

GROUP = "Soul Cores & Runes"                       # game text: the group Game Search files socketables under
CASTER = {"wand", "staff"}
_NAMES = {                                         # a slot word in the game's text -> the gear class keys it fits
    "helmet": {"helmet"}, "body armour": {"body_armour"}, "gloves": {"gloves"}, "boots": {"boots"},
    "shield": {"shield"}, "non-parrying shields": {"shield"}, "buckler": {"buckler"}, "targe": {"buckler"},
    "focus": {"focus"}, "sceptre": {"sceptre"}, "wand": {"wand"}, "staff": {"staff"},
    "quarterstaff": {"quarterstaff"}, "bow": {"bow"}, "crossbow": {"crossbow"}, "spear": {"spear"},
    "dagger": {"dagger"}, "talisman": {"talisman"}, "trap": {"trap"}, "claw": {"claw"}, "flail": {"flail"},
    "one hand mace": {"one_hand_mace"}, "two hand mace": {"two_hand_mace"}, "maces": {"one_hand_mace", "two_hand_mace"},
    "one hand sword": {"one_hand_sword"}, "two hand sword": {"two_hand_sword"},
    "sword": {"one_hand_sword", "two_hand_sword"},
}


def fits(slot, cls, kind):
    """Does a rune's slot word take this gear class? kind is the class's kind, "armour" or "weapon"."""
    s = re.sub(r"\s+", " ", str(slot or "").strip().lower())
    if not s or kind not in ("armour", "weapon"):
        return False
    if s == "all":
        return True
    if s == "armour":
        return kind == "armour"
    weapon = kind == "weapon"
    martial = weapon and cls not in CASTER and cls != "sceptre"
    if "martial" in s and "caster" in s or s == "martial weapon wand or staff":
        return weapon and cls != "sceptre"
    if s == "martial weapon":
        return martial
    if s in ("wand or staff", "caster weapon"):
        return cls in CASTER
    parts = [p.strip() for p in re.split(r"\bor\b", s) if p.strip()]
    return any(cls in _NAMES.get(p, ()) for p in parts)


def table(rows):
    """{name: [(slot, line)]} from Game Search rows, loaded {n, g, t} or raw [name, group, kind, tags, text].
    Unused entries and empty lines are left out."""
    out = {}
    for r in rows or ():
        try:
            name, group, text = (r.get("n"), r.get("g"), r.get("t")) if isinstance(r, dict) else (r[0], r[1], r[4])
        except (IndexError, TypeError):
            continue
        if group != GROUP or not name or name.startswith("[DNT"):
            continue
        got = []
        for part in str(text or "").split(" | "):
            slot, sep, line = part.partition(":")
            if sep and line.strip() and slot.strip().lower() != "limit":
                got.append((slot.strip(), line.strip()))
        if got:
            out[name] = got
    return out


def lines_for(tab, name, cls, kind):
    """The lines this socketable adds to this gear class, or [] when it doesn't fit."""
    return [line for slot, line in tab.get(name) or () if fits(slot, cls, kind)]


def choices(tab, cls, kind):
    """Every socketable that adds something to this gear class, by name."""
    return sorted(n for n in tab if lines_for(tab, n, cls, kind))
