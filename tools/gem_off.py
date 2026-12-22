"""Support gems the game can no longer give, and items it renamed, for Game Search. A133, Worm, 22 Dec 2026: Bleed
and Poison supports still showed as current after 1.0 removed them.

Why they showed: a gem the game retires stays in its files, so a check for rows missing from the files never saw it.
What tells them apart: the game's crafting level, the uncut support gem level that makes it. A retired support has
level 0 and no crafting types. Path of Building's Tier is the same number. Lineage supports have level 0 too, but
they drop, so they are left alone. Against Grinding Gear Games' 1.0 patch notes, every support they list as "can no
longer be obtained" has level 0, but for two lineage supports, which soe2/core/removed.py names.

    dead(gems)                      -> names of the supports the game can't give, from RePoE's skill_gems.json
    carry(gems, old, seed, version) -> {"off": {name: patch it went away in, "" when players never had it},
                                        "unsure": [names at level 0 that were never cut: shown, and new ones reported]}
    renamed(before, now, earlier)   -> {"old name|group": new name}: the same game id under a new name

data/gemoff.json is the start of the record, from RePoE's history. Each daily run carries it on in searchdata.json.

    py tools/gem_off.py --history <full clone of RePoE poe2>     rebuild data/gemoff.json
    py tools/gem_off.py --apply                                  mark data/searchdata.json without a full rebuild"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above

GROUP = "Support Gems"
# RePoE's history starts at 0.2.1. 0.2.0's patch notes: "can no longer be engraved in the Gemcutting menu".
EARLIER = {"Shock Siphon": "0.2.0"}
SEED = "gemoff.json"


def gem_name(g):
    return ((g.get("base_item") or {}).get("display_name") or "").strip()


def is_live(g):
    return bool(g.get("crafting_level") or g.get("crafting_types") or g.get("is_lineage"))


def has_words(g):
    """A support with real words may be had some way other than an uncut gem: 0.5.0's patch notes give 7 Kalguuran
    supports "crafted from remnants", all at level 0. So one that was never cut is hidden only without words."""
    return bool(g.get("support_text")) and "DNT" not in g["support_text"]


def dead(gems):
    """A name is dead when every support that carries it is: 1.0 gave three retired gems the name Elemental
    Penetration, beside the new one."""
    live, seen = set(), set()
    for g in gems.values():
        if g.get("gem_type") == "support" and gem_name(g) and "DNT" not in gem_name(g):
            seen.add(gem_name(g))
            if is_live(g):
                live.add(gem_name(g))
    return seen - live


def seed(root=ROOT):
    try:
        with open(repo_file(root, SEED), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"off": {}, "unsure": []}


def carry(gems, old, start, version):
    """old: the searchdata.json before this build. A support that shows in it as current and is dead now went away in
    this version. A dead one it never listed is new to the files: it stays shown until a later run knows more."""
    was_off = {**(start.get("off") or {}), **((old or {}).get("off") or {})}
    was_unsure = set(start.get("unsure") or ()) | set((old or {}).get("unsure") or ())
    gone = (old or {}).get("gone") or {}
    had = {r[0] for r in (old or {}).get("rows") or [] if r[1] == GROUP and f"{r[0]}|{GROUP}" not in gone}
    off, unsure = {}, []
    for n in sorted(dead(gems)):
        if n in was_off:
            off[n] = was_off[n]
        elif n in was_unsure or n not in had:
            unsure.append(n)
        else:
            off[n] = version
    return {"off": off, "unsure": unsure}


def renamed(before, now, earlier=None):
    """before, now: {game id: "name|group"} of the last build and this one. A name that is gone while its id lives on
    under another name was renamed. earlier: the renames already on the list, which stay."""
    have = set(now.values())
    out = dict(earlier or {})
    out.update({k: now[i].split("|")[0] for i, k in before.items()
                if i in now and k not in have and not k.startswith("[DNT")})
    return {k: v for k, v in out.items() if k not in have}


def blank(dropped):
    """The rows the builder leaves out for having no words, by "name|group". The game still has them, so an earlier
    row of theirs stays and is not called gone. dropped: soe2/gamesearch_clean.py's drop_dev_rows() rows."""
    from soe2.gamesearch_clean import is_dev_name
    return sorted({f"{r[0]}|{r[1]}" for r in dropped if not is_dev_name(r[0]) and "DNT" not in r[4]})


