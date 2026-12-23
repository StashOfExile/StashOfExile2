"""Add the game's base types from RePoE to gamedata.json, so every base in the game's own files is known.

    py tools/build_gamebases.py <RePoE data folder> [gamedata.json] [--pob <Path of Building PoE2 checkout>]

Owner, 12 Dec 2026: the base list comes from RePoE's export of the game's files and the data job runs this step, so a
patch's new bases arrive without anyone copying Exiled Exchange 2's files by hand. Exiled Exchange 2 still gives
the modifier stats and their trade-site ids, which RePoE doesn't have.

Sources, in order: RePoE first; then Path of Building's base files for a base RePoE lacks; then the last good file,
since a base already in gamedata.json is never removed. Every base records where it came from in "src": "ee2" for
the hand-built list, "repoe" or "pob" for the ones added here.

Updates never remove: a base already in gamedata.json stays as it is, and RePoE's released bases that are missing
are added with their class, group, tags, size and base defences. Classes the game added, Traps and Coin, are added
too, and Claws; the trade site's category for them isn't known here, so Price Checks search them by their base name."""
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_gamedata as BG  # noqa: E402

# RePoE item class id -> the Exiled Exchange 2 category build_gamedata.CLASSES knows it by
SAME_AS_EE2 = {
    "Body Armour": "Body Armour", "Helmet": "Helmet", "Gloves": "Gloves", "Boots": "Boots",
    "Shield": "Shield", "TowerShield": "Shield", "CrestShield": "Shield", "Targe": "Shield",
    "Buckler": "Buckler", "Focus": "Focus", "Quiver": "Quiver", "Ring": "Ring", "Amulet": "Amulet", "Belt": "Belt",
    "LifeFlask": "Flask", "ManaFlask": "Flask", "UtilityFlask": "Charm", "Bow": "Bow", "Crossbow": "Crossbow", "Wand": "Wand",
    "Staff": "Staff", "Warstaff": "Warstaff", "Sceptre": "Sceptre", "Talisman": "Talisman", "Spear": "Spear",
    "Flail": "Flail", "Dagger": "Dagger", "One Hand Axe": "One Hand Axe", "One Hand Mace": "One Hand Mace",
    "One Hand Sword": "One Hand Sword", "Two Hand Axe": "Two Hand Axe", "Two Hand Mace": "Two Hand Mace",
    "Two Hand Sword": "Two Hand Sword",
}
# classes the game added that Exiled Exchange 2 doesn't have: (class id, kind). The "Item Class:" text is RePoE's.
NEW_CLASSES = {"TrapTool": ("trap", "weapon"), "AssassinCoin": ("coin", "jewellery"), "Claw": ("claw", "weapon")}
NEW_PER_BASE = {"coin"}                                   # every coin family is its own group, as rings are
# Path of Building's base "type" -> the RePoE item class id; its subType tells Warstaves from Staves
POB_TYPE = {"Body Armour": "Body Armour", "Helmet": "Helmet", "Gloves": "Gloves", "Boots": "Boots",
            "Shield": "Shield", "Focus": "Focus", "Quiver": "Quiver", "Ring": "Ring", "Amulet": "Amulet",
            "Belt": "Belt", "Bow": "Bow", "Crossbow": "Crossbow", "Wand": "Wand", "Staff": "Staff",
            "Sceptre": "Sceptre", "Talisman": "Talisman", "Spear": "Spear", "Flail": "Flail", "Dagger": "Dagger",
            "One Hand Axe": "One Hand Axe", "One Hand Mace": "One Hand Mace", "One Hand Sword": "One Hand Sword",
            "Two Hand Axe": "Two Hand Axe", "Two Hand Mace": "Two Hand Mace", "Two Hand Sword": "Two Hand Sword",
            "Trap": "TrapTool", "Prospero's Coin": "AssassinCoin", "Claw": "Claw", "Charm": "UtilityFlask"}
_POB_ENTRY = re.compile(r'itemBases\["[^"]*"\]\s*=\s*\{(.*?)\n\}', re.S)
_POB_FIELD = {k: re.compile(r'\b%s\s*=\s*"([^"]*)"' % k) for k in ("name", "type", "subType")}
_POB_TAGS = re.compile(r"\btags\s*=\s*\{([^}]*)\}")
_POB_ARMOUR = re.compile(r"\barmour\s*=\s*\{([^}]*)\}")
_POB_HIDDEN = re.compile(r"\bhidden\s*=\s*true")


