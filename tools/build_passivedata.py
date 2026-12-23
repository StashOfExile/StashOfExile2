"""Build data/passivedata.json, A125: every passive tree node that has stats, from Path of Building PoE2's tree.

    py tools/build_passivedata.py <Path of Building PoE2 checkout, or a tree.json> [out file]

With a checkout it reads the newest src/TreeData/<n_n>/tree.json. The file is a build input: tools/build_gamedb.py
turns it into Game Search rows, through tools/gamedb_passives.py. It stays in the project and is never packed.
Generated: never edit it by hand. PoB PoE2 is MIT; credit in CREDITS.md.

What is kept: notables, keystones, small passives, ascendancy nodes and campaign reward nodes. What is left out:
masteries, which are a picture with no stats, jewel sockets and the class start nodes.
Each record holds the node's kind, stats, class and ascendancy, and how it is reached: hidden behind an ascendancy
node such as Oracle's The Unseen Path, needs one of some nodes, a pick at a choice node, or a choice of a node."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above

SCHEMA = 1
KINDS = ("passive", "notable", "keystone", "campaign", "asc_start", "asc_notable", "asc_passive")


def kind_of(n):
    """The node's kind, or None for a node left out."""
    if not n.get("name") or n.get("isOnlyImage") or n.get("isJewelSocket") or n.get("classesStart"):
        return None
    if n.get("ascendancyName"):
        if n.get("isAscendancyStart"):
            return "asc_start"
        return "asc_notable" if n.get("isNotable") else "asc_passive"
    if n.get("isKeystone"):
        return "keystone"
    if n.get("isQuestReward"):
        return "campaign"
    return "notable" if n.get("isNotable") else "passive"


def one_line(text):
    return " ".join(str(text or "").replace("\\n", " ").split())


def lines(stats):
    return [one_line(s) for s in stats or () if one_line(s)]


def class_of_asc(tree):
    """{ascendancy: class} from the tree's class list."""
    return {a["name"]: c["name"] for c in tree.get("classes") or () for a in c.get("ascendancies") or ()}


def choice_parent(nid, n, nodes):
    """The multiple-choice node an option node is a choice of: one it connects to, else the one of its ascendancy
    whose id names it, else the only one of its ascendancy."""
    for c in n.get("connections") or ():
        p = nodes.get(str(c.get("id")))
        if p and p.get("isMultipleChoice"):
            return p
    same = [p for p in nodes.values() if p.get("isMultipleChoice") and p.get("ascendancyName") == n.get("ascendancyName")]
    sid = str(n.get("stringId") or "")
    for p in same:
        stem = str(p.get("stringId") or "").split("_Choice")[0]
        if stem and sid.startswith(stem):
            return p
    return same[0] if len(same) == 1 else None


def reached(rec, n, nodes, by_class):
    """How the node is reached, onto rec."""
    uc = n.get("unlockConstraint") or {}
    need = [one_line((nodes.get(str(i)) or {}).get("name")) or str(i) for i in uc.get("nodes") or ()]
    if uc.get("ascendancy"):
        rec["hidden"] = {"node": ", ".join(need), "class": by_class.get(uc["ascendancy"], ""), "asc": uc["ascendancy"]}
    elif need:
        rec["needs"] = need
    vr = n.get("variantRequirement") or {}
    if vr.get("nodeId") is not None:
        parent = nodes.get(str(vr["nodeId"])) or {}
        pick = next((o.get("name") for o in parent.get("options") or () if isinstance(o, dict)
                     and o.get("effectId") == vr.get("effectId")), None) if vr.get("effectId") is not None else None
        if pick:
            rec["pick"] = [one_line(pick), one_line(parent.get("name"))]
        else:
            rec["needs"] = [one_line(parent.get("name")) or str(vr["nodeId"])]
    if n.get("isMultipleChoiceOption"):
        p = choice_parent(str(n.get("skill")), n, nodes)
        if p:
            rec["choice_of"] = one_line(p.get("name"))


