"""3.3.0 owner: uniquedata.json - every unique in Path of Exile 2 with its mods, for Mod Lab.

    git clone --depth 1 --filter=blob:none --sparse https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2 pob2
    cd pob2 && git sparse-checkout set src/Data/Uniques && cd ..
    py tools/build_uniquedata.py pob2 [uniquedata.json] [--repoe repoe2/data]

With --repoe (RePoE's PoE2 export, as tools/build_tierdata.py uses): each unique also gets the corruption
enchantments its base can roll (mods.json, generation type "corrupted"), matched by the base's tags (base_items.json).

Source: Path of Building Community for PoE2 (https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2, MIT
license, see THIRD_PARTY_NOTICES.txt), its src/Data/Uniques/*.lua files. The item data in them belongs to Grinding Gear
Games, as with RePoE's export. Only the current version of each unique is kept: a line marked for an older variant
is left out. Uniques the game data does not know, from gamedata.json, are left out too, and listed when it runs.

Run it again after each patch with an updated checkout and bump "uniquedata.json" in BUNDLED_DATA (soe2/config.py)."""
import difflib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above

VERSION = 2                     # 2: "corruption", the enchantments a Vaal Orb can give its base
MARKUP = re.compile(r"\[([^\]|]+)\|([^\]]+)\]|\[([^\]]+)\]")


RANGE = re.compile(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)")


def plain(text):
    """RePoE's wording markup: "[Armour|Armour]" -> "Armour", "[Physical]" -> "Physical". A range RePoE prints
    backwards, "(20-10)%", is put the right way round."""
    text = MARKUP.sub(lambda m: m.group(2) or m.group(3), str(text))
    return RANGE.sub(lambda m: f"({m.group(1)}-{m.group(2)})" if float(m.group(1)) <= float(m.group(2))
                     else f"({m.group(2)}-{m.group(1)})", text)


def corruption_pool(repoe):
    """(base name -> tags, [(spawn weights, lines)]) from RePoE's export."""
    with open(os.path.join(repoe, "base_items.json"), encoding="utf-8") as f:
        bases = {v["name"]: set(v.get("tags") or []) for v in json.load(f).values()
                 if v.get("domain") == "item" and v.get("release_state") != "unreleased" and v.get("name")}
    with open(os.path.join(repoe, "mods.json"), encoding="utf-8") as f:
        mods = [v for v in json.load(f).values() if v.get("generation_type") == "corrupted" and v.get("domain") == "item"]
    pool = []
    for v in mods:
        lines = [ln.strip() for ln in plain(v.get("text") or "").split("\n") if ln.strip()]
        if lines:
            pool.append((v.get("spawn_weights") or [], lines))
    return bases, pool


def rolls_on(weights, tags):
    """RePoE spawn weights: the first tag the base has decides."""
    for w in weights:
        if w.get("tag") in tags:
            return (w.get("weight") or 0) > 0
    return False
# a PoB file -> the group Mod Lab folds it under, and the group's name for one item
FILES = {
    "amulet": ("jewelry", "Amulets"), "ring": ("jewelry", "Rings"), "belt": ("jewelry", "Belts"),
    "body": ("armour", "Body Armours"), "helmet": ("armour", "Helmets"), "gloves": ("armour", "Gloves"),
    "boots": ("armour", "Boots"), "shield": ("armour", "Shields"), "focus": ("armour", "Foci"),
    # (24 Dec 2026: Path of Building split its shield and staff files)
    "buckler": ("armour", "Shields"), "crestshield": ("armour", "Shields"), "targe": ("armour", "Shields"),
    "towershield": ("armour", "Shields"), "quarterstaff": ("weapon", "Staves"),
    "quiver": ("armour", "Quivers"),
    "axe": ("weapon", "Axes"), "bow": ("weapon", "Bows"), "claw": ("weapon", "Claws"), "crossbow": ("weapon", "Crossbows"),
    "dagger": ("weapon", "Daggers"), "flail": ("weapon", "Flails"), "mace": ("weapon", "Maces"),
    "sceptre": ("weapon", "Sceptres"), "spear": ("weapon", "Spears"), "staff": ("weapon", "Staves"),
    "sword": ("weapon", "Swords"), "talisman": ("weapon", "Talismans"), "wand": ("weapon", "Wands"),
    "jewel": ("jewel", "Jewels"), "flask": ("flask", "Flasks and Charms"), "soulcore": ("other", "Soul Cores"),
}
HEADER = re.compile(r"^(Variant|Selected Variant|Selected Alt Variant(?: \w+)?|Has Alt Variant(?: \w+)?|"
                    r"Allow Duplicate Variants|Implicits|League|Source|Requires|LevelReq|Sockets|Radius|Limited to|"
                    r"Item Level|Quality|Upgrade|Unreleased|Catalyst|Talisman Tier|Charm Slots?|Version|Crafted):\s*\S", re.I)
TAG = re.compile(r"\{[^}]*\}")
BLOCK = re.compile(r"\[\[(.*?)\]\]", re.S)


def _base_names():
    try:
        with open(repo_file(ROOT, "gamedata.json"), encoding="utf-8") as f:
            return set((json.load(f).get("bases") or {}).keys())
    except (OSError, ValueError):
        return set()


