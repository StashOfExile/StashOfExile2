"""One command for a new patch: rebuild every game data file from the sources, keep what the new files leave out,
save the patch's snapshot, and ship the changed files.

    py tools/update_game_data.py --repoe <RePoE poe2/data> --pob <Path of Building PoE2> [--ee2 <Exiled Exchange 2>]
                                 [--dry] [--force]

Rules, decided with the owner on 25 Nov 2026:
  1. Nothing is removed. An item the new files leave out stays, marked with the version it went missing in. Game
     Search shows "Not in the <version> files".
  2. An item that turns up later is added on the next run and marked new.
  3. A patch's snapshot is never overwritten: snapshots/ keeps every patch for before and after.
  4. A run that would drop more than a tenth of a file's items stops and puts the old files back - a broken
     source, not a real change. --force runs it anyway.

Each data file that changed gets its number in BUNDLED_DATA (soe2/config.py) raised, so every PC picks it up.
A report is written to _update_report.md. Only steps whose sources were given run.
A118: the data files are built in data/, then copied to the top folder, where 3.4.11 and older read them."""
import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2.core.datafiles import DATA_ONLY, repo_path, repo_file  # noqa: E402 - after the path setup above
import check_root_copies  # noqa: E402 - after the path setup above
from gamedb_socketables import moved_keys  # noqa: E402 - after the path setup above
PY = sys.executable
DROP_LIMIT = 0.10
TOOLS = os.path.join(ROOT, "tools")
SNAP_DIR = os.path.join(ROOT, "snapshots")


def newest_tree(pob):
    """PoB's newest passive tree: src/TreeData/<n_n>/tree.json, the highest version."""
    trees = glob.glob(os.path.join(pob, "src", "TreeData", "*", "tree.json"))
    key = lambda p: [int(x) for x in re.findall(r"\d+", os.path.basename(os.path.dirname(p)))]   # noqa: E731
    return max(trees, key=key) if trees else None


def _nums(text):
    return [int(x) for x in re.findall(r"\d+", text or "")][:2]


def tree_older_than_kept(tree, here=ROOT):
    """True when PoB's newest tree is an older game version than the anoints the app ships.

    The anoints can come from GGG's own tree export ahead of PoB: a PoB tree from an older version
    must not replace them. Compares major and minor only, tree folder 0_5 against version 1.0.0."""
    try:
        kept = json.load(open(repo_file(here, "anointdata.json"), encoding="utf-8")).get("version", "")
    except (OSError, ValueError):
        return False
    have, new = _nums(kept), _nums(os.path.basename(os.path.dirname(tree)))
    return bool(have and new) and new < have


