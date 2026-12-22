"""Build data/mapmoddata.json: every waystone modifier the game can roll, from the RePoE export of Path of Exile 2's
game files, mods.json: the area mods with a prefix or suffix spot and a spawn weight. One record per mod family,
with each tier's waystone band and lines, and the lines every tier adds to the waystone's own numbers.

    py tools/build_mapmoddata.py <RePoE poe2 data folder> [out file]

The file is a build input: tools/build_gamedb.py adds it to Game Search's waystone mod rows, through
tools/gamedb_mapmods.py. It stays in the project and is never packed. Generated: never edit it by hand. RePoE is
credited in CREDITS.md; the data belongs to Grinding Gear Games.
Rare monster mods are left out: the export has no text for most of them and names many TBD."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
from build_atlastrees import version  # noqa: E402 - after the path setup above
from searchdata_repoe import clean  # noqa: E402 - after the path setup above

SCHEMA = 1
SOURCE = "RePoE export of Path of Exile 2, mods.json"
SIDES = ("prefix", "suffix")
BANDS = ("map_key_low", "map_key_medium", "map_key_high", "map_key_highest", "default")
# the lines a waystone mod adds to the numbers at the top of the waystone, the same on every tier
BONUS = re.compile(r"more Waystones found in Area|more Rarity of Items found in this Area|more Pack size"
                   r"|^Monsters have [\d.]+% more Effectiveness|more Magic and Rare Monsters"
                   r"|^Rare Monsters have [\d.]+% more chance of Monster Modifiers", re.I)


def is_map_mod(m):
    return (m.get("domain") == "area" and m.get("generation_type") in SIDES and bool(m.get("text"))
            and any(w.get("weight") for w in m.get("spawn_weights") or ()))


def band(m):
    """The waystone band a tier rolls on: the first spawn tag with a weight."""
    tags = [w["tag"] for w in m.get("spawn_weights") or () if w.get("weight")]
    return next((t for t in BANDS if t in tags), tags[0] if tags else "")


def lines(m):
    """-> (the mod's own lines, the lines it adds to the waystone's numbers), markup out."""
    own, bonus = [], []
    for ln in str(m.get("text") or "").split("\n"):
        t = clean(ln)
        if t:
            (bonus if BONUS.search(t) else own).append(t)
    return own, bonus


def build(mods, ver="", source=SOURCE):
    """mods: mods.json as read. -> mapmoddata.json's data."""
    fams = {}
    for mid, m in sorted(mods.items()):
        if not isinstance(m, dict) or not is_map_mod(m):
            continue
        own, bonus = lines(m)
        f = fams.setdefault(m.get("type") or mid, {"type": m.get("type") or mid, "side": m["generation_type"],
                                                   "name": clean(m.get("name")), "bonus": bonus, "tiers": []})
        f["tiers"].append({"id": mid, "band": band(m), "level": m.get("required_level") or 1, "lines": own})
    for f in fams.values():
        f["tiers"].sort(key=lambda t: (BANDS.index(t["band"]) if t["band"] in BANDS else len(BANDS), t["id"]))
    out = sorted(fams.values(), key=lambda f: (SIDES.index(f["side"]), f["type"]))
    return {"version": SCHEMA, "game_version": ver or "?", "source": source,
            "counts": {"mods": sum(len(f["tiers"]) for f in out), "families": len(out),
                       "sides": {s: sum(1 for f in out if f["side"] == s) for s in SIDES}},
            "mods": out}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return 2
    path = os.path.join(argv[0], "mods.json")
    if not os.path.isfile(path):
        print(f"no mods.json under {argv[0]}")
        return 1
    out = argv[1] if len(argv) > 1 else repo_file(ROOT, "mapmoddata.json")
    with open(path, encoding="utf-8") as f:
        data = build(json.load(f), version(argv[0]))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"mapmoddata.json: {data['counts']['mods']} mods in {data['counts']['families']} families, "
          f"game version {data['game_version']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
