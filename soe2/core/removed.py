"""A51 owner: what a patch removed, for Game Search's "Removed in <patch>" group. No tkinter, no network.

Built from two snapshots (soe2/gamesnap.py) and the game data's own "gone" marks (searchdata.json):
  * uniques and gems: in the old snapshot, not in the new one
  * item mods, prefixes, suffixes and corruptions: an old mod id that is gone and whose wording no longer rolls
  * bases, currency, augments, keywords: searchdata rows that tools/update_game_data.py marked gone at the new patch
A thing is only called removed when the game's files no longer have it. A renamed thing is not removed: it goes on the
renamed list. A thing the snapshot lost but the current game files still name goes on the review list, never in the
group, since Path of Building can drop a unique the game keeps."""
import re

# Grinding Gear Games' own rename list for 1.0, from the Item Filter Information post:
# https://pathofexile2.com/news/1420, read 11 Dec 2026. Old name -> new name.
RENAMES = {"1.0": {
    "Ancient Greatblade": "Chieftain Sword", "Sword Spear": "Bladed Spear", "Stun III": "Relentless Stun",
    "Jagged Ground I": "Jagged Ground", "Jagged Ground II": "Tectonic Ground", "Brutality III": "Pure Brutality",
    "Eternal Flame III": "Inferno", "Elemental Armament III": "Elemental Conflux",
    "Nova Projectiles I": "Nova Projectiles", "Blind I": "Surprise Attack", "Blind II": "Blinding Potency",
    "Projectile Acceleration I": "Projectile Acceleration", "Projectile Acceleration II": "Phasing",
    "Projectile Deceleration I": "Heavy Projectiles I", "Projectile Deceleration II": "Heavy Projectiles II",
    "Overcharge": "Overamplification", "Pin I": "Pin", "Bounty I": "Bounty", "Crescendo III": "Ancestral Crescendo",
    "Swift Affliction III": "Acute Affliction", "Shock Conduction": "Shock Conduction I", "Ambush": "Find Weakness",
    "Rapid Casting III": "Shifting Rapid Casting", "Galvanic Shards": "Shockburst Shards",
    "Shockburst Rounds": "Galvanic Rounds", "Ammo Conservation III": "Measured Ammo Conservation",
    "Fresh Clip I": "Fresh Clip", "Fresh Clip II": "Rapid Clip", "Mirage Archer": "Projected Mirage",
    "Upheaval I": "Upheaval", "Upheaval II": "Seismic Upheaval", "Bidding III": "Master's Will",
    "Profanity I": "Profanity", "Profanity II": "Pervasive Profanity", "Flamepierce": "Innocence's Ambition",
    "Freezefork": "Sin's Lament", "Ambrosia": "Ambrosia I", "Remnant Potency I": "Remnant Potency",
    "Remnant Potency II": "Remnant Resonance", "Refraction III": "Subjugation", "Mark for Death": "Mark for Death I",
    "Inhibitor": "Charge Inhibitor", "Living Lightning": "Living Lightning I", "Durability": "Durability I",
    "Mark of Siphoning": "Mark of Siphoning I", "Thrill of the Kill": "Thrill of the Kill I",
    "Accelerated Growth II": "Malignant Growth", "Fan The Flames": "Fan The Flames I",
    "Empowered Sparks I": "Charged Sparks", "Empowered Sparks II": "Polar Sparks",
    "Practical Magic I": "Practical Magic", "Nova Projectiles II": "Burst Nova",
    "Rune of Acrobatics": "Rune of Liberation", "Legacy of A Worthy Foe": "Legacy of Eyes of the Runefather",
}}
# What Grinding Gear Games' notes say "can no longer be obtained" while the game files show no sign of it: the lineage
# supports, a skill, runes and omens. Content Update 1.0.0, https://pathofexile2.com/community/post/683, read 22 Dec
# 2026. Every other support comes from the data, tools/gem_off.py. Game Search category -> names.
NO_LONGER = {"1.0.0": {
    "Support Gems": ("Brutus' Brain", "Catha's Brilliance"),
    "Skill Gems": ("Refutation",),
    "Soul Cores & Runes": ("Lesser Vision Rune", "Vision Rune", "Greater Vision Rune", "Perfect Vision Rune"),
    "Currency & Omens": ("Omen of Chaotic Rarity", "Omen of Chaotic Quantity", "Omen of Chaotic Monsters",
                         "Omen of Chaotic Effectiveness"),
}}
GEM_GROUPS = ("Skill Gems", "Support Gems", "Spirit Gems")
MOD_KINDS = ("prefix", "suffix", "corrupted")   # a unique's own mods go with the unique
_NUM = re.compile(r"[+-]?\(?\d+(?:\.\d+)?(?:[-–]\d+(?:\.\d+)?)?\)?")


