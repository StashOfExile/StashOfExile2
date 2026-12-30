"""A144, Worm, 23 Dec 2026: no data file goes old unseen. One table: each data file, where it comes from, who keeps it
current and the game version it says. The daily game data job runs this and posts ONE Discord line, with the
DISCORD_WEBHOOK secret as tools/league_watch.py does, when:
  - a file says an older game version than the newest one the app ships;
  - the source has a newer game version and the job has merged nothing for STUCK_DAYS days.
It is silent when all is current. The line comes on the day a new version lands, on the day the job counts as stuck,
and then every Monday, so a file that waits for a person isn't in Discord every day.

    python tools/freshness.py --check            every data file has a row (Checks runs this)
    python tools/freshness.py                    the table, printed
    python tools/freshness.py --post [--repoe <RePoE data folder>]"""
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import league_watch  # noqa: E402 - after the path setup above

DAILY, HAND, OWN, LEFT = "daily job", "by hand", "no game version", "left as it is"
STUCK_DAYS = 3
MERGED = "data/data_sources.json"                    # the job writes it on every update, so its last commit is the merge
REPOE = "RePoE"
POB = "Path of Building"

# file -> (kept current, source, the keys that hold its game version, or () when it has none)
FILES = {
    "notices.json": (OWN, "tools/send_notice.py, sent by Worm", ()),
    "notices.json.sig": (OWN, "tools/send_notice.py, sent by Worm", ()),
    "anointdata.json": (DAILY, f"{POB} and {REPOE}", ("version",)),
    "atlasdata.json": (DAILY, REPOE, ("game_version",)),
    "atlasmasters.json": (HAND, "poe2db.tw and GGG's patch notes", ("game_version",)),
    "atlas_trees": (DAILY, REPOE, ()),
    "bossdata.json": (HAND, "tools/bossdata_src.json; arenas and voice lines from RePoE daily", ("game", "chase_game", "info_game")),
    "campaign.json": (HAND, "written by hand, CREDITS.md names the sources", ("patch",)),
    "crafthelper.json": (HAND, "written by hand", ("patch",)),
    "cxnames.json": (DAILY, REPOE, ()),
    "data_manifest.json": (DAILY, "tools/build_data_manifest.py", ()),
    "data_sources.json": (DAILY, "the job's own note", ()),
    "default_rules.json": (OWN, "Worm's own rules", ()),
    "gamedata.json": (DAILY, f"{REPOE}, {POB} and Exiled Exchange 2", ("game_version",)),
    "gamedb.json": (DAILY, "the other files", ("game_version",)),
    "gamedb_hide.json": (OWN, "the app's own list", ()),
    "gemoff.json": (HAND, "RePoE's history, tools/gem_off.py", ()),
    "learnedmods.json": (OWN, "tools/learnedmods_src.json", ()),
    "mapdata.json": (DAILY, REPOE, ()),
    "mapmoddata.json": (DAILY, REPOE, ("game_version",)),
    "modlists.json": (DAILY, REPOE, ("game_version",)),
    "modoff.json": (HAND, "RePoE's history, tools/mod_off.py", ()),
    "moneymakers.json": (OWN, "strats/, each strat has its own version", ()),
    "passivedata.json": (DAILY, POB, ("game_version",)),
    "regexdata.json": (DAILY, REPOE, ()),
    "searchdata.json": (DAILY, REPOE, ("version",)),
    "socketdata.json": (DAILY, REPOE, ("game_version",)),
    "tablet_ratings.json": (OWN, "Worm's own ratings", ()),
    "tierdata.json": (DAILY, REPOE, ()),
    "trialdata.json": (DAILY, REPOE, ("game_version",)),
    "unique_map_tips.json": (OWN, "poe2db.tw, words approved by Worm", ()),
    "uniquedata.json": (DAILY, f"{POB} and {REPOE}", ()),
    "weightdata.json": (LEFT, "Krakenbul's sheet, 0.4. Worm, 23 Dec: no newer source, never an alert", ()),
}


