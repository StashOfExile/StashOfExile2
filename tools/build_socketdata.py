"""Build data/socketdata.json: every rune, soul core, idol and other socketable, with what it adds in each kind of
gear, from the RePoE export of Path of Exile 2's game files: augments.json for the effects, base_items.json for the
names.

    py tools/build_socketdata.py <RePoE poe2 data folder> [out file]

The file is a build input: tools/build_gamedb.py turns it into Game Search rows, through tools/gamedb_socketables.py.
It stays in the project and is never packed. Generated: never edit it by hand. RePoE is credited in CREDITS.md; the
data belongs to Grinding Gear Games. Each slot's text is written the way searchdata.json writes it, so The Forge
reads the same lines from either file."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
from build_atlastrees import version  # noqa: E402 - after the path setup above
from searchdata_repoe import clean  # noqa: E402 - after the path setup above

SCHEMA = 1
SOURCE = "RePoE export of Path of Exile 2, augments.json and base_items.json"


def joined(texts, sep=" "):
    return sep.join(t for t in (clean(x) for x in texts or ()) if t)


def record(bid, a, b):
    raw = str((b or {}).get("name") or "")
    name = clean(raw)
    if not name or raw.startswith("[DNT") or (b or {}).get("release_state") == "unreleased":
        return None
    slots = []
    for slot, c in (a.get("categories") or {}).items():
        text, bonded = joined(c.get("stat_text")), joined(c.get("bonded_stat_text"), " / ")
        if text or bonded:
            slots.append({"slot": clean(slot), "text": text, "bonded": bonded})
    if not slots:
        return None
    level = a.get("required_level") or ((b or {}).get("requirements") or {}).get("level")
    return {"id": bid, "name": name, "kind": clean(a.get("type_name")) or clean(a.get("type_id")),
            "level": level or 0, "limit": clean(a.get("limit")), "slots": slots}


def build(augments, bases, ver="", source=SOURCE):
    """augments.json and base_items.json as read. -> socketdata.json's data."""
    recs = [r for r in (record(k, v, bases.get(k)) for k, v in sorted(augments.items()) if isinstance(v, dict)) if r]
    recs.sort(key=lambda r: (r["kind"], r["name"].lower(), r["id"]))
    kinds = sorted({r["kind"] for r in recs})
    return {"version": SCHEMA, "game_version": ver or "?", "source": source,
            "counts": {"source": len(augments), "kept": len(recs), "kinds": {k: sum(1 for r in recs if r["kind"] == k)
                                                                             for k in kinds},
                       "bonded": sum(1 for r in recs for s in r["slots"] if s["bonded"])},
            "items": recs}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return 2
    paths = [os.path.join(argv[0], n) for n in ("augments.json", "base_items.json")]
    if not all(os.path.isfile(p) for p in paths):
        print(f"no augments.json and base_items.json under {argv[0]}")
        return 1
    out = argv[1] if len(argv) > 1 else repo_file(ROOT, "socketdata.json")
    loaded = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            loaded.append(json.load(f))
    data = build(loaded[0], loaded[1], version(argv[0]))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"socketdata.json: {len(data['items'])} socketables, game version {data['game_version']}, {data['counts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
