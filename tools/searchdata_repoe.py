"""Game Search rows straight from RePoE's Path of Exile 2 export, so searchdata.json rebuilds on every patch with no
hand step. tools/build_searchdata.py --repoe DIR calls rows(DIR).

A row is [name, group, class, keywords, text], the five columns every app version reads. The game's own id of each
row goes in a separate map, ids, keyed "name|group", so an older app reading the file never sees a sixth column.
RePoE is MIT licensed code; the data is Grinding Gear Games' (THIRD_PARTY_NOTICES.txt)."""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2.core.removed import ROLLS  # noqa: E402 - after the path setup above

MARKUP = re.compile(r"\[([^\]|]*\|)?([^\]]*)\]")
ORDER = ["Skill Gems", "Support Gems", "Spirit Gems", "Unique Items", "Weapons", "Off-hand", "Armour",
         "Jewellery & Belts", "Flasks & Charms", "Currency & Omens", "Soul Cores & Runes", "Endgame Items", "Modifiers",  # game text
         "Keywords & Mechanics", "Other Items"]
GEM_GROUP = {"active": ("Skill Gems", "Skill Gem"), "support": ("Support Gems", "Support Gem"),
             "spirit": ("Spirit Gems", "Meta")}
# item class -> Game Search group; a class not listed here is not a Game Search row
CLASS_GROUP = {}
for _g, _cs in {
    "Weapons": ("One Hand Mace", "Two Hand Mace", "Spear", "Warstaff", "Bow", "Crossbow", "Talisman", "One Hand Sword",
                "Dagger", "Two Hand Sword", "One Hand Axe", "Two Hand Axe", "Flail", "Staff", "Wand", "Sceptre", "Claw",
                "Trap"),
    "Off-hand": ("Shield", "TowerShield", "CrestShield", "Targe", "Buckler", "Focus", "Quiver"),   # RePoE 1.0 ids
    "Armour": ("Body Armour", "Helmet", "Gloves", "Boots"),
    "Jewellery & Belts": ("Ring", "Amulet", "Belt", "Jewel"),  # game text
    "Flasks & Charms": ("LifeFlask", "ManaFlask", "UtilityFlask"),
    "Currency & Omens": ("StackableCurrency", "Omen", "AtlasCurrency", "Coin", "IncubatorStackable"),
    "Endgame Items": ("VaultKey", "Map", "MapFragment", "PinnacleKeyStackable", "TowerAugmentation", "Relic",
                      "Breachstone"),
    "Other Items": ("FishingRod", "ExpeditionLogbook", "Expedition2Logbooks", "SentinelDrone"),
}.items():
    for _c in _cs:
        CLASS_GROUP[_c] = _g
MOD_CLASS = {"prefix": "Prefix", "suffix": "Suffix", "corrupted": "Corrupted"}
# the mod domains Game Search lists: items, flasks and charms, desecrated mods, tablets
MOD_DOMAINS = {"item", "flask", "desecrated", "tablet"}


def clean(text):
    """The game's markup out, one line."""
    t = MARKUP.sub(r"\2", str(text or ""))
    return re.sub(r"\s+", " ", t).strip()


def load(folder, name):
    with open(os.path.join(folder, name), encoding="utf-8") as f:
        return json.load(f)


def gem_rows(folder):
    gems, skills = load(folder, "skill_gems.json"), load(folder, "skills.json")
    out = []
    for gid, g in gems.items():
        group, cls = GEM_GROUP.get(g.get("gem_type"), (None, None))
        name = (g.get("base_item") or {}).get("display_name")
        if not group or not name:
            continue
        if g.get("gem_type") == "support":
            text = g.get("support_text") or ""
        else:
            sk = skills.get((g.get("grants_skills") or [""])[0]) or {}
            text = (sk.get("active_skill") or {}).get("description") or ""
        tags = ", ".join(t for t in g.get("tags") or [] if t != "grants_active_skill")
        out.append(([name, group, cls, tags, clean(text)], gid))
    return out


def unique_rows(folder):
    out = []
    for u in load(folder, "uniques.json").values():
        if u.get("is_alternate_art") or not u.get("name"):
            continue
        cls = u.get("item_class") or ""
        out.append(([u["name"], "Unique Items", cls, "", f"Unique {cls}".strip()], u.get("id") or u["name"]))
    return out