def missing_rows(root=ROOT):
    """-> (data files with no row, rows with no file)."""
    there = {n for n in os.listdir(os.path.join(root, "data")) if not n.startswith((".", "_"))}
    return sorted(there - set(FILES)), sorted(set(FILES) - there)


def parts(version):
    m = re.match(r"\s*(\d+(?:\.\d+)*)", str(version or ""))
    return [int(x) for x in m.group(1).split(".")] if m else []


def older(said, newest):
    """True when a file's version is behind the newest, as far as the file writes it: "1.0" covers every 1.0 patch."""
    a, b = parts(said), parts(newest)
    return bool(b) and a < b[:len(a)] if a else bool(b)


def said(name, root=ROOT):
    """-> {key: what the file says} for the keys in its row."""
    keys = FILES[name][2]
    if not keys:
        return {}
    with open(os.path.join(root, "data", name), encoding="utf-8") as f:
        d = json.load(f)
    return {k: d.get(k) for k in keys}


def behind(newest, root=ROOT):
    """-> [(file, the oldest version it says)] for each file behind the newest version."""
    out = []
    for name, (kept, _src, keys) in sorted(FILES.items()):
        if kept in (OWN, LEFT) or not keys:
            continue
        old = [v for v in said(name, root).values() if older(v, newest)]
        if old:
            out.append((name, str(min(old, key=parts) or "no version").split(":")[0]))
    return out


def last_merge(root=ROOT):
    """The day the job's last update reached this branch, or None."""
    try:
        r = subprocess.run(["git", "-C", root, "log", "-1", "--format=%cs", "--", MERGED], capture_output=True, text=True,
                           timeout=60)
        return datetime.date.fromisoformat(r.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def message(newest, old, source="", merged=None, today=None):
    """-> the one line for Discord, or "" when there is nothing to say today."""
    today = today or datetime.date.today()
    monday = today.weekday() == 0
    age = (today - merged).days if merged else None
    bits = []
    if source and older(newest, source) and age is not None and age >= STUCK_DAYS and (age == STUCK_DAYS or monday):
        bits.append(f"nothing merged since {merged.isoformat()}, the app has {newest}, the game is at {source}")
    if old and (monday or (age is not None and age <= 1)):
        bits.append(f"older than {newest}: " + ", ".join(f"{n} says {v}" for n, v in old))
    if not bits:
        return ""
    return "SoE2 game data, " + "; ".join(bits) + ". https://github.com/StashOfExile/StashOfExile2/pulls"


def source_version(folder):
    try:
        with open(os.path.join(folder, "..", "version.txt"), encoding="utf-8") as f:
            v = f.read().strip()
    except OSError:
        return ""
    return v if re.fullmatch(r"[0-9.]{1,20}", v) else ""


def main(argv):
    new, gone = missing_rows()
    if "--check" in argv:
        for n in new:
            print(f"data/{n} has no row in tools/freshness.py FILES: say its source and who keeps it current.")
        for n in gone:
            print(f"tools/freshness.py FILES names data/{n}, which doesn't exist.")
        print("Data files: " + ("FAIL" if new or gone else f"{len(FILES)} rows, all there"))
        return 1 if new or gone else 0
    newest = league_watch.newest_version()
    old = behind(newest)
    if "--post" in argv:
        src = source_version(argv[argv.index("--repoe") + 1]) if "--repoe" in argv else ""
        text = message(newest, old, src, last_merge())
        if text:
            league_watch.post(text)
        else:
            print("Nothing to say today.")
        import mod_watch                       # mods the trade site's list doesn't have, in the same daily step of the job
        mod_watch.run(True)
        return 0
    print(f"Newest game version in the app: {newest}")
    for name, (kept, src, _k) in FILES.items():
        v = ", ".join(str(x).split(":")[0] for x in said(name).values()) or "-"
        print(f"{name:22} {kept:16} {v:20} {src}")
    for n, v in old:
        print(f"OLD  {n} says {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
