"""3.3.0 owner: the game's data frozen at a game version (snapshots/poe2-<version>.json.gz, tools/build_snapshot.py), so
a patch can be shown before and after: uniques, gems and item mods.

  versions()            -> the game versions there are snapshots of, oldest first
  load(version=None)    -> one snapshot (the newest by default), or {}
  history(name)         -> what a unique was before its last change, from the versions Path of Building keeps:
                           ("0.4.0", ["20% increased Block chance", ...]) or None
  compare(old, new)     -> what changed between two snapshots, per unique and per gem
Nothing is looked up while the app runs. A95: the newest snapshot's uniques take the mods poe.ninja's unique lists
show for that league, the lists Wealth already keeps (core/ninjamods.py), so a hand-written source a patch behind
can't hide a change."""
import gzip
import json
import os
import re
import threading

from .names import PASSIVE_GROUPS

_lock = threading.Lock()
_cache = {}
NAME = re.compile(r"^poe2-(.+)\.json\.gz$")


def folder():
    from .config import APP_DIR, RESOURCE_DIR
    for d in (os.path.join(RESOURCE_DIR, "snapshots"), os.path.join(APP_DIR, "snapshots")):
        if os.path.isdir(d):
            return d
    return None


def _all_folders():
    """The shipped snapshots, plus the ones the app downloaded since (soe2/datasync.py) in the data folder."""
    from .config import P
    out = [d for d in (folder(), P("snapshots")) if d and os.path.isdir(d)]
    return list(dict.fromkeys(out))


def _where(v, path=None):
    for d in ([path] if path else _all_folders()):
        if os.path.isfile(os.path.join(d, f"poe2-{v}.json.gz")):
            return d
    return None


_HOTFIX = re.compile(r"^(\d+)([a-z])$", re.I)


def _vkey(v):
    """"0.5.5.10" -> [0, 5, 5, 10]. r223: a hotfix letter is a step after its patch, "0.2.0f" -> [0, 2, 0, 6]."""
    out = []
    for x in re.split(r"[.\-]", v):
        m = _HOTFIX.match(x)
        out += [int(m.group(1)), ord(m.group(2).lower()) - 96] if m else [int(x) if x.isdigit() else x]
    return out


def versions(path=None):
    found = set()
    for d in ([path] if path else _all_folders()):
        if d and os.path.isdir(d):
            found |= {m.group(1) for m in (NAME.match(f) for f in os.listdir(d)) if m}
    return sorted(found, key=_vkey)


def load(version=None, path=None):
    vs = versions(path)
    if not vs:
        return {}
    v = version or vs[-1]
    d = _where(v, path)
    if not d:
        return {}
    with _lock:
        key = (d, v)
        if key not in _cache:
            try:
                with gzip.open(os.path.join(d, f"poe2-{v}.json.gz"), "rt", encoding="utf-8") as f:
                    _cache[key] = json.load(f)
            except (OSError, ValueError):
                _cache[key] = {}
            if path is None and _cache[key].get("gems"):
                drop_off_gems(_cache[key], v)
            if v == vs[-1] and path is None and _cache[key].get("uniques"):
                league_mods(_cache[key], v)
        return _cache[key]


def drop_off_gems(snap, version, off=None):
    """A133: a snapshot's gems without the ones players could no longer get at its patch. The game keeps a retired gem
    in its files, so Compare took Bleed I for a gem 1.0 changed. off: soe2/core/removed.py's off_gems()."""
    from .core import removed
    for n, patch in (removed.off_gems() if off is None else off).items():
        if n in snap["gems"] and (not patch or _vkey(patch) <= _vkey(version)):
            del snap["gems"][n]


def _base_league(name):
    n = str(name or "")
    return n[3:] if n.startswith("HC ") else n


def league_mods(snap, version, prices=None):
    """A95: the snapshot's uniques take the mods of poe.ninja's unique lists when those lists are for this
    version's league. prices: Wealth's saved lists, read from wealth_prices.json when not given. -> how many."""
    from .core import ninjamods
    try:
        if prices is None:
            from .config import load_json
            prices = load_json("wealth_prices.json", {})
        league = label(version).split(" · ")[0]
        if not prices or " · " not in label(version) or _base_league(prices.get("league")) != league:
            return 0
        mods = {}
        for part in (prices.get("parts") or {}).values():
            mods.update((part or {}).get("mods") or {}) if isinstance(part, dict) else None
        return ninjamods.overlay(snap.get("uniques"), mods, snap.get("mods"))
    except Exception:
        from . import buglog
        buglog.caught()
        return 0