def options(rec, n, by_class):
    """Choice options and class variants, onto rec."""
    opts = n.get("options")
    if isinstance(opts, list):
        out = [{"name": one_line(o["name"]), "stats": lines(o.get("stats"))} for o in opts
               if isinstance(o, dict) and one_line(o.get("name"))]
        if out:
            rec["options"] = out
    elif isinstance(opts, dict):
        for who, o in sorted(opts.items()):
            if not isinstance(o, dict):
                continue
            if "stats" not in o and "name" not in o:
                if who in by_class:                         # a second ascendancy shares the node: Abyssal Lich
                    rec.setdefault("asc_also", []).append(who)
                continue
            rec.setdefault("variants", {})[who] = {"name": one_line(o.get("name") or n.get("name")),
                                                   "stats": lines(o.get("stats", n.get("stats")))}


def record(nid, n, nodes, by_class):
    k = kind_of(n)
    if k is None:
        return None
    rec = {"id": int(nid), "name": one_line(n["name"]), "kind": k, "stats": lines(n.get("stats"))}
    if n.get("ascendancyName"):
        rec["asc"] = n["ascendancyName"]
        rec["class"] = by_class.get(n["ascendancyName"], "")
    reached(rec, n, nodes, by_class)
    options(rec, n, by_class)
    if n.get("recipe"):
        rec["recipe"] = [one_line(x) for x in n["recipe"]]
    text = n.get("flavourText")                     # game text: PoB's key
    if text:
        rec["flavor"] = one_line(text)
    return rec


def links(kept, nodes):
    """Onto each kept record: how many nodes it reveals, masteries included, and the option nodes it is a choice of."""
    reveals, choices = {}, {}
    for n in nodes.values():
        uc = n.get("unlockConstraint") or {}
        if uc.get("ascendancy"):
            for i in uc.get("nodes") or ():
                reveals[int(i)] = reveals.get(int(i), 0) + 1
    for r in kept:
        if r.get("choice_of"):
            choices.setdefault((r.get("asc"), r["choice_of"]), []).append(r["name"])
    for r in kept:
        if r["id"] in reveals:
            r["reveals"] = reveals[r["id"]]
        if (r.get("asc"), r["name"]) in choices and not r.get("options"):
            r["choices"] = choices[(r.get("asc"), r["name"])]


def counts(nodes, kept):
    hid = [n for n in nodes.values() if (n.get("unlockConstraint") or {}).get("ascendancy")]
    return {"kinds": {k: sum(1 for r in kept if r["kind"] == k) for k in KINDS},
            "mastery": sum(1 for n in nodes.values() if n.get("isOnlyImage")),
            "hidden": len(hid), "hidden_mastery": sum(1 for n in hid if n.get("isOnlyImage"))}


def build(tree, folder, source=""):
    """tree: PoB's tree.json as read; folder: its TreeData folder name, such as 1_0. -> passivedata.json's data."""
    nodes = {str(k): v for k, v in (tree.get("nodes") or {}).items() if isinstance(v, dict)}
    by_class = class_of_asc(tree)
    kept = [r for r in (record(k, v, nodes, by_class) for k, v in sorted(nodes.items(), key=lambda kv: int(kv[0])
                                                                         if kv[0].isdigit() else 0)) if r]
    links(kept, nodes)
    classes = {c["name"]: [a["name"] for a in c.get("ascendancies") or ()] for c in tree.get("classes") or ()}
    return {"version": SCHEMA, "tree": folder, "game_version": folder.replace("_", "."),
            "source": source or f"Path of Building PoE2 src/TreeData/{folder}/tree.json",
            "classes": classes, "counts": counts(nodes, kept), "nodes": kept}


def tree_path(arg):
    if os.path.isfile(arg):
        return arg
    from update_game_data import newest_tree
    return newest_tree(arg)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return 2
    path = tree_path(argv[0])
    if not path:
        print(f"no src/TreeData/*/tree.json under {argv[0]}")
        return 1
    out = argv[1] if len(argv) > 1 else repo_file(ROOT, "passivedata.json")
    with open(path, encoding="utf-8-sig") as f:
        data = build(json.load(f), os.path.basename(os.path.dirname(os.path.abspath(path))))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"passivedata.json: {len(data['nodes'])} nodes from tree {data['tree']}, {data['counts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
