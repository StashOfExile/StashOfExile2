"""Owner, 25 Dec 2026: the daily data job compares every mod wording with the trade site's stat list and tells Worm in
Discord about a mismatch, instead of players' apps sending the lines they couldn't match.

    python tools/mod_watch.py [--post] [--stats FILE] [--write-known]

What it compares, with the app's own matching: each mod in gamedata.json (its trade ids must be on the list, or its
wording), and each line of the uniques, tablets, jewels and rune-type items the app shows. The list comes from the
trade site's own data address in ONE request a day, with the project's name and contact, and no second try. A mod that
no search can use, or that the site has never listed, is in tools/mod_watch_known.json; anything new is told. The job
runs it through tools/freshness.py."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import league_watch  # noqa: E402 - after the path setup above

URL = "https://www.pathofexile.com/api/trade2/data/stats"
KNOWN = os.path.join(ROOT, "tools", "mod_watch_known.json")
MOST = 10
FEWEST = 3000                                          # a list shorter than this is not the whole list: say nothing
RANGE = re.compile(r"\((-?[\d.]+)\s*[-–—]\s*-?[\d.]+\)")
# the build data's own notes among a unique's lines: no mod
NOTE = re.compile(r"^(Base Type Id|Selected (Alt )?Version|Has Alt Variant|Variant|League|Source|Implicits):", re.I)


def fetch(get=None):
    """-> (the trade site's stat list, "") or (None, why). One request."""
    try:
        if get is None:
            import requests
            get = requests.get
        r = get(URL, headers={"User-Agent": league_watch.UA}, timeout=30)
        if r.status_code != 200:
            return None, f"the trade site answered {r.status_code}"
        return r.json(), ""
    except Exception as e:                              # no internet, not JSON: a line in the job's log, never a stop
        return None, type(e).__name__


def table_of(data):
    """The site's answer -> ({wording: {group: id}}, every id on it), as engine._load_stats keeps it."""
    from soe2.mods import norm
    table, ids = {}, set()
    for g in data.get("result") or () if isinstance(data, dict) else ():
        for e in g.get("entries") or ():
            table.setdefault(norm(e["text"]), {}).setdefault(g.get("id"), e["id"])
            ids.add(e["id"])
            for o in (e.get("option") or {}).get("options") or ():
                if "#" in e["text"] and o.get("text") is not None:
                    table.setdefault(norm(e["text"].replace("#", str(o["text"]), 1)), {}).setdefault(g.get("id"), e["id"])
    return table, ids


def _load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def _texts(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from _texts(v)
    elif isinstance(o, list):
        for v in o:
            yield from _texts(v)


def lines():
    """Every mod line the app shows for an item -> (where, line)."""
    for name, u in _load("uniquedata.json")["uniques"].items():
        for part in ("implicit", "explicit"):
            for t in u.get(part) or ():
                yield name, t
    lists = _load("modlists.json")
    for kind in ("tablets", "jewels", "waystones", "relics"):
        for t in _texts(lists.get(kind) or {}):
            yield kind, t
    for it in _load("socketdata.json")["items"]:
        for s in it.get("slots") or ():
            yield it["name"], s.get("text") or ""


def mismatches(table, ids, stats=None, said=None):
    """-> {wording: where it is}: what no price check can search for with this list."""
    from soe2.mods import find_stat, norm
    out = {}
    for s in _load("gamedata.json")["stats"] if stats is None else stats:
        have = [i for v in (s.get("trade") or {}).values() for i in v]
        if not any(i in ids or i.split("|")[0] in ids for i in have) and \
                not any(norm(m["string"]) in table for m in s.get("matchers") or ()):
            out[s["ref"].replace("\n", " ")] = "gamedata.json"
    for where, line in lines() if said is None else said:
        for one in line.split("\n"):
            text = RANGE.sub(r"\1", one).strip()
            if text and not NOTE.match(text) and not find_stat(text, (), table, ranged="(" in one)[0]:
                out.setdefault(norm(text), where)
    return out


def known():
    try:
        with open(KNOWN, encoding="utf-8") as f:
            return set(json.load(f)["mods"])
    except (OSError, ValueError, KeyError):
        return set()


def message(new):
    """-> the message for Discord, or "" when every mod matches."""
    if not new:
        return ""
    rows = sorted(new.items())
    more = f"\nand {len(rows) - MOST} more" if len(rows) > MOST else ""
    return ("SoE2, mods the trade site's list doesn't have:\n"
            + "\n".join(f"`{t[:120]}`, {w}" for t, w in rows[:MOST]) + more)


def run(post, data=None):
    why = ""
    if data is None:
        data, why = fetch()
    table, ids = table_of(data)
    if len(ids) < FEWEST:
        print(f"The trade site's list couldn't be read: {why or f'only {len(ids)} mods'}")
        return None
    seen = known()
    new = {t: w for t, w in mismatches(table, ids).items() if t not in seen}
    text = message(new)
    if text and post:
        league_watch.post(text)
    else:
        print(text or f"Every mod matches or is a known one. {len(ids)} on the trade site's list.")
    return new


def main(argv):
    data = None
    if "--stats" in argv:
        with open(argv[argv.index("--stats") + 1], encoding="utf-8") as f:
            data = json.load(f)
    if "--write-known" in argv:                         # by hand, after a look at each one
        table, ids = table_of(data if data is not None else fetch()[0])
        if len(ids) < FEWEST:
            return 1
        with open(KNOWN, "w", encoding="utf-8") as f:
            json.dump({"what": "Mods the trade site has no filter for, looked at by hand. tools/mod_watch.py",
                       "mods": sorted(mismatches(table, ids))}, f, ensure_ascii=False, indent=0)
            f.write("\n")
        return 0
    run("--post" in argv, data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