def reset():
    """Tests: forget what was read."""
    with _lock:
        _cache.clear()


def history(name, snap=None):
    """The unique's lines before its most recent change: (the patch it changed in, [lines it had then that it no
    longer has]), or None when nothing changed."""
    snap = load() if snap is None else snap
    u = (snap.get("uniques") or {}).get(name)
    vers = (u or {}).get("versions") or {}
    cur = vers.get("Current") or (u or {}).get("explicit")
    olds = [k for k in vers if k.lower().startswith("pre ")]
    if not olds or cur is None:
        return None
    last = max(olds, key=lambda k: _vkey(k[4:].strip()))
    gone = [ln for ln in vers[last] if ln not in cur]
    return (last[4:].strip(), gone) if gone else None


def _lines_diff(a, b):
    a, b = list(a or []), list(b or [])
    return [x for x in b if x not in a], [x for x in a if x not in b]


def compare(old, new):
    """-> {"uniques": {name: {"added": [...], "removed": [...]}, ...}, "gems": {name: {...}}, "new_uniques": [...],
    "gone_uniques": [...], "new_gems": [...], "gone_gems": [...]}. Only what changed is listed."""
    out = {"uniques": {}, "gems": {}}
    ou, nu = old.get("uniques") or {}, new.get("uniques") or {}
    for n in sorted(set(ou) & set(nu)):
        a = (ou[n].get("implicit") or []) + (ou[n].get("explicit") or [])
        b = (nu[n].get("implicit") or []) + (nu[n].get("explicit") or [])
        added, removed = _lines_diff(a, b)
        if added or removed:
            out["uniques"][n] = {"added": added, "removed": removed}
    og, ng = old.get("gems") or {}, new.get("gems") or {}
    for n in sorted(set(og) & set(ng)):
        ch = {}
        if (og[n].get("text") or "") != (ng[n].get("text") or ""):
            ch["text"] = {"before": og[n].get("text") or "", "after": ng[n].get("text") or ""}
        for k in ("first_level", "last_level"):
            added, removed = _lines_diff(og[n].get(k), ng[n].get(k))
            if added or removed:
                ch[k] = {"added": added, "removed": removed}
        if ch:
            out["gems"][n] = ch
    out["new_uniques"], out["gone_uniques"] = sorted(set(nu) - set(ou)), sorted(set(ou) - set(nu))
    out["new_gems"], out["gone_gems"] = sorted(set(ng) - set(og)), sorted(set(og) - set(ng))
    return out


# ---------------------------------------------------------------- 3.3.0 owner: Game Search's "Changed in <patch>"
_NUM = re.compile(r"[+-]?\(-?\d+(?:\.\d+)?[-–]-?\d+(?:\.\d+)?\)|[+-]?\(?\d+(?:\.\d+)?(?:[-–]\d+(?:\.\d+)?)?\)?")
_WAY = {"reduced": "increased", "less": "more"}
_WAYS = re.compile(r"\b(reduced|less)\b")


def _shape(line):
    """A line's words without its numbers. r223: "reduced" reads as "increased" and "less" as "more", so a mod
    whose range crosses zero, "(-20-20)% reduced", matches the rolls on either side of it."""
    s = _NUM.sub("#", str(line)).strip().lower()
    return _WAYS.sub(lambda m: _WAY[m.group(1)], s)


def pair(added, removed):
    """Lines that only changed a number become one "changed" line. -> [("changed", after, before) |
    ("new", line, "") | ("removed", line, "")]."""
    out, left = [], list(removed or [])
    for a in added or []:
        hit = next((r for r in left if _shape(r) == _shape(a)), None)
        if hit is not None:
            left.remove(hit)
            out.append(("changed", a, hit))
        else:
            out.append(("new", a, ""))
    return out + [("removed", r, "") for r in left]