BASE_NAMES = _base_names()      # a variant-tagged base line further down the block is the base, not a mod


def parse_block(text):
    """One unique's text -> {"name", "base", "implicit": [...], "explicit": [...]} with only its current lines."""
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if len(lines) < 2:
        return None
    name = lines[0]
    # 21 Dec 2026: PoB marks game versions with "Version: Pre 1.0.0 / Current" and {version:N} on a line, the base
    # line included. Only the current version's base and lines are kept.
    versions_ = [ln.split(":", 1)[1].strip() for ln in lines if ln.startswith("Version:")]
    cur_v = next((i + 1 for i, v in reversed(list(enumerate(versions_))) if v.lower().startswith("current")),
                 len(versions_))

    def this_version(ln):
        m = re.search(r"\{version:([\d,]+)\}", ln)
        return not (m and versions_ and cur_v not in [int(x) for x in m.group(1).split(",") if x])
    k = 1
    bases = []
    while k < len(lines) and not HEADER.match(TAG.sub("", lines[k]).strip()) and \
            (k == 1 or lines[k].startswith("{version:")):
        bases.append(lines[k])
        k += 1
    variants, implicits, mods = [], 0, []
    for ln in lines[k:]:
        bare = TAG.sub("", ln).strip()
        if re.match(r"^Requires\b", bare):
            continue
        if bare in BASE_NAMES and bare != name:
            bases.append(ln)
            continue
        if ln.startswith("Variant:"):
            variants.append(ln.split(":", 1)[1].strip())
            continue
        if ln.startswith("Implicits:"):
            try:
                implicits = int(ln.split(":", 1)[1])
            except ValueError:
                implicits = 0
            continue
        if HEADER.match(bare):
            continue
        if bare in ("Corrupted", "Mirrored", "Unidentified"):
            continue
        mods.append(ln)
    current = next((i + 1 for i, v in reversed(list(enumerate(variants))) if v.lower().startswith("current")),
                   len(variants))

    def this_variant(ln):
        m = re.search(r"\{variant:([\d,]+)\}", ln)
        return not (m and variants and current not in [int(x) for x in m.group(1).split(",") if x])
    base = next((TAG.sub("", b).strip() for b in bases if this_version(b) and this_variant(b)),
                TAG.sub("", lines[1]).strip())
    # variants that are game versions ("Pre 0.2.0", "Current"): only the current one. Variants that are a choice the
    # item rolls, like Mageblood's Legacies: every one, since each is a line that can be on the item
    versions = any(v.lower().startswith(("pre ", "current")) for v in variants)
    imp, exp = [], []
    for i, ln in enumerate(mods):
        m = re.search(r"\{variant:([\d,]+)\}", ln)
        if m and variants and versions and current not in [int(x) for x in m.group(1).split(",") if x]:
            continue
        if not this_version(ln):
            continue
        bare = " ".join(TAG.sub("", ln).split())
        if not bare:
            continue
        into = imp if i < implicits else exp
        if bare[:1].islower() and into:           # the second line of a mod the game shows on two lines
            into[-1] += " " + bare
            continue
        if bare not in into:
            into.append(bare)
    return {"name": name, "base": base, "implicit": imp, "explicit": exp}


def read(pob):
    folder = os.path.join(pob, "src", "Data", "Uniques")
    out = {}
    for fname in sorted(os.listdir(folder)):
        key = fname[:-4] if fname.endswith(".lua") else None
        if key is None:
            continue
        with open(os.path.join(folder, fname), encoding="utf-8") as f:
            text = f.read()
        if key not in FILES:
            if any(parse_block(b) for b in BLOCK.findall(text)):      # its uniques would lose their mods
                raise SystemExit(f"{fname} is a new Path of Building file with uniques in it: add it to FILES")
            continue
        kind, group = FILES[key]
        for block in BLOCK.findall(text):
            u = parse_block(block)
            if u and (u["implicit"] or u["explicit"]):
                out[u["name"]] = dict(u, kind=kind, group=group)
    return out


def known_names():
    path = repo_file(ROOT, "gamedata.json")
    try:
        with open(path, encoding="utf-8") as f:
            return set((json.load(f).get("uniques") or {}).keys())
    except (OSError, ValueError):
        return set()


