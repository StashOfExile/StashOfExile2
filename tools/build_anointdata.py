"""Build anointdata.json for Game search > Anoints (2.17.0): which three Liquid Emotions instil each notable.

    git clone --depth 1 https://github.com/repoe-fork/poe2 repoe2
    git clone --depth 1 --filter=blob:none --sparse https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2 pob2
    (cd pob2 && git sparse-checkout set src/TreeData)
    py tools/build_anointdata.py pob2/src/TreeData/0_5/tree.json repoe2/data/base_items.json repoe2/version.txt

The emotion item names come from RePoE (base_items.json). RePoE doesn't export the anoint recipes, so those come from
a passive tree's notables (each one's "recipe"): GGG's own export, data.json from github.com/grindinggear/
poe2-skilltree-export, or the tree.json Path of Building extracts from the game files.

    git clone --depth 1 --branch 1.0.0 https://github.com/grindinggear/poe2-skilltree-export ggg2
    py tools/build_anointdata.py ggg2/data.json repoe2/data/base_items.json repoe2/version.txt --version 1.0.0

GGG's export names a recipe's emotions by item, ConcentratedLiquidFear, and marks keywords [Id|Text] in the stat
lines: both are read into the same rows.
Writes anointdata.json next to the app; bump "anointdata.json" in BUNDLED_DATA (soe2/config.py) after a rebuild."""
import json
import re
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.datafiles import repo_path  # noqa: E402 - after the path setup above

args, ver = list(sys.argv[1:]), None
if "--version" in args:                             # the tree's own game version, when it is newer than RePoE's
    i = args.index("--version")
    ver = args[i + 1]
    del args[i:i + 2]
tree_path, items_path = args[0], args[1]
if ver is None:
    ver = open(args[2]).read().strip() if len(args) > 2 else "?"
RECIPE_ITEM = re.compile(r"^(?:Diluted|Concentrated|Potent)?Liquid([A-Z][a-z]+)$")
KEYWORD = re.compile(r"\[([^\]|]+)\|([^\]]+)\]")
BARE = re.compile(r"\[([^\]|]+)\]")


def emotion_key(r):
    """Ire for both Path of Building's "Ire" and GGG's "DilutedLiquidIre"."""
    m = RECIPE_ITEM.match(r)
    return m.group(1) if m else r


def plain(stat):
    """GGG's [MoltenFissure|Molten Fissures] and [Aftershock] as the words the game shows."""
    return BARE.sub(r"\1", KEYWORD.sub(r"\2", stat))
items = json.load(open(items_path, encoding="utf-8"))
emotions = {}                                       # "Ire" -> "Diluted Liquid Ire", in tier order
for pre in ("Metadata/Items/Currency/DistilledEmotion", "Metadata/Items/Currency/EndgameDistilledEmotion"):
    for i in range(1, 30):
        it = items.get(f"{pre}{i}")
        if not it:
            break
        emotions[it["name"].split()[-1]] = it["name"]
tree = json.load(open(tree_path, encoding="utf-8"))
rows, missing = [], set()
for node in tree["nodes"].values():
    if not isinstance(node, dict) or not node.get("recipe") or not node.get("name"):
        continue
    rec = [emotion_key(r) for r in node["recipe"]]
    missing |= {r for r in rec if r not in emotions}
    stats = " | ".join(re.sub(r"\s+", " ", plain(s)).strip() for s in node.get("stats") or [])
    rows.append([node["name"], rec, stats])
if missing:
    sys.exit(f"recipe emotions with no item in base_items.json: {sorted(missing)}")
rows.sort(key=lambda r: r[0])
seen, out = set(), []
for r in rows:                                      # a few notables appear twice on the tree with the same recipe
    k = (r[0], tuple(r[1]))
    if k not in seen:
        seen.add(k)
        out.append(r)
GGG = "data.json" in tree_path.replace("\\", "/").split("/")[-1]
data = {"version": ver, "source": "Liquid Emotion names: RePoE export of Path of Exile 2's game files. Recipes: " +
        ("GGG's passive tree export, github.com/grindinggear/poe2-skilltree-export." if GGG else
         "the passive tree Path of Building extracts from the game files."),
        "emotions": emotions, "rows": out}
os.makedirs(os.path.dirname(repo_path("anointdata.json")), exist_ok=True)
with open(repo_path("anointdata.json"), "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
print(f"anointdata.json: {len(out)} anoints, {len(emotions)} emotions, game version {ver}")