def short(version):
    """"1.0.0.3" -> "1.0", "1.0.1.2" -> "1.0.1"; the category says the patch, not the build. owner, 23 Dec 2026: 1.0.1 is
    a patch of its own, so what it removes is never under "Removed in 1.0"."""
    parts = str(version).split(".")
    third = re.match(r"[1-9]\d*", parts[2]) if len(parts) > 2 else None
    return ".".join(parts[:2] + ([third.group()] if third else []))


def saved_pick(vs=None):
    """The two patches picked in Game Search, [compared with, shown], or None for the newest. A pick of the newest patch
    follows new game data; a pick of an older one stays. "gs_newest" is the newest patch when it was picked."""
    from .config import SETTINGS
    got = SETTINGS.get("gs_compare")
    vs = versions() if vs is None else vs
    if not isinstance(got, list) or len(got) != 2 or not vs or got[1] == vs[-1]:
        return got if isinstance(got, list) else None
    was = SETTINGS.get("gs_newest") or (got[1] if got[1] in vs else None)      # (a pick kept before 3.4.13 has no note)
    return None if was == got[1] else got


def label(version):
    """r75 owner (Old vs New by league and patch): "0.5.5.10" -> "Forbidden Rites · 0.5.5.10" - the league whose
    game version is the longest match (moneymakers.league_history(), A95: with poe.ninja's new leagues); the bare
    version when none matches. Owner, 14 Dec 2026: Standard's patches, 0.1.x, are named for their update, Early Access."""
    v = str(version or "")
    try:
        from .moneymakers import league_history
        hist = league_history()
    except Exception:
        return v
    best = ""
    name = ""
    for lg, gv, update, *_rest in hist:
        if lg == "Standard":
            lg = update
        base = gv[:-2] if gv.endswith(".0") else gv          # ("0.5.0" covers every 0.5.x but 0.5.5)
        if (v == gv or v.startswith(base + ".") or v == base) and len(base) > len(best):
            best, name = base, lg
    return f"{name} · {v}" if name else v


def newest_label(path=None):
    """The game data the app has now, by league and patch ("Forbidden Rites · 0.5.5.10"), or ""."""
    vs = versions(path)
    return label(vs[-1]) if vs else ""


def pick_pair(vs, picked=None):
    """n20261207e: the two versions Game Search compares, older first: the picked pair when both are there, else the
    newest and the last one of the patch before it: a hotfix's snapshot, 1.0.0.5.3 after 1.0.0.2.4, must not empty
    "Removed in 1.0". None with fewer than two versions, or when both picks are the same version."""
    if len(vs) < 2:
        return None
    a, b = (list(picked) + [None, None])[:2] if picked else (None, None)
    if a not in vs or b not in vs:
        before = [v for v in vs[:-1] if v.split(".")[:3] != vs[-1].split(".")[:3]]
        return (before or vs[:-1])[-1], vs[-1]
    if a == b:
        return None
    return tuple(sorted((a, b), key=_vkey))


def pairs(vs, picked=None):
    """The pairs of versions Game Search lists changes for, newest first. After a point patch, 1.0.1, that is two (owner,
    25 Dec 2026: "keep both lists"): what 1.0.1 changed, and what 1.0 did. A pair you picked stays on its own."""
    two = pick_pair(vs, picked)
    if not two:
        return []
    chosen = bool(picked) and all(v in vs for v in list(picked)[:2]) and len(picked) > 1
    first, major = _vkey(two[1]), lambda v: v.split(".")[:2]
    if chosen or len(first) < 3 or not first[2]:
        return [two]
    same = [v for v in vs if major(v) == major(two[1]) and _vkey(v)[2:3] < first[2:3]]
    before = [v for v in vs if major(v) != major(two[1]) and _vkey(v) < first]
    return [two, (before[-1], same[-1])] if same and before else [two]


def unique_kind(u):
    """"Unique Helmet", "Unique Boots": one item of the group, and Boots and Gloves keep their s, as in the game."""
    g = u.get("group") or "Items"
    one = {"Boots": "Boots", "Gloves": "Gloves", "Foci": "Focus", "Staves": "Staff", "Flasks and Charms": "Flask or Charm"}
    return "Unique " + one.get(g, g[:-1] if g.endswith("s") else g)


