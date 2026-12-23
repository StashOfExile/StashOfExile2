"""3.3.0 owner: freeze the game's data as it is today, so the next patch (PoE2 1.0) can be shown before and after.

    py tools/build_snapshot.py <RePoE poe2 data folder> <Path of Building PoE2 checkout> [snapshots folder]

Writes snapshots/poe2-<game version>.json.gz: every unique with its current lines and every older version Path of Building
keeps ("Pre 0.4.0" and the like), every skill, spirit and support gem with its text and its stats at its first and last
level, and every item modifier with its kind (prefix, suffix, corrupted, desecrated, essence, unique ...). Sources: RePoE's
PoE2 export and Path of Building Community PoE2, both MIT, see THIRD_PARTY_NOTICES.txt; the game data belongs to
Grinding Gear Games. A snapshot is never changed once made: a new game version gets a new file. One exception, r223:

    py tools/build_snapshot.py --uniques snapshots/poe2-<version>.json.gz <Path of Building PoE2 checkout>

takes the snapshot's uniques from a newer checkout, only when that checkout's current uniques are for the snapshot's
own patch, for a snapshot made while Path of Building was a patch behind. tools/build_passhist.py adds the newest
snapshot's passive history the same way, owner 22 Dec 2026.

soe2/gamesnap.py reads them and compares two of them."""
import datetime
import gzip
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_uniquedata as BU  # noqa: E402

SNAP_VERSION = 1
ITEM_KINDS = ("prefix", "suffix", "corrupted", "desecrated", "essence", "unique")
TAG = re.compile(r"\{[^}]*\}")