def patch_of(text):
    """RePoE wrote Early Access as 4.x until October 2026: 4.3.0.2 is 0.3.0."""
    p = text.strip().split(".")
    return ".".join(["0" if p[0] == "4" else p[0]] + p[1:3])


def from_history(clone):
    """Every version RePoE has of skill_gems.json -> the seed file's data."""
    def git(*a):
        return subprocess.run(["git", "-C", clone, *a], capture_output=True, text=True, check=False).stdout
    seen, live_in, first = [], {}, {}
    gems = {}
    for c in git("log", "--reverse", "--format=%H", "--", "version.txt").split():
        ver, raw = git("show", f"{c}:version.txt").strip(), git("show", f"{c}:data/skill_gems.json")
        if not ver or not raw:
            continue
        gems = json.loads(raw)
        seen.append(patch_of(ver))
        for gid, g in gems.items():
            first.setdefault(gid, len(seen) - 1)
            if is_live(g):
                live_in[gid] = len(seen) - 1
    off, unsure = {}, []
    for n in sorted(dead(gems)):
        ids = [i for i, g in gems.items() if gem_name(g) == n and g.get("gem_type") == "support"]
        last = max((live_in[i] for i in ids if i in live_in), default=None)
        if last is not None:
            off[n] = seen[last + 1]
        elif n not in EARLIER and any(has_words(gems[i]) for i in ids):
            unsure.append(n)
        elif seen[min(first[i] for i in ids)] == seen[-1]:
            unsure.append(n)
        else:
            off[n] = EARLIER.get(n, "")
    return {"source": "RePoE's history of skill_gems.json, " + git("rev-parse", "--short", "HEAD").strip(),
            "off": off, "unsure": unsure}


def rename_seed(clone, old_ref, new_ref):
    """Between two RePoE commits: ({"old name|group": new name}, the newer one's rows with no words)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import tempfile
    import searchdata_repoe as SR

    from soe2.gamesearch_clean import drop_dev_rows

    def ids(ref):
        with tempfile.TemporaryDirectory() as d:
            for f in ("skill_gems", "skills", "uniques", "augments", "mods", "base_items", "keywords"):
                raw = subprocess.run(["git", "-C", clone, "show", f"{ref}:data/{f}.json"], capture_output=True).stdout
                with open(os.path.join(d, f + ".json"), "wb") as out:
                    out.write(raw)
            return SR.names_by_id(d), blank(drop_dev_rows(SR.rows(d)[0])[1])
    (was, _b), (now, empty) = ids(old_ref), ids(new_ref)
    return renamed(was, now), empty


def apply(data, start):
    """Mark a built searchdata.json the way a full build does. Returns the same dict."""
    off, gone = dict(start["off"]), data.setdefault("gone", {})
    never = {f"{n}|{GROUP}" for n, p in off.items() if not p}
    data["rows"] = [r for r in data["rows"] if f"{r[0]}|{r[1]}" not in never]
    have = {f"{r[0]}|{r[1]}" for r in data["rows"]}
    for part in ("gone", "added", "ids"):
        data[part] = {k: v for k, v in (data.get(part) or {}).items() if k not in never}
    for n, p in off.items():
        k = f"{n}|{GROUP}"
        if p and k in have:
            data["gone"][k] = p
            data["added"].pop(k, None)
            data["ids"].pop(k, None)
    for k in start.get("blank") or ():
        data["gone"].pop(k, None)
    data["blank"] = list(start.get("blank") or ())
    data["off"], data["unsure"] = off, list(start.get("unsure") or ())
    data["renamed"] = {k: v for k, v in {**(start.get("renamed") or {}), **(data.get("renamed") or {})}.items()
                       if k in data["gone"]}
    return data


def main(argv):
    path = os.path.join(ROOT, "data", SEED)
    if "--history" in argv:
        clone = argv[argv.index("--history") + 1]
        out = from_history(clone)
        if "--renames" in argv:                          # two commits: the last build before a patch, the first after
            i = argv.index("--renames")
            out["renamed"], out["blank"] = rename_seed(clone, argv[i + 1], argv[i + 2])
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"{SEED}: {len(out['off'])} supports off, {len(out['unsure'])} unsure, "
              f"{len(out.get('renamed') or {})} renames")
    if "--apply" in argv:
        p = repo_file(ROOT, "searchdata.json")
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(apply(data, seed()), f, ensure_ascii=False, separators=(",", ":"))
        print(f"searchdata.json: {len(data['rows'])} rows, {len(data['gone'])} gone, {len(data['renamed'])} renamed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