GEM_KIND = {"active": "Skill Gem", "support": "Support Gem", "spirit": "Spirit Gem"}


def gem_kind(g):
    """The game's word for a gem's type: "active" -> "Skill Gem"."""
    t = g.get("type") or ""
    return GEM_KIND.get(t, t or "Gem")


def change_rows(path=None, picked=None):
    """Game Search rows for what changed between two snapshots, the two newest unless picked: each changed or new
    unique and gem; removed ones are in removed_rows. [] while there is only one snapshot."""
    two = pick_pair(versions(path), picked)
    if not two:
        return []
    ov, nv = two
    old, new = load(ov, path), load(nv, path)
    cmp = compare(old, new)
    group = f"Changed in {short(nv)}"
    lo, ln = label(ov), label(nv)
    rows = []

    def add(name, cls, status, changes):
        text = " ".join(f"{a} {b}" for _k, a, b in changes)
        rows.append({"n": name, "g": group, "c": cls, "k": status.lower(), "t": "", "ln": name.lower(),
                     "lk": status.lower(), "lt": (name + " " + cls + " " + text).lower(), "chg": changes, "chg_status": status,
                     "vs": (ov, nv), "labels": (lo, ln)})
    nu, ng = new.get("uniques") or {}, new.get("gems") or {}
    ou, og = old.get("uniques") or {}, old.get("gems") or {}
    for n, d in cmp["uniques"].items():
        add(n, unique_kind(nu[n]), "Changed", pair(d["added"], d["removed"]))
    for n in cmp["new_uniques"]:
        u = nu[n]
        add(n, unique_kind(u), "New",
            [("new", x, "") for x in (u.get("implicit") or []) + (u.get("explicit") or [])])
    # A51: a gone unique or gem is listed under "Removed in <patch>", not here
    for n, d in cmp["gems"].items():
        ch = []
        if "text" in d:
            ch.append(("changed", d["text"]["after"], d["text"]["before"]))
        for k in ("first_level", "last_level"):
            if k in d:
                ch += pair(d[k]["added"], d[k]["removed"])
        add(n, gem_kind(ng[n]), "Changed", ch)
    for n in cmp["new_gems"]:
        add(n, gem_kind(ng[n]), "New", [("new", ng[n].get("text") or "", "")])
    for c in passive_changes(ov, nv, path):             # owner, 22 Dec 2026: passive history
        add(c["name"], c.get("class") or "", c["status"], _passive_chg(c))
        rows[-1].update(of=c.get("group"), id=c["key"])
    return rows


def passive_history(path=None):
    """The passive history the newest snapshot keeps, tools/build_passhist.py, or {}."""
    vs = versions(path)
    return (load(vs[-1], path).get("passives") or {}) if vs else {}


def passive_changes(old, new, path=None):
    """The passives changed or new after patch old, up to new: soe2/core/passhist.py's changes."""
    from .core import passhist
    vs = versions(path)
    return passhist.changes(passive_history(path), old, new, vs[-1]) if vs else []


def _passive_chg(c):
    """A passive's change as a Changed in row writes it: (kind, now, was)."""
    if c["status"] == "New":
        return [("new", x, "") for x in c["lines"]]
    from .core import patchdiff
    word = {"changed": "changed", "added": "new", "removed": "removed"}
    return [(word[k], b if k != "removed" else a, a if k == "changed" else "")
            for k, a, b in patchdiff.align(c["old"], c["lines"]) if k != "same"]


def removed_group(path=None, picked=None):
    """A51 owner: the name of the "Removed in <patch>" group for the pair Game Search compares, or None."""
    two = pick_pair(versions(path), picked)
    return f"Removed in {short(two[1])}" if two else None