def steps(a):
    """[(data file, command, what it needs)] in the order they must run: gamedb last, it reads the others."""
    r, p, e = a.repoe, a.pob, a.ee2
    out = []
    if r:
        out += [("modlists.json", ["tools/build_modlists.py", r, os.path.dirname(repo_path("modlists.json")) or "."], "repoe"),
                ("regexdata.json", ["tools/build_regexdata.py", os.path.join(r, "mods.json"), repo_path("regexdata.json"),
                                    os.path.join(r, "base_items.json")], "repoe"),
                ("tierdata.json", ["tools/build_tierdata.py", r], "repoe"),
                ("trialdata.json", ["tools/build_trialdata.py", r, repo_path("trialdata.json")], "repoe"),
                ("mapdata.json", ["tools/build_mapdata.py", os.path.join(r, "world_areas.json")], "repoe"),
                ("bossdata.json", ["tools/build_bossdata.py", r], "repoe"),
                ("mapmoddata.json", ["tools/build_mapmoddata.py", r, repo_path("mapmoddata.json")], "repoe"),
                ("socketdata.json", ["tools/build_socketdata.py", r, repo_path("socketdata.json")], "repoe")]
    if r:                                            # owner, 12 Dec: the game's bases from RePoE, every run
        out.append(("gamedata.json", ["tools/build_gamebases.py", r, repo_path("gamedata.json")] + (["--pob", p] if p else []) +
                    (["--ee2", e] if e else []), "ee2 stats, then repoe and pob bases" if e else "repoe, then pob"))
    elif e:
        out.append(("gamedata.json", ["tools/build_gamedata.py", e, repo_path("gamedata.json")], "ee2"))
    if p:
        out.append(("uniquedata.json", ["tools/build_uniquedata.py", p, repo_path("uniquedata.json")] +
                    (["--repoe", r] if r else []), "pob"))
        tree = newest_tree(p)
        older = bool(tree) and tree_older_than_kept(tree)
        if older:
            print(f"anointdata.json and passivedata.json: kept, PoB's tree {os.path.basename(os.path.dirname(tree))} "
                  "is older than the shipped anoints")
        elif tree:                                   # A125: Game Search's passives, before gamedb reads them
            out.append(("passivedata.json", ["tools/build_passivedata.py", tree, repo_path("passivedata.json")], "pob"))
        if tree and not older and r:
            ver = os.path.join(os.path.dirname(r.rstrip("/\\")), "version.txt")
            out.append(("anointdata.json", ["tools/build_anointdata.py", tree, os.path.join(r, "base_items.json")] +
                        ([ver] if os.path.exists(ver) else []), "pob + repoe"))
    if r:                                            # owner, 12 Dec: these two were run by hand and went stale
        out.append(("cxnames.json", ["tools/build_cxnames.py", os.path.join(r, "base_items.json")], "repoe"))
        if os.path.exists(os.path.join(r, "passive_skill_trees", "Atlas.json")):
            out.append(("data/atlas_trees", ["tools/build_atlastrees.py", r, os.path.join("data", "atlas_trees")],
                        "repoe"))
            out.append(("atlasdata.json", ["tools/build_atlasdata.py", r, repo_path("atlasdata.json")], "repoe"))
    if r:                                            # A49: Game Search's main list, from RePoE, before gamedb reads it
        out.append(("searchdata.json", ["tools/build_searchdata.py", "--repoe", r], "repoe"))
    out.append(("gamedb.json", ["tools/build_gamedb.py"], "the files above"))
    # A60: lines players' apps couldn't match, from the board; mapped ones ship, the rest are listed in the report
    out.append(("learnedmods.json", ["tools/build_learnedmods.py", "--fetch"], "the board's list"))
    return out