def base_text(b, mods):
    """Implicit lines, the item's own words, its numbers, then its level: the order the game's item card uses."""
    p = b.get("properties") or {}
    parts = [clean((mods.get(i) or {}).get("text")) for i in b.get("implicits") or []]
    parts += [clean(p.get("description")), clean(p.get("directions"))]
    for k, word in (("armour", "Armour"), ("evasion", "Evasion"), ("energy_shield", "Energy Shield"),
                    ("block", "Block"), ("movement_speed", "Movement Speed")):
        v = p.get(k)
        if isinstance(v, dict):
            v = v.get("max", v.get("min"))
        if v:
            parts.append(f"{word} {v}")
    lvl = (b.get("requirements") or {}).get("level")
    if lvl:
        parts.append(f"Requires level {lvl}")
    return " ".join(x for x in parts if x)


def base_rows(folder):
    aug, mods = load(folder, "augments.json"), load(folder, "mods.json")
    out = []
    for bid, b in load(folder, "base_items.json").items():
        name, cls = b.get("name"), b.get("item_class")
        if not name or b.get("release_state") == "unreleased":
            continue
        if bid in aug:
            out.append(([name, "Soul Cores & Runes", cls, "", augment_text(aug[bid], b)], bid))
            continue
        group = CLASS_GROUP.get(cls)
        if group:
            out.append(([name, group, cls, ", ".join(b.get("tags") or []), base_text(b, mods)], bid))
    return out


def augment_text(a, b):
    parts = [f"{slot}: {' '.join(clean(t) for t in c.get('stat_text') or [])}"
             for slot, c in (a.get("categories") or {}).items()]
    lvl = (b.get("requirements") or {}).get("level")
    return " | ".join(parts) + (f" Requires level {lvl}" if lvl else "")


def rolls_on(m):
    return [w["tag"] for w in m.get("spawn_weights") or [] if w.get("weight")]


def mod_rows(folder):
    return mod_rows_of(load(folder, "mods.json"))


def mod_rows_of(mods):
    out = []
    for mid, m in mods.items():
        cls = MOD_CLASS.get(m.get("generation_type"))
        if m.get("domain") not in MOD_DOMAINS or not cls or not m.get("text"):
            continue
        name = m.get("name") or clean(m["text"])[:50]           # an unnamed mod goes by the start of its text
        if m.get("domain") == "desecrated" and cls != "Corrupted":
            cls += " (desecrated)"
        on = rolls_on(m)
        text = " | ".join(x for x in (clean(m["text"]), f"ilvl {m.get('required_level', 1)}",
                                      (ROLLS + ", ".join(on)) if on else "") if x)
        out.append(([name, "Modifiers", cls, (m.get("groups") or [""])[0], text], mid))
    return out


def keyword_rows(folder):
    return [([k["term"], "Keywords & Mechanics", "Keyword", "", clean(k.get("definition"))], kid)
            for kid, k in load(folder, "keywords.json").items()
            if k.get("term") and not k["term"].lower().startswith("test ")]       # the export's own test entries


def names_by_id(folder):
    """{game id: "name|group"} of every gem, unique, base and keyword, two things of one name included: tools/gem_off.py
    follows an id to its new name with it."""
    return {gid: f"{row[0]}|{row[1]}" for part in (gem_rows, unique_rows, base_rows, keyword_rows)
            for row, gid in part(folder)}


def rows(folder):
    """-> (rows, ids, order). One row per name and group, the first one the export lists, except mods: their names
    repeat across tiers and item kinds, so each mod is its own row, keyed by its id in ids."""
    seen, out, ids = set(), [], {}
    for part in (gem_rows, unique_rows, base_rows, mod_rows, keyword_rows):
        for row, gid in part(folder):
            k = f"{row[0]}|{row[1]}" if row[1] != "Modifiers" else f"{row[0]}|{row[1]}|{gid}"
            if k in seen:
                continue
            seen.add(k)
            out.append(row)
            ids[k] = gid
    return out, ids, list(ORDER)
