"""Build data/tablet_ratings.json: for each tablet type, the mods that roll on it, each with its rating and the
sources and data points behind it. Rules: soe2/core/tablet_ratings.py.

    python3.12 tools/build_tablet_ratings.py                   writes data/tablet_ratings.json
    python3.12 tools/build_tablet_ratings.py --sheet FILE      also prints proposals from an outside sheet

Inputs: modlists.json for which mods roll on which type, the shipped rules for each rating, and OWNER below.
A sheet file is a hypothesis, JSON [{"type", "text", "score" 1 to 5}], kept outside the repo; it never changes a
rating. Ratings match what ships until the owner rates a mod or our own market data backs a change."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
from soe2 import mods  # noqa: E402
from soe2.core import tablet_ratings as TR  # noqa: E402

OUT = os.path.join(ROOT, "data", "tablet_ratings.json")

# The owner's own ratings, S to D, from the tablet mod review of 19 Nov 2026. One data point each.
OWNER = [
    {"types": ["Temple"], "text": "#% chance to gain an additional Crystal from Vaal Beacons in Map", "tier": "S",
     "note": "owner rating, 19 Nov 2026"},
    {"types": ["All"], "text": "Map has # additional random Modifier", "tier": "S",       # 1.0 wording: one Modifier
     "note": "owner rating, 19 Nov 2026"},
    {"types": ["Temple"], "text": "#% chance for an extra packs of Monsters around Vaal Beacons in Map", "tier": "D",
     "note": "owner rating, 19 Nov 2026"},
    {"types": ["Temple"], "text": "#% chance to add a Vaal Beacon Unique Monster to the Map", "tier": "D",
     "note": "owner rating, 19 Nov 2026"},
]

# Our own market data: none recorded yet. Each row needs TR.MARKET_MIN listings before it sets a rating.
MARKET = []


def shipped(key):
    return mods.default_impact(mods.rule_key("tablet", key))


def make():
    with open(repo_file(ROOT, "modlists.json"), encoding="utf-8") as f:
        game = json.load(f)["tablets"]
    return {"about": "Made by tools/build_tablet_ratings.py. Do not edit by hand.", "version": 1,
            "types": TR.build(game, shipped, owner=OWNER, market=MARKET)}


def main(argv):
    data = make()
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False, sort_keys=True)
        f.write("\n")
    print("data/tablet_ratings.json:", {t: len(rows) for t, rows in data["types"].items()})
    if "--sheet" in argv:
        with open(argv[argv.index("--sheet") + 1], encoding="utf-8") as f:
            sheet = json.load(f)
        props, unmatched = TR.proposals(data["types"], sheet)
        print(json.dumps({"proposals": props, "unmatched": unmatched}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