def pob_items(text):
    """Path of Building's Bases/*.lua text -> {key: item} in RePoE's shape, for the bases it lists."""
    out = {}
    for i, m in enumerate(_POB_ENTRY.finditer(text or "")):
        body = m.group(1)
        f = {k: (rx.search(body).group(1) if rx.search(body) else None) for k, rx in _POB_FIELD.items()}
        cls = "Warstaff" if f["subType"] == "Warstaff" else POB_TYPE.get(f["type"] or "")
        if not f["name"] or not cls or _POB_HIDDEN.search(body):
            continue                                  # a base Path of Building hides doesn't drop in the game
        tags = re.findall(r"(\w+)\s*=\s*true", (_POB_TAGS.search(body) or [None, ""])[1] or "")
        props = {}
        arm = _POB_ARMOUR.search(body)
        if arm:
            for key, name in (("Armour", "armour"), ("Evasion", "evasion"), ("EnergyShield", "energy_shield")):
                v = re.search(r"\b%s\s*=\s*(\d+)" % key, arm.group(1))
                if v:
                    props[name] = {"min": int(v.group(1)), "max": int(v.group(1))}
        out[f"pob{i}"] = {"name": f["name"], "item_class": cls, "release_state": "released", "tags": tags,
                          "properties": props}
    return out


def read_pob(pob):
    """Every base in a Path of Building PoE2 checkout's src/Data/Bases folder, in RePoE's shape."""
    folder = os.path.join(pob, "src", "Data", "Bases")
    out = {}
    for fn in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if fn.endswith(".lua"):
            with open(os.path.join(folder, fn), encoding="utf-8") as f:
                for k, v in pob_items(f.read()).items():
                    out[f"{fn}:{k}"] = v
    return out


def defences(props):
    """RePoE's base defences -> {"ar": [min, max], ...}, the shape gamedata.json keeps."""
    out = {}
    for key, name in (("ar", "armour"), ("ev", "evasion"), ("es", "energy_shield")):
        v = (props or {}).get(name)
        if isinstance(v, dict) and v.get("max"):
            out[key] = [int(v.get("min") or v["max"]), int(v["max"])]
    return out


def group_of(cid, cname, fam, d):
    """The base's group id and name, by the same rules build_gamedata uses."""
    if cid in BG.PER_BASE or cid in NEW_PER_BASE:
        if cid == "flask":
            kind = "life" if "Life" in fam else "mana"
            return f"flask.{kind}", f"{kind.title()} Flasks"
        return f"{cid}.{re.sub(r'[^a-z0-9]+', '_', fam.lower()).strip('_')}", fam
    if d:
        return f"{cid}.{d}", f"{cname}: {BG.DEFENCE_NAMES[d]}"
    return cid, cname


def add_bases(gd, base_items, item_classes, src="repoe"):
    """Add the released bases that gd lacks, each marked with src. -> the names added, sorted."""
    classes, bases, groups = gd["classes"], gd["bases"], gd["groups"]
    for b in bases.values():
        b.setdefault("src", "ee2")                       # the hand-built list from Exiled Exchange 2
    by_ee2 = {cat: v for cat, v in BG.CLASSES.items()}
    added = []
    for rid, cid_kind in NEW_CLASSES.items():
        cid, kind = cid_kind
        name = (item_classes.get(rid) or {}).get("name") or rid
        classes.setdefault(cid, {"name": name, "trade": None, "kind": kind, "repoe": rid})
    for it in base_items.values():
        name, rcls = it.get("name"), it.get("item_class")
        if not name or it.get("release_state") != "released" or name in bases:
            continue
        if rcls in SAME_AS_EE2:
            cid, _cname, _trade, kind = by_ee2[SAME_AS_EE2[rcls]]
        elif rcls in NEW_CLASSES:
            cid, kind = NEW_CLASSES[rcls]
        else:
            continue
        cname = classes[cid]["name"]
        fam = BG.family(name)
        arm = defences(it.get("properties")) if kind == "armour" else {}
        d = (BG.defence_of(arm) if arm else "none") if kind == "armour" else None
        gid, gname = group_of(cid, cname, fam, d)
        b = {"class": cid, "family": fam, "group": gid, "tags": sorted(set(it.get("tags") or []) - {"default"}),
             "w": it.get("inventory_width"), "h": it.get("inventory_height"), "src": src}
        if d:
            b["defence"] = d
        if arm:
            b["armour"] = arm
        bases[name] = b
        g = groups.setdefault(gid, {"name": gname, "class": cid, "defence": d, "bases": []})
        if name not in g["bases"]:
            g["bases"].append(name)
            g["bases"].sort()
        added.append(name)
    gd["bases"] = dict(sorted(bases.items()))
    gd["groups"] = dict(sorted(groups.items()))
    return sorted(added)


SPLIT_STAT = re.compile(r"^local_weapon_implicit_hidden_%_base_damage_is_(fire|cold|lightning|chaos)$")
ADDED_STAT = re.compile(r"^local_weapon_implicit_hidden_added_(minimum|maximum)_(fire|cold|lightning|chaos)_damage$")