def repoe_uniques(repoe):
    """{name: RePoE item class} for every unique in RePoE's uniques.json, alternate art left out."""
    path = os.path.join(repoe, "uniques.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    out = {}
    for u in data.values() if isinstance(data, dict) else []:
        name = isinstance(u, dict) and u.get("name")
        if name and not u.get("is_alternate_art") and isinstance(name, str) and len(name) <= 80 \
                and name.isprintable() and _NAME_OK.match(name):
            out.setdefault(name, str(u.get("item_class") or ""))
    return out


_NAME_OK = re.compile(r"^[A-Za-z][A-Za-z0-9 ',.:-]*$")    # a unique's name: letters and a few marks, nothing else
MAX_FROM_REPOE = 150                                      # more name-only rows than this is an accident: the build stops


def respell(got, listed):
    """A Path of Building name one letter off a RePoE name of the same unique takes the game's own spelling, so a
    typo there doesn't make a second, empty row. -> [(old, new)]."""
    out = []
    spare = [n for n in got if n not in listed]
    for name in [n for n in listed if n not in got]:
        close = difflib.get_close_matches(name, spare, n=1, cutoff=0.93)
        if close and abs(len(close[0]) - len(name)) <= 1:
            got[name] = got.pop(close[0])
            spare.remove(close[0])
            out.append((close[0], name))
    return out


# RePoE item classes no Path of Building unique shares yet -> (kind, Mod Lab group)
WEAPON_GROUPS = {"Dagger": ("weapon", "Daggers"), "Sword": ("weapon", "Swords"), "Claw": ("weapon", "Claws"),
                 "Axe": ("weapon", "Axes"), "Mace": ("weapon", "Maces"), "Flail": ("weapon", "Flails")}


def fill_from_repoe(got, listed):
    """Owner, 12 Dec 2026: a unique RePoE lists that Path of Building lacks gets a row of its own, its name and
    group only, marked src "repoe". The group comes from the uniques both list. -> the names added."""
    by_class = {}
    for n, cls in listed.items():
        if n in got:
            by_class.setdefault(cls, []).append((got[n]["kind"], got[n]["group"]))
    pick = {c: max(set(v), key=v.count) for c, v in by_class.items()}
    for c, kg in WEAPON_GROUPS.items():                 # RePoE files some uniques under one word, as Dagger
        pick.setdefault(c, kg)
    added = []
    for n, cls in sorted(listed.items()):
        if n in got:
            continue
        kind, group = pick.get(cls, ("", "Other uniques"))
        got[n] = {"base": "", "kind": kind, "group": group, "implicit": [], "explicit": [], "corruption": [],
                  "src": "repoe"}
        added.append(n)
    return added


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    args = list(argv[1:])
    repoe = None
    if "--repoe" in args:
        i = args.index("--repoe")
        repoe = args[i + 1]
        del args[i:i + 2]
    out_path = args[1] if len(args) > 1 else repo_file(ROOT, "uniquedata.json")
    got = read(args[0])
    for u in got.values():
        u["src"] = "pob"
    listed = repoe_uniques(repoe) if repoe else {}
    if repoe:
        bases, pool = corruption_pool(repoe)
        no_base = []
        for n, u in got.items():
            tags = bases.get(u["base"])
            if tags is None:
                no_base.append(n)
                continue
            lines = []
            for weights, ls in pool:
                if rolls_on(weights, tags):
                    lines += [ln for ln in ls if ln not in lines]
            u["corruption"] = lines
        if no_base:
            print(f"No base in RePoE, so no corruption lines: {len(no_base)}: " + ", ".join(sorted(no_base)[:30]))
    known = known_names() | set(listed)               # RePoE says which uniques exist, as well as the base list
    if known:
        left = sorted(n for n in got if n not in known)
        got = {n: u for n, u in got.items() if n in known}
        if left:
            print(f"Left out, not in gamedata.json: {len(left)}: " + ", ".join(left[:40]) + (" ..." if len(left) > 40 else ""))
        missing = sorted(n for n in known if n not in got)
        if missing:
            print(f"In gamedata.json with no mods here: {len(missing)}: " + ", ".join(missing[:40]))
    for old, new in respell(got, listed):
        print(f"Spelled as the game spells it: {old} -> {new}")
    from_repoe = fill_from_repoe(got, listed)
    if len(from_repoe) > MAX_FROM_REPOE:
        print(f"STOPPED: {len(from_repoe)} name-only uniques from RePoE, more than {MAX_FROM_REPOE}. Nothing written.")
        return 1
    if from_repoe:
        print(f"From RePoE, name only, as Path of Building lacks them: {len(from_repoe)}")
        for n in from_repoe:
            print(f"NEW unique from RePoE, no mod lines yet: {n}")
    # updates never remove: a unique the last file had and the sources no longer list keeps its old entry
    try:
        with open(out_path, encoding="utf-8") as f:
            before = json.load(f).get("uniques") or {}
    except (OSError, ValueError):
        before = {}
    kept = sorted(n for n in before if n not in got)
    for n in kept:
        got[n] = dict(before[n])
    if kept:
        print(f"Kept from the last file, no longer in the sources: {len(kept)}: " + ", ".join(kept))
    data = {"version": VERSION, "source": "Path of Building Community PoE2, MIT license; RePoE for uniques it lacks",
            "uniques": {n: {k: got[n].get(k) or [] if k == "corruption" else got[n].get(k, "pob") if k == "src"
                            else got[n][k]
                            for k in ("base", "kind", "group", "implicit", "explicit", "corruption", "src")}
                        for n in sorted(got, key=str.lower)}}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    lines = sum(len(u["explicit"]) + len(u["implicit"]) for u in data["uniques"].values())
    cor = sum(1 for u in data["uniques"].values() if u["corruption"])
    print(f"Corruption lines on {cor} uniques.")
    print(f"Wrote {out_path}: {len(data['uniques'])} uniques, {lines} lines.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