def git_head(path):
    try:
        return subprocess.run(["git", "-C", path, "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def game_version(repoe_data):
    for name in ("version.txt", "exported-version.txt"):
        p = os.path.join(os.path.dirname(os.path.abspath(repoe_data)), name)
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                v = f.read().split()
            if v:
                return v[0]
    return "unknown"


def _tagged(ln, kind, i):
    m = re.search(r"\{" + kind + r":([\d,]+)\}", ln)
    return not m or i in [int(x) for x in m.group(1).split(",") if x]


def unique_versions(block):
    """Every version Path of Building keeps of one unique: {"Pre 0.4.0": [lines], "Current": [lines]}.

    r223: Path of Building writes game versions two ways: "Version: Pre 0.2.0" with {version:N} on a line, and the
    older "Variant: Pre 0.2.0" with {variant:N}. With Version lines, Variant lines are choices the item rolls, so
    each is kept. Base lines and source notes are not mods, and a mod the game shows on two lines is one line."""
    lines = [ln.strip() for ln in block.strip().splitlines() if ln.strip()]
    if len(lines) < 2:
        return {}
    variants, vers, mods, implicits = [], [], [], 0
    start = 1                                         # the base, or Version lines before it, as in Oaksworn
    if not BU.HEADER.match(TAG.sub("", lines[1]).strip()):
        start = 2
        while start < len(lines) and lines[start].startswith("{version:") and \
                not BU.HEADER.match(TAG.sub("", lines[start]).strip()):
            start += 1                                # each version's base, as build_uniquedata reads them
    for ln in lines[start:]:
        bare = TAG.sub("", ln).strip()
        if ln.startswith("Variant:"):
            variants.append(ln.split(":", 1)[1].strip())
        elif ln.startswith("Version:"):
            vers.append(ln.split(":", 1)[1].strip())
        elif ln.startswith("Implicits:"):
            implicits = int(ln.split(":", 1)[1]) if ln.split(":", 1)[1].strip().isdigit() else 0
        elif BU.HEADER.match(bare) or bare in ("Corrupted", "Mirrored", "Unidentified") or (
                bare in BU.BASE_NAMES and bare != lines[0]) or re.match(r"^Requires\b", bare):
            continue
        else:
            mods.append(ln)
    if vers:
        names, kind = vers, "version"
    elif any(v.lower().startswith(("pre ", "current")) for v in variants):
        names, kind = variants, "variant"
    else:
        return {}
    out = {}
    for i, v in enumerate(names, 1):
        imp, exp = [], []
        for k, ln in enumerate(mods):
            bare = " ".join(TAG.sub("", ln).split())
            if not bare or not _tagged(ln, kind, i):
                continue
            into = imp if k < implicits else exp
            if bare[:1].islower() and into:           # the second line of a mod the game shows on two lines
                into[-1] += " " + bare
            elif bare not in into:
                into.append(bare)
        out[v] = imp + exp
    return out


def uniques(pob, repoe):
    current = BU.read(pob)
    bases, pool = BU.corruption_pool(repoe)
    history = pob_history(pob)
    out = {}
    for n, u in current.items():
        tags = bases.get(u["base"]) or set()
        cor = []
        for weights, ls in pool:
            if tags and BU.rolls_on(weights, tags):
                cor += [ln for ln in ls if ln not in cor]
        out[n] = {"base": u["base"], "group": u["group"], "implicit": u["implicit"], "explicit": u["explicit"],
                  "corruption": cor, "versions": history.get(n, {})}
    return out


def gems(repoe):
    with open(os.path.join(repoe, "skill_gems.json"), encoding="utf-8") as f:
        g = json.load(f)
    with open(os.path.join(repoe, "skills.json"), encoding="utf-8") as f:
        sk = json.load(f)
    out = {}
    for v in g.values():
        name = ((v.get("base_item") or {}).get("display_name") or "").strip()
        if not name or (v.get("base_item") or {}).get("release_state") == "unreleased":
            continue
        desc, first, last = "", [], []
        for sid in v.get("grants_skills") or []:
            s = sk.get(sid) or {}
            desc = desc or BU.plain((s.get("active_skill") or {}).get("description") or "")
            for st in s.get("stat_sets") or []:
                static = list(((st.get("static") or {}).get("stat_text") or {}).values())
                levels = st.get("per_level") or {}
                keys = sorted(levels, key=lambda x: int(x)) if levels else []
                lo = list(((levels.get(keys[0]) or {}).get("stat_text") or {}).values()) if keys else []
                hi = list(((levels.get(keys[-1]) or {}).get("stat_text") or {}).values()) if keys else []
                first += [BU.plain(t) for t in static + lo if t]
                last += [BU.plain(t) for t in static + hi if t]
        out[name] = {"type": v.get("gem_type") or "", "lineage": bool(v.get("is_lineage")),
                     "tags": [t for t in v.get("tags") or [] if t != "grants_active_skill"],
                     "text": BU.plain(v.get("support_text") or desc or ""),
                     "first_level": list(dict.fromkeys(first)), "last_level": list(dict.fromkeys(last))}
    return out


def mods(repoe):
    with open(os.path.join(repoe, "mods.json"), encoding="utf-8") as f:
        m = json.load(f)
    out = {}
    for mid, v in m.items():
        kind = v.get("generation_type")
        if v.get("domain") not in ("item", "desecrated", "flask") or kind not in ITEM_KINDS or not v.get("text"):
            continue
        out[mid] = {"kind": kind, "text": BU.plain(v["text"]), "level": v.get("required_level") or 0,
                    "groups": v.get("groups") or [],
                    "tags": sorted({w["tag"] for w in v.get("spawn_weights") or [] if w.get("weight")})}
    return out


def _pre_keys(history):
    out = []
    for vers in history.values():
        for k in vers:
            m = re.match(r"^Pre (\d+(?:\.\d+)*[a-z]?)(?!\w)", k, re.I)
            if m:
                out.append(m.group(1).rstrip(".").lower())
    return out


def _vkey(v):
    sys.path.insert(0, ROOT)
    from soe2.gamesnap import _vkey as key
    return key(v)


def pob_history(pob):
    """{unique name: its versions} from a Path of Building checkout."""
    folder = os.path.join(pob, "src", "Data", "Uniques")
    out = {}
    for fname in sorted(os.listdir(folder)):
        if fname.endswith(".lua"):
            with open(os.path.join(folder, fname), encoding="utf-8") as f:
                for block in BU.BLOCK.findall(f.read()):
                    name = block.strip().splitlines()[0].strip() if block.strip() else ""
                    v = unique_versions(block)
                    if name and v:
                        out[name] = v
    return out


def refresh_uniques(path, pob, corruption=None):
    """r223: Path of Building can be a patch behind when a snapshot is made: at 1.0.0.2.4 it still had 0.5's uniques.
    This takes a snapshot's uniques, lines and history, from a newer checkout whose current lines are for the
    snapshot's own patch; RePoE's gems and mods stay as made. A unique the checkout lacks stays and is marked
    "pob_gone". corruption: {name: lines} for a unique new to the snapshot. Nothing is written when no unique
    changed, so the daily data run opens no pull request for it. -> (changed, new, gone) or None."""
    snap = read_saved(path)
    ver = snap.get("game_version") or ""
    hist = pob_history(pob)
    pres = _pre_keys(hist)
    if not snap.get("uniques") or (pres and _vkey(max(pres, key=_vkey)) > _vkey(ver)):
        return None
    current = BU.read(pob)
    us, changed, new = snap["uniques"], 0, 0
    for n, u in current.items():
        old = us.get(n)
        fresh = {"base": u["base"], "group": u["group"], "implicit": u["implicit"], "explicit": u["explicit"],
                 "corruption": (old or {}).get("corruption") or list((corruption or {}).get(n) or []),
                 "versions": hist.get(n, {})}
        if old is None:
            new += 1
        elif old != fresh:                            # a unique back in the checkout loses its mark too
            changed += 1
        us[n] = fresh
    gone = [n for n in us if n not in current]
    marked = [n for n in gone if not us[n].get("pob_gone")]
    for n in marked:
        us[n]["pob_gone"] = True
    if not (changed or new or marked):
        return changed, new, gone
    snap["sources"] = dict(snap.get("sources") or {}, pob=git_head(pob))
    snap["uniques_made"] = datetime.date.today().isoformat()
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return changed, new, gone


def _refresh_main(argv):
    """py tools/build_snapshot.py --uniques <snapshot .json.gz> <Path of Building PoE2 checkout>"""
    if len(argv) < 4:
        print(_refresh_main.__doc__)
        return 2
    try:
        with open(os.path.join(ROOT, "data", "uniquedata.json"), encoding="utf-8") as f:
            cor = {n: u.get("corruption") or [] for n, u in (json.load(f).get("uniques") or {}).items()}
    except (OSError, ValueError):
        cor = {}
    got = refresh_uniques(argv[2], argv[3], cor)
    if got is None:
        print(f"{argv[2]}: kept. The checkout's current uniques are for a newer patch, or the snapshot has none.")
        return 1
    print(f"Wrote {argv[2]}: {got[0]} uniques changed, {got[1]} new, {len(got[2])} the checkout lacks: "
          + ", ".join(got[2]))
    return 0


def main(argv):
    if len(argv) > 1 and argv[1] == "--uniques":
        return _refresh_main(argv)
    if len(argv) < 3:
        print(__doc__)
        return 2
    repoe, pob = argv[1], argv[2]
    folder = argv[3] if len(argv) > 3 else os.path.join(ROOT, "snapshots")
    ver = game_version(repoe)
    snap = {"snapshot": SNAP_VERSION, "game_version": ver, "made": datetime.date.today().isoformat(),
            "sources": {"repoe": git_head(os.path.dirname(os.path.abspath(repoe))), "pob": git_head(pob)},
            "uniques": uniques(pob, repoe), "gems": gems(repoe), "mods": mods(repoe)}
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"poe2-{ver}.json.gz")
    replaced = ""
    if os.path.exists(path):
        old = read_saved(path)
        if not stale(old, snap):
            print(f"{path} exists already. A snapshot is never changed: delete it by hand to make it again.")
            return 1
        replaced = f" Replaced the one made from RePoE {(old.get('sources') or {}).get('repoe')}: its data differed."
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(f"Wrote {path}: {len(snap['uniques'])} uniques, {len(snap['gems'])} gems, {len(snap['mods'])} mods, "
          f"{os.path.getsize(path) // 1024} KB.{replaced}")
    return 0


def read_saved(path):
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, EOFError):
        return {}


def stale(old, new):
    """True when a saved snapshot of this version came from another RePoE commit and holds other data.

    RePoE can tag a version before it exports it: a snapshot made then holds the last version's data under the new
    name. A snapshot from the same commit, or with the same data, is never changed."""
    if not old:
        return True
    if (old.get("sources") or {}).get("repoe") == new["sources"]["repoe"]:
        return False
    return any(old.get(k) != new.get(k) for k in ("uniques", "gems", "mods"))


if __name__ == "__main__":
    sys.exit(main(sys.argv))
