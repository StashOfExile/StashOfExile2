"""The SoE2 Roadmap's Map: one count, every item at home, every page with features.

Fails when:
  * tools/feature_map.json is out of date with the code: run python tools/build_feature_map.py
  * a page of the app has no features in it, or a feature's parent tab is not on its page
  * a feature key Roadmap items carry, tools/build_feature_map.py ROADMAP_KEYS, is not on the map exactly once
  * with --items FILE, a Roadmap snapshot: an item's feature key is not on the map, or the status branches don't add
    up to the whole list. It prints each branch's count, the numbers the top bar and the Map both show.
  * with --page DIR, the Roadmap artifact's files: index.html or tree.html doesn't count with counts.js, or the Map
    still has a catch-all branch
The same rules run inside the page on every change: counts.js selfTest, shown beside the item count.
Run: python tools/check_roadmap_counts.py [--items roadmap.json] [--page DIR]"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_feature_map as B   # noqa: E402

# the statuses in the top bar's order; any other status is its own branch, by its own name
STATUSES = ["New", "Backlog", "Up Next", "In Progress", "Testing", "Built, after 1.0", "Needs You", "Recently Completed",
            "Shipped", "Parked", "Won't Do", "Duplicates"]


def map_problems(m):
    out = []
    keys = collections.Counter()
    for p in m["pages"]:
        if not p["features"]:
            out.append(f"page {p['t']}: no features")
        if p["self"]:
            keys[p["self"]] += 1
        for f in p["features"]:
            keys[f["key"]] += 1
    for p in m["pages"]:
        own = {f["key"] for f in p["features"]}
        out += [f"page {p['t']}: {f['key']} has parent {f['parent']}, not a feature of the page" for f in p["features"]
                if f.get("parent") and f["parent"] not in own]
    out += [f"feature key {k}: on the map {n} times" for k, n in keys.items() if n > 1]
    out += [f"Roadmap key {k}: not on the map" for k in B.ROADMAP_KEYS if not keys[k]]
    out += [f"alias {a}: points at {k}, not on the map" for a, k in m.get("aliases", {}).items() if not keys[k]]
    return out


def branches(items):
    """{status: count} in the top bar's order, unknown statuses after, by name."""
    c = collections.Counter(str(it.get("status", "")) for it in items)
    order = STATUSES + sorted(s for s in c if s not in STATUSES)
    return {s: c.get(s, 0) for s in order}


def load_items(path):
    """A list of items: a JSON array, or one JSON object a line; an object with a data field is unwrapped."""
    text = open(path, encoding="utf-8").read().strip()
    rows = json.loads(text) if text.startswith("[") else [json.loads(x) for x in text.splitlines() if x.strip()]
    return [dict(r.get("data", r), id=r.get("id")) for r in rows]


def item_problems(items, m):
    known = {p["self"] for p in m["pages"] if p["self"]} | {f["key"] for p in m["pages"] for f in p["features"]} | \
        set(m.get("aliases", {})) | set(m.get("no_page", {}))
    out = [f"item {it.get('id')}: feature {it['feature']} is not on the map" for it in items
           if it.get("feature") and it["feature"] not in known]
    b = branches(items)
    if sum(b.values()) != len(items):
        out.append(f"branches add up to {sum(b.values())}, the list has {len(items)}")
    return out


def page_problems(folder):
    out = []
    read = lambda n: open(os.path.join(folder, n), encoding="utf-8").read() if os.path.exists(os.path.join(folder, n)) else ""
    counts, index, tree = read("counts.js"), read("index.html"), read("tree.html")
    if "function branches(" not in counts or "function selfTest(" not in counts:
        out.append("counts.js: no branches or selfTest")
    for name, src in (("index.html", index), ("tree.html", tree)):
        if 'src="counts.js"' not in src or "SOE2C.branches(" not in src:
            out.append(f"{name}: doesn't count with counts.js")
        if 'fetch("feature_map.json")' not in src:
            out.append(f"{name}: doesn't load feature_map.json")
    if "Unsorted" in tree or "rm-unsorted" in tree:
        out.append("tree.html: a catch-all branch")
    if "SOE2C.subscribe(" not in index:
        out.append("index.html: no live subscription")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", help="a Roadmap snapshot: JSON array or one object a line")
    ap.add_argument("--page", help="a folder with the Roadmap artifact's index.html, tree.html and counts.js")
    a = ap.parse_args(argv)
    bad = []
    if not os.path.exists(B.OUT):
        bad.append("tools/feature_map.json is missing: run python tools/build_feature_map.py")
        m = B.build()
    else:
        m = json.load(open(B.OUT, encoding="utf-8"))
        if B.dump(B.build()) != open(B.OUT, encoding="utf-8").read():
            bad.append("tools/feature_map.json is out of date: run python tools/build_feature_map.py")
    bad += map_problems(m)
    if a.items:
        items = load_items(a.items)
        bad += item_problems(items, m)
        for s, n in branches(items).items():
            print(f"{s}: {n}")
        print(f"All: {len(items)}")
    if a.page:
        bad += page_problems(a.page)
    for b in bad:
        print("check_roadmap_counts:", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