def add_weapon_stats(gd, base_items, mods=None):
    """Every weapon base's own numbers, for The Forge's finished-item stats: physical damage, attacks per second and
    critical hit chance, as the game shows them on a white base. -> how many bases got them."""
    by_name = {}
    for it in base_items.values():
        p = it.get("properties") or {}
        if it.get("name") and p.get("physical_damage_max") and p.get("attack_time"):
            by_name.setdefault(it["name"], (p, it.get("implicits") or []))
    n = 0
    for name, b in gd["bases"].items():
        got = by_name.get(name)
        if not got:
            continue
        p, implicits = got
        w = {"phys": [int(p.get("physical_damage_min") or 0), int(p["physical_damage_max"])],
             "aps": round(1000.0 / p["attack_time"], 4),
             "crit": round((p.get("critical_strike_chance") or 0) / 100.0, 2)}
        split, ele = {}, {}                          # a base whose implicit makes part of its damage an element,
        for imp in implicits:                        # or adds an element's damage of its own
            for st in ((mods or {}).get(imp) or {}).get("stats") or []:
                m = SPLIT_STAT.match(st.get("id") or "")
                if m and st.get("max"):
                    split[m.group(1).title()] = int(st["max"])
                m = ADDED_STAT.match(st.get("id") or "")
                if m:
                    pair = ele.setdefault(m.group(2).title(), [0, 0])
                    pair[0 if m.group(1) == "minimum" else 1] = int(st.get("max") or 0)
        if split:
            w["split"] = split
        ele = {k: v for k, v in ele.items() if v[1]}
        if ele:
            w["ele"] = ele
        b["weapon"] = w
        n += 1
    return n


def game_version(repoe):
    """The game version RePoE's data folder was exported from, or ""."""
    try:
        with open(os.path.join(repoe, "..", "version.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def add_stats(gd, new):
    """A144: what a newer Exiled Exchange 2 list knows and gamedata.json doesn't, added. A wording the app reads today
    keeps its entry and its ids: the lists change how they write a mod, and a swap lost 9 everyday wordings such as
    "# to armour" on 23 Dec 2026. -> (wordings added, ids added)."""
    from soe2.gamedata import norm_mod
    by_text = {}
    for s in gd["stats"]:
        for m in s.get("matchers") or []:
            by_text.setdefault(norm_mod(m["string"]), []).append(s)
    known = {i for s in gd["stats"] for ids in s["trade"].values() for i in ids}
    texts = n_ids = 0
    for s in new["stats"]:
        have = [m for m in s.get("matchers") or [] if norm_mod(m["string"]) in by_text]
        if not have:
            gd["stats"].append(s)
            texts += 1
            continue
        old = by_text[norm_mod(have[0]["string"])]
        if len(old) != 1:
            continue
        for kind, ids in s["trade"].items():
            fresh = [i for i in ids if i not in known]
            if fresh:
                old[0]["trade"][kind] = list(old[0]["trade"].get(kind) or []) + fresh
                known.update(fresh)
                n_ids += len(fresh)
    for part in ("currency", "uniques"):
        for name, v in new[part].items():
            gd[part].setdefault(name, v)
        gd[part] = dict(sorted(gd[part].items()))
    gd["source"]["stats"] = new["source"]["commit"]
    return texts, n_ids


def main(repoe, out, pob=None, ee2=None):
    with open(os.path.join(repoe, "base_items.json"), encoding="utf-8") as f:
        base_items = json.load(f)
    with open(os.path.join(repoe, "item_classes.json"), encoding="utf-8") as f:
        item_classes = json.load(f)
    with open(out, encoding="utf-8") as f:
        gd = json.load(f)
    if ee2:
        fresh = os.path.join(tempfile.mkdtemp(), "gamedata.json")
        BG.main(ee2, fresh)
        with open(fresh, encoding="utf-8") as f:
            texts, n_ids = add_stats(gd, json.load(f))
        print(f"{texts} modifier stats and {n_ids} trade ids added from Exiled Exchange 2")
    added = add_bases(gd, base_items, item_classes, "repoe")
    from_pob = add_bases(gd, read_pob(pob), item_classes, "pob") if pob else []
    mods_file = os.path.join(repoe, "mods.json")
    mods = json.load(open(mods_file, encoding="utf-8")) if os.path.exists(mods_file) else {}
    n_weapons = add_weapon_stats(gd, base_items, mods)
    gd.setdefault("source", {})["bases"] = ("RePoE base_items.json, then Path of Building's bases, where the hand-built "
                                            "Exiled Exchange 2 list lacks a base")
    if game_version(repoe):
        gd["game_version"] = game_version(repoe)      # A144: "generated" is only the day the stats were last built
    n_repoe = len(added)
    added = sorted(added + from_pob)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(gd, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{out}: {n_repoe} bases added from RePoE and {len(from_pob)} from Path of Building, "
          f"{len(gd['bases'])} in all, {n_weapons} with weapon or defence stats")
    for name in added:
        print(f"  new base: {name} ({gd['bases'][name]['class']})")


if __name__ == "__main__":
    args = sys.argv[1:]
    opts = {}
    for flag in ("--pob", "--ee2"):
        if flag in args:
            i = args.index(flag)
            opts[flag[2:]] = args[i + 1]
            del args[i:i + 2]
    main(args[0], args[1] if len(args) > 1 else BG.OUT, opts.get("pob"), opts.get("ee2"))
