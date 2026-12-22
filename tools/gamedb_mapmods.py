"""Game Search's Map Modifiers: the waystone prefix and suffix rows of tools/build_gamedb.py, with what
data/mapmoddata.json adds from tools/build_mapmoddata.py: each tier's range by waystone band, and the lines the mod
adds to the waystone's own numbers, such as 15% more Waystones found in Area.

    families(bd)      -> {RePoE mod type: family}; a missing file is bd.bad(), a family regexdata.json lacks is a note
    parts(family)     -> the extra lines and properties of one row, in card order

WORDS holds every word a card shows; the owner approves them."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import names  # noqa: E402 - after the path setup above
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
from gamedb_parts import pairs, read_json, rng  # noqa: E402 - after the path setup above

GROUP = names.MAP_MODS_GROUP
SOURCE = "regexdata.json waystone + mapmoddata.json"
WORDS = {"map_key_low": "Tiers 1-5", "map_key_medium": "Tiers 6-10", "map_key_high": "Tiers 11-15",
         "map_key_highest": "Tier 16"}


def families(bd):
    if not os.path.isfile(repo_file(bd.root, "mapmoddata.json")):
        bd.bad("mapmoddata.json is missing - run: py tools/build_mapmoddata.py <RePoE poe2 data>")
        return {}
    md = read_json(bd.root, "mapmoddata.json")
    bd.versions["mapmoddata.json"] = md.get("game_version")
    fams = {f["type"]: f for f in md.get("mods") or ()}
    have = {m["id"] for m in bd.rx["types"]["waystone"]["mods"]}
    for t in sorted(set(fams) - have):
        bd.notes.append(f"waystone mod {t} is in mapmoddata.json but not in regexdata.json: no row yet")
    return fams


def tier_range(tier):
    """Every number range on a tier's lines, as the card writes it: 5–9, or 30–39 / 30–39 for two lines."""
    return " / ".join(rng(a, b) for ln in tier.get("lines") or () for a, b in pairs(ln))


def parts(fam):
    """-> (lines, properties) for one waystone mod: what it adds to the waystone, and its range on each band."""
    if not fam:
        return [], []
    tiers = [(WORDS[t["band"]], tier_range(t)) for t in fam.get("tiers") or () if t.get("band") in WORDS]
    return list(fam.get("bonus") or ()), (tiers if len(tiers) > 1 else [])