def game_data():
    """searchdata.json, or {}: its "off" and "renamed" come from tools/gem_off.py."""
    from . import datafiles
    return datafiles.load("searchdata.json") or {}


def off_gems(data=None):
    """{gem: the patch it could no longer be got from, "" when players never had it}."""
    out = dict((game_data() if data is None else data).get("off") or {})
    for patch, groups in NO_LONGER.items():
        out.update({n: patch for g in GEM_GROUPS for n in groups.get(g, ())})
    return out


def mark_named(rows):
    """Marks NO_LONGER's rows gone, in place."""
    want = {(n, g): patch for patch, groups in NO_LONGER.items() for g, names in groups.items() for n in names}
    for r in rows:
        patch = want.get((r.get("n"), r.get("g")))
        if patch and not r.get("gone"):
            r["gone"] = patch


def all_renames(data=None):
    """{old name: new name} from every patch's list and the game data's own, searchdata.json's "renamed". The data goes
    by the game's ids, so it wins."""
    out = {a: b for names in RENAMES.values() for a, b in names.items()}
    out.update({k.split("|")[0]: v for k, v in ((data or {}).get("renamed") or {}).items()})
    return out


def follow_renames(rows, data=None):
    """A renamed thing shows once, under its new name: the old name's row goes, and the new one keeps the old name in
    "was", so typing it still finds it. With no row under the new name, the old row stays. -> the rows left."""
    names = all_renames(data)
    by = {}
    for r in rows:
        by.setdefault((r.get("n"), r.get("g")), []).append(r)
    out = []
    for r in rows:
        new = names.get(r.get("n")) if r.get("gone") else None
        hits = by.get((new, r.get("g"))) if new else None
        if not hits:
            out.append(r)
            continue
        for h in hits:
            if r["n"] not in h.setdefault("was", []):
                h["was"].append(r["n"])
                h["lk"] = ((h.get("lk") or "") + " " + r["n"].lower()).strip()
    return out


def rename_changes(chg, rows, data=None):
    """A change row the snapshots file under an old name takes the new one, when Game Search has a row for it."""
    names, have = all_renames(data), {r.get("n") for r in rows if not r.get("gone")}
    for r in chg:
        new = names.get(r.get("n"))
        if new in have and r["n"] not in have and not r.get("of"):
            r["ln"], r["lt"], r["n"] = new.lower(), (r.get("lt") or "") + " " + new.lower(), new
    return chg


def shape(text):
    """A mod's wording with its numbers taken out: a reworded roll range is the same mod."""
    return _NUM.sub("#", str(text or "")).strip().lower()


def removed(old, new, patch, present=(), renames=None):
    """-> {"rows": [(kind, name, cls, old lines)], "review": [(kind, name, why)], "renamed": [(old, new)]}.
    old, new: snapshots. patch: the new patch, short ("1.0"). present: every name the current game files still
    have, from searchdata.json's rows that are not marked gone."""
    renames = (RENAMES.get(patch) or {}) if renames is None else renames
    present = set(present)
    out = {"rows": [], "review": [], "renamed": []}
    for kind, part, cls_of, lines_of in (
            ("unique", "uniques", lambda d: "Unique " + (d.get("group") or "Item").rstrip("s"),
             lambda d: list(d.get("implicit") or []) + list(d.get("explicit") or [])),
            ("gem", "gems", lambda d: d.get("type") or "Gem",
             lambda d: [x for x in [d.get("text") or ""] + list(d.get("last_level") or []) if x])):
        o, n = old.get(part) or {}, new.get(part) or {}
        for name in sorted(set(o) - set(n)):
            if renames.get(name) in n:
                out["renamed"].append((name, renames[name]))
            elif name in present:
                out["review"].append((kind, name, "not in the new snapshot, but the game files still have it"))
            else:
                out["rows"].append((kind, name, cls_of(o[name]), lines_of(o[name])))
    om, nm = old.get("mods") or {}, new.get("mods") or {}
    still = {shape(m.get("text")) for m in nm.values()}
    for mid in sorted(set(om) - set(nm)):
        m = om[mid]
        if m.get("kind") in MOD_KINDS and m.get("text") and shape(m["text"]) not in still:
            out["rows"].append(("mod", m["text"], "Mod · " + (m.get("kind") or "").title(), [m["text"]]))
    return out