def removed_rows(path=None, picked=None, present=(), gone_rows=()):
    """A51 owner: Game Search rows for what the newer patch removed, each showing its card from the older patch.
    present: every name the current game files have. gone_rows: searchdata rows marked gone, each {"n", "g", "gone"}:
    the ones gone at the newer patch join the group as they are. -> (rows, review list, renamed pairs)"""
    from .core import removed as RM
    two = pick_pair(versions(path), picked)
    if not two:
        return [], [], []
    ov, nv = two
    group, lo, ln = f"Removed in {short(nv)}", label(ov), label(nv)
    names = RM.all_renames(RM.game_data()) if path is None else None    # A133: by the game's ids
    got = RM.removed(load(ov, path), load(nv, path), short(nv), present, names)
    rows, seen = [], set()
    left = {r.get("n") for r in gone_rows}                # A133: a gem renamed, then retired, shows under its new name
    got["review"] = [x for x in got["review"] if x[1] not in left]
    for kind, name, cls, lines in got["rows"]:
        if kind != "mod" and (names or {}).get(name) in left:
            continue
        of = {"unique": "Unique Items", "gem": "Skill Gems", "mod": "Modifiers"}[kind]
        rows.append({"n": name, "g": group, "c": cls, "k": "removed", "t": "", "ln": name.lower(), "lk": "removed",
                     "lt": (name + " " + " ".join(lines)).lower(), "chg": [("removed", "", x) for x in lines],
                     "chg_status": "Removed", "vs": (ov, nv), "labels": (lo, ln), "of": of})
        seen.add(name)
    from .core import passhist
    for c in passhist.gone(passive_history(path), ov, nv, versions(path)[-1]):    # owner, 22 Dec 2026
        rows.append({"n": c["name"], "g": group, "c": c.get("class") or "", "k": "removed", "t": "",
                     "ln": c["name"].lower(), "lk": "removed", "lt": (c["name"] + " " + " ".join(c["lines"])).lower(),
                     "chg": [("removed", "", x) for x in c["lines"]], "chg_status": "Removed", "vs": (ov, nv),
                     "labels": (lo, ln), "of": c.get("group"), "id": c["key"]})
    for r in gone_rows:
        if short(r.get("gone") or "") == short(nv) and r.get("n") not in seen:
            rows.append(dict(r, g=group, of=r.get("g"), _card=None))
            seen.add(r.get("n"))
    return rows, got["review"], got["renamed"]


# ---------------------------------------------------------------- a37: one patch for Game Search, and Compare
GEM_GROUPS = ("Skill Gems", "Support Gems", "Spirit Gems")


def patch_list(path=None):
    """Every patch Game Search can show, newest first: the snapshots, and the patches the uniques' histories and
    the leagues name."""
    from .core import patchdiff
    vs = versions(path)
    if not vs:
        return []
    try:
        from .moneymakers import league_history
        leagues = [gv for _lg, gv, *_r in league_history()]
    except ImportError:
        leagues = []
    return patchdiff.patches(vs, load(vs[-1], path), leagues)


def lines_at(row, patch, path=None):
    """A Game Search row's lines at that patch, or None when there is no data for it there. A unique: from the first
    snapshot at or after the patch, through its history. A gem: from a snapshot of that very patch."""
    from .core import patchdiff
    vs = versions(path)
    if not vs or not patch:
        return None
    name, group = (row or {}).get("n"), (row or {}).get("of") or (row or {}).get("g")    # A51: its own group
    if group == "Unique Items":
        at = next((v for v in vs if _vkey(v) >= _vkey(patch)), None)
        if at is None:
            return None
        # r223: Path of Building's newest record of a unique's past is the one to trust for a patch it changed after;
        # unchanged up to the next snapshot, the unique is as that snapshot has it
        top = (load(vs[-1], path).get("uniques") or {}).get(name)
        if at != vs[-1] and patchdiff.changed_between(top, patch, at):
            return patchdiff.unique_lines_at(top, patch, vs[-1])
        return patchdiff.unique_lines_at((load(at, path).get("uniques") or {}).get(name), patch, at)
    if group in PASSIVE_GROUPS:                        # owner, 22 Dec 2026: from the newest snapshot's history
        from .core import passhist
        return passhist.lines_at(passive_history(path), row.get("id"), row.get("lines"), patch, vs[-1])
    if group in GEM_GROUPS and patch in vs:
        g = (load(patch, path).get("gems") or {}).get(name)
        if g is None:
            return None
        return [x for x in [g.get("text") or ""] + list(g.get("first_level") or []) + list(g.get("last_level") or [])
                if x]
    return None