# ---------------------------------------------------------------- items in a file, by a stable key
def items(name, data):
    """{key: item} of a data file's main list, for counting and for keeping what a new build leaves out."""
    if not isinstance(data, dict):
        return {}
    if name == "uniquedata.json":
        return dict(data.get("uniques") or {})
    if name == "searchdata.json":                    # its rows are [name, group, class, keywords, text]
        return {f"{r[0]}|{r[1]}": r for r in data.get("rows") or [] if isinstance(r, list) and len(r) >= 2}
    if name == "anointdata.json":                    # its rows are [name, [emotions], text]
        return {str(r[0]): r for r in data.get("rows") or [] if isinstance(r, list) and r and r[0]}
    if name == "gamedb.json":
        out = {}
        for r in data.get("rows") or []:
            k = isinstance(r, dict) and (r.get("id") or r.get("name") or r.get("n"))
            if k:                                    # (a row of another shape is skipped, never a crash)
                out[str(k)] = r
        return out
    if name == "gamedata.json":
        return dict(data.get("bases") or {})
    if name == "passivedata.json":                   # A125: tree nodes by id; gamedb.json keeps the gone rows
        return {str(n["id"]): n for n in data.get("nodes") or [] if isinstance(n, dict) and "id" in n}
    if name == "atlasdata.json":                     # Atlas tree nodes by id; gamedb.json keeps the gone rows
        return {str(n["id"]): n for n in data.get("nodes") or [] if isinstance(n, dict) and "id" in n}
    if name == "mapmoddata.json":                    # waystone mod tiers by id; gamedb.json keeps the gone rows
        return {t["id"]: t for f in data.get("mods") or [] if isinstance(f, dict)
                for t in f.get("tiers") or [] if isinstance(t, dict) and "id" in t}
    if name == "socketdata.json":                    # socketables by base id; gamedb.json keeps the gone rows
        return {r["id"]: r for r in data.get("items") or [] if isinstance(r, dict) and "id" in r}
    if name == "cxnames.json":                       # {game id: name}
        return {k: v for k, v in data.items() if isinstance(v, str)}
    if name == "tierdata.json":
        return dict(data.get("mods") or {})
    if name == "regexdata.json":                    # counted, not kept: a mod the game dropped can't roll
        return {f"{t}/{i}": m for t, ms in (data.get("types") or {}).items()
                for i, m in enumerate(ms if isinstance(ms, list) else (ms or {}).get("mods") or [])}
    if name == "trialdata.json":
        return {f"{k}/{i}": x for k in ("modifiers", "wagers", "items", "keywords", "areas")
                for i, x in enumerate(data.get(k) or [])}
    if name == "mapdata.json":
        return dict(data.get("areas") or {})
    if name == "bossdata.json":                      # arenas, and the bosses that speak
        return {**{f"map/{k}": v for k, v in (data.get("maps") or {}).items()},
                **{f"voice/{k}": v for k, v in (data.get("voice") or {}).items()}}
    if name == "modlists.json":
        return {f"{part}/{kind}/{sec}/{line}": line for part in ("tablets", "jewels")
                for kind, secs in (data.get(part) or {}).items() for sec, lines in (secs or {}).items()
                for line in lines or [] if isinstance(line, str)}
    return {}


MARK_KEYS = ("added", "gone", "version")


def _plain(v):
    """An item without the job's own marks, to compare values: a gamedb row's "Not in the files of" goes too."""
    if isinstance(v, dict):
        out = {k: x for k, x in v.items() if k not in MARK_KEYS}
        if isinstance(out.get("props"), list):
            out["props"] = [p for p in out["props"] if not (p and p[0] == "Not in the files of")]
        return out
    return v


def changed_values(name, old, new):
    """Owner, 13 Dec 2026: a hotfix nerfs items without adding any. -> how many items in both builds have a changed
    value: a mod range, a tier, a line. The marks this job writes don't count."""
    before, after = items(name, old or {}), items(name, new or {})
    return sum(1 for k in before if k in after and _plain(before[k]) != _plain(after[k]))


def snapshot_changes(path=None):
    """The newest snapshot against the one before: (old version, new version, uniques, gems, mods) with a changed
    value, or None with fewer than two."""
    sys.path.insert(0, ROOT)
    from soe2 import gamesnap
    gamesnap.reset()
    vs = gamesnap.versions(path)
    if len(vs) < 2:
        return None
    o, n = gamesnap.load(vs[-2], path), gamesnap.load(vs[-1], path)
    cmp = gamesnap.compare(o, n)
    om, nm = o.get("mods") or {}, n.get("mods") or {}
    mods = sum(1 for k in om if k in nm and om[k] != nm[k])
    return vs[-2], vs[-1], len(cmp["uniques"]), len(cmp["gems"]), mods


