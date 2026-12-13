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
MOD_KINDS = ("prefix", "suffix", "corrupted")   # a unique's own mods go with the unique
_NUM = re.compile(r"[+-]?\(?\d+(?:\.\d+)?(?:[-–]\d+(?:\.\d+)?)?\)?")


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