def refresh_unique_history(pob, folder=None):
    """Owner, 22 Dec 2026: the newest snapshot's uniques and their version history, from the run's own Path of
    Building checkout. A unique the checkout lacks stays, marked; an unchanged snapshot is not written. -> a report
    line, and a failure is a report line too, never a failed run."""
    folder = folder or SNAP_DIR
    from soe2 import gamesnap
    vs = gamesnap.versions(folder)
    if not vs:
        return "- unique history: no snapshot to refresh"
    path = os.path.join(folder, f"poe2-{vs[-1]}.json.gz")
    before = md5(path)
    try:
        res = subprocess.run([PY, os.path.join(TOOLS, "build_snapshot.py"), "--uniques", path, pob], cwd=ROOT,
                             capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as e:
        return f"- unique history: {vs[-1]} kept, the refresh did not run: {type(e).__name__}"
    said = (res.stdout.strip().splitlines() or res.stderr.strip().splitlines() or [""])[-1]
    if res.returncode != 0:
        return f"- unique history: {vs[-1]} kept. {said.split(': ', 1)[-1][-300:]}"
    if md5(path) == before:
        return f"- unique history: no change in {vs[-1]}"
    return f"- unique history, {vs[-1]}: {said.split(': ', 1)[-1]}"


def refresh_passive_history(pob, folder=None):
    """Owner, 22 Dec 2026: the newest snapshot's passive history, from the run's own Path of Building checkout and the
    passivedata.json this run built. -> a report line; a failure is a report line too, never a failed run."""
    folder = folder or SNAP_DIR
    from soe2 import gamesnap
    vs = gamesnap.versions(folder)
    pd = repo_file(ROOT, "passivedata.json")
    if not vs or not os.path.exists(pd):
        return "- passive history: no snapshot or passivedata.json to build it from"
    path = os.path.join(folder, f"poe2-{vs[-1]}.json.gz")
    try:
        res = subprocess.run([PY, os.path.join(TOOLS, "build_passhist.py"), path, pob, pd], cwd=ROOT,
                             capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as e:
        return f"- passive history: {vs[-1]} kept, the build did not run: {type(e).__name__}"
    said = (res.stdout.strip().splitlines() or res.stderr.strip().splitlines() or [""])[-1]
    if res.returncode != 0:
        return f"- passive history: {vs[-1]} kept. {said[-300:]}"
    return f"- passive history, {vs[-1]}: {said.split(': ', 1)[-1]}"


def keep_missing(name, old, new, version, moved=()):
    """Put back what the new build left out, marked with the version it went missing in. Returns the keys that went
    missing in this run: one an earlier run marked is kept but not counted again, so it never holds the pull request.
    moved: keys that now live in another file, such as the socketables gamedb.json holds: they stay out."""
    was = set((old or {}).get("gone") or {}) if name in ("searchdata.json", "anointdata.json") else {
        k for k, v in items(name, old).items() if isinstance(v, dict) and v.get("gone")}
    before, after = items(name, old), items(name, new)
    gone = [k for k in before if k not in after and k not in moved]
    if not gone:
        return []
    if name == "uniquedata.json":
        for k in gone:
            u = dict(before[k])
            u.setdefault("gone", version)
            new.setdefault("uniques", {})[k] = u
    elif name in ("searchdata.json", "anointdata.json"):   # a row stays as it was; its mark sits beside the rows
        blank = set(new.get("blank") or ())              # A133: still in the game files, only its words are missing
        for k in gone:
            new.setdefault("rows", []).append(before[k])
            if k in blank:
                was.add(k)
                continue
            off = (new.get("off") or {}).get(k.split("|")[0]) if k.endswith("|Support Gems") else None   # A133
            new.setdefault("gone", {})[k] = off or (old.get("gone") or {}).get(k, version)
    elif name == "gamedb.json":
        for k in gone:
            r = dict(before[k])
            r.setdefault("gone", version)
            if name == "gamedb.json":
                props = [p for p in r.get("props") or [] if p and p[0] != "Not in the files of"]
                r["props"] = props + [["Not in the files of", r["gone"]]]   # the patch it went missing in
            new.setdefault("rows", []).append(r)
    elif name == "gamedata.json":
        for k in gone:
            new.setdefault("bases", {})[k] = dict(before[k], gone=version)
    elif name == "cxnames.json":                     # a name the game dropped still names old history rows
        for k in gone:
            new[k] = before[k]
        return []                                    # it has no place for a mark, and the item's own row is flagged
    elif name == "mapdata.json":
        for k in gone:
            new.setdefault("areas", {})[k] = dict(before[k], gone=version)
    elif name == "bossdata.json":
        for k in gone:
            part, key = k.split("/", 1)
            new.setdefault("maps" if part == "map" else "voice", {})[key] = dict(before[k], gone=version)
    else:
        return []                                    # modlists: a mod line the game dropped can't roll any more
    return [k for k in gone if k not in was]


def never_had(new):
    """searchdata.json keys of the supports players never had, tools/gem_off.py: they stay out."""
    return {f"{n}|Support Gems" for n, patch in ((new or {}).get("off") or {}).items() if not patch}


def left_lines(name, new, keys):
    """The report's lines for what went missing in this run, one each: GONE or RENAMED. tools/gone_watch.py reads
    them and tells Worm in Discord."""
    ren = (new or {}).get("renamed") or {}
    return [f"  - RENAMED {name}: {k.split('|')[0]} is now {ren[k]}" if k in ren else
            f"  - GONE {name}: {k.replace('|', ', ')}" for k in keys]


def mark_new(name, old, new, version):
    """Mark what the new build added: Game Search can show it as new. A mark from an earlier run stays on an item
    still there, since a builder writes its file afresh. -> how many items are new in this run."""
    before, after = items(name, old), items(name, new)
    added = [k for k in after if k not in before]
    if name in ("searchdata.json", "anointdata.json"):
        marks = new.setdefault("added", {})
        for k, v in ((old or {}).get("added") or {}).items():
            if k in after:
                marks.setdefault(k, v)
        for k in added:
            marks[k] = version
            (new.get("gone") or {}).pop(k, None)
        return len(added)
    for k, it in after.items():
        was = before.get(k)
        if isinstance(it, dict) and isinstance(was, dict) and was.get("added") and not it.get("added"):
            it["added"] = was["added"]
    for k in added:
        it = after[k]
        if isinstance(it, dict):
            it.setdefault("added", version)
            it.pop("gone", None)                         # back in the files
    return len(added)


# ---------------------------------------------------------------- helpers
def read(path):
    if os.path.isdir(path):                          # a folder of files, such as the Atlas trees: compared by hash only
        return None
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return None


def write(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))


def copy_any(src, dst):
    """Copy a data file or a folder of them, making the folders it needs. A folder copied back replaces the one
    there, so files a failed build wrote don't stay behind."""
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    if os.path.isdir(src):
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    else:
        shutil.copy2(src, dst)


def md5(path):
    if os.path.isdir(path):
        h = hashlib.md5()
        for fn in sorted(os.listdir(path)):
            h.update(fn.encode())
            h.update((md5(os.path.join(path, fn)) or "").encode())
        return h.hexdigest()
    try:
        with open(path, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()
    except OSError:
        return None


def game_version(repoe):
    for d in (repoe, os.path.dirname(repoe.rstrip("/\\"))) if repoe else ():
        p = os.path.join(d, "version.txt")
        if os.path.exists(p):
            return open(p, encoding="utf-8").read().strip()
    return "unknown"


def bump(names):
    """Raise each changed file's number in BUNDLED_DATA."""
    p = os.path.join(ROOT, "soe2", "config.py")
    s = open(p, encoding="utf-8").read()
    for n in names:
        s, k = re.subn(r'("%s":\s*)(\d+)' % re.escape(n), lambda m: m.group(1) + str(int(m.group(2)) + 1), s, count=1)
        if not k:
            print(f"  note: {n} is not in BUNDLED_DATA - add it by hand if the app ships it")
    open(p, "w", encoding="utf-8").write(s)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repoe", help="RePoE's poe2/data folder")
    ap.add_argument("--pob", help="Path of Building PoE2 checkout")
    ap.add_argument("--ee2", help="Exiled Exchange 2 checkout")
    ap.add_argument("--dry", action="store_true", help="say what would run; change nothing")
    ap.add_argument("--force", action="store_true", help="run on even when a file would lose many items")
    a = ap.parse_args(argv)
    ver = game_version(a.repoe)
    plan = steps(a)
    print(f"Game version {ver}. {len(plan)} steps:")
    for name, cmd, need in plan:
        print(f"  {name:18} from {need}")
    if a.pob:
        print(f"  {'unique history':18} from pob, into the newest snapshot")
        print(f"  {'passive history':18} from pob's trees, into the newest snapshot")
    if a.dry:
        return 0
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = os.path.join(ROOT, "_update_backup", stamp)
    os.makedirs(backup, exist_ok=True)
    report, changed, stopped = [f"# Game data update {stamp}", "", f"Game version: {ver}", ""], [], False
    for name, cmd, _need in plan:
        path = repo_file(ROOT, name)
        old = read(path)
        if os.path.exists(path):
            copy_any(path, os.path.join(backup, name))
        before = md5(path)
        res = subprocess.run([PY] + cmd, cwd=ROOT, capture_output=True, text=True)
        if res.returncode != 0:
            report.append(f"- {name}: the builder failed, old file kept. {res.stderr.strip()[-300:]}")
            if os.path.exists(os.path.join(backup, name)):
                copy_any(os.path.join(backup, name), path)
            continue
        new = read(path)
        n_old, n_new = len(items(name, old)), len(items(name, new))
        if old is not None and n_old and n_new < n_old * (1 - DROP_LIMIT) and not a.force:
            report.append(f"- {name}: STOPPED. {n_old} items would become {n_new}. Old file put back.")
            copy_any(os.path.join(backup, name), path)
            stopped = True
            break
        kept, added, moved = [], 0, 0
        if old is not None and new is not None:
            moved = changed_values(name, old, new)
            kept = keep_missing(name, old, new, ver,
                                moved_keys(ROOT) | never_had(new) if name == "searchdata.json" else ())
            added = mark_new(name, old, new, ver)
            write(path, new)                             # earlier marks are carried over even when nothing is new
        if md5(path) != before:
            changed.append(name)
        report.append(f"- {name}: {n_old} → {n_new} items. {added} new, {moved} with changed values, "
                      f"{len(kept)} kept though not in the new files.")
        report += left_lines(name, new, kept)
        report += [f"  - {x[4:].strip()}" for x in res.stdout.splitlines() if x.startswith("NEW ")]   # for a person
    if stopped:
        for name, _c, _n in plan:                         # put every file back: a half update is worse
            b = os.path.join(backup, name)
            if os.path.exists(b):
                copy_any(b, repo_file(ROOT, name))
        report += ["", "Stopped: every file is back as it was. Check the sources, or run again with --force."]
        changed = []
    elif a.repoe and a.pob:
        snap = subprocess.run([PY, "tools/build_snapshot.py", a.repoe, a.pob], cwd=ROOT, capture_output=True, text=True)
        report.append("- snapshot: " + (snap.stdout.strip().splitlines() or ["made"])[-1] if snap.returncode == 0
                      else "- snapshot: kept the one already saved for this version")
        try:
            sc = snapshot_changes()
        except Exception as e:                           # a report line, never a failed run
            sc, report = None, report + [f"- snapshot compare failed: {type(e).__name__}"]
        if sc:
            report.append(f"- changed values, {sc[0]} → {sc[1]}: {sc[2]} uniques, {sc[3]} gems, {sc[4]} mods")
    if not stopped and a.pob:                         # after the snapshot step: a new patch's snapshot is the newest
        report.append(refresh_unique_history(a.pob))
        report.append(refresh_passive_history(a.pob))
    check_root_copies.fix(ROOT)
    if changed:
        bump([n for n in changed if n not in DATA_ONLY])  # a build input in data/ only has no number to raise
        report += ["", "Shipped again: " + ", ".join(changed)]
    with open(os.path.join(ROOT, "_update_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(report) + "\n")
    print("\n".join(report))
    return 1 if stopped else 0


if __name__ == "__main__":
    sys.exit(main())
