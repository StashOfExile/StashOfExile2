"""A144, Worm, 23 Dec 2026: the campaign guide can't go stale unseen. The Campaign guide job runs this once a day and
posts ONE Discord line, with the DISCORD_WEBHOOK secret as tools/league_watch.py does, when:
  - a campaign zone in the game files isn't in the guide, or the guide names a zone the game files don't have;
  - poe2leveling.com's guide changed since ours was last checked against it.
It reads zone names and one commit id. No guide text is read or copied. The line comes on Mondays and on the day
something is first seen, which is the day of the game data's last update or of their commit.

    python tools/guide_watch.py <RePoE data folder> [--post]"""
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import league_watch  # noqa: E402 - after the path setup above
from build_guide import norm  # noqa: E402
from soe2.core.datafiles import repo_file  # noqa: E402

AREA = re.compile(r"^G([1-9]\d?)_")
# Zones in the game files that the guide leaves out on purpose: no step is needed there.
LEFT_OUT = {"G1_10": "Root Hollow", "G2_11": "The Dreadnought's Wake", "G3_10_Airlock": "The Temple of Chaos",
            "G3_15": "Library of Kamasa", "G4_9_": "Isle of Decay", "G4_14": "Brinerot Cove"}
SEEN = os.path.join(ROOT, "tools", "guide_sources.json")     # the commit our guide was last checked against
API = "https://api.github.com/repos/willjouo/poe2leveling.com/commits?path=src/server/content&per_page=1"
LINK = "https://github.com/willjouo/poe2leveling.com/commits/main/src/server/content"


def game_zones(areas):
    """world_areas.json -> {id: name} of the campaign's zones, without world maps and unreleased ones."""
    return {i: a.get("name") or "" for i, a in areas.items()
            if AREA.match(i) and not i.endswith("_WorldMap") and "[DNT" not in (a.get("name") or "[DNT")}


def differences(guide, areas):
    """-> (zones the guide lacks, guide zones the game lacks), by name."""
    game = game_zones(areas)
    ours = {norm(s.get("zone")): s.get("zone") for a in guide.get("acts") or [] for s in a.get("steps") or []}
    ours.update({norm(a.get("town")): a.get("town") for a in guide.get("acts") or [] if a.get("town")})
    lacks = sorted({n for i, n in game.items() if norm(n) not in ours and LEFT_OUT.get(i) != n})
    known = {norm(n) for n in game.values()}
    return lacks, sorted(z for k, z in ours.items() if k and k not in known)


def last_commit(get=None):
    """poe2leveling's newest guide commit -> (id, day), or ("", None) when GitHub doesn't answer."""
    try:
        if get is None:
            import requests
            get = requests.get
        head = {"User-Agent": league_watch.UA, "Accept": "application/vnd.github+json"}
        if os.environ.get("GH_TOKEN"):
            head["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
        r = get(API, headers=head, timeout=20)
        c = r.json()[0] if r.status_code == 200 else {}
        sha = c.get("sha") or ""
        day = datetime.date.fromisoformat(c["commit"]["committer"]["date"][:10]) if sha else None
        return (sha, day) if re.fullmatch(r"[0-9a-f]{40}", sha) else ("", None)
    except Exception:
        return "", None


def seen_commit(path=SEEN):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("poe2leveling") or ""
    except (OSError, ValueError):
        return ""


def names(what, zones):
    return f"{what}: {', '.join(zones[:10])}" + (f" and {len(zones) - 10} more" if len(zones) > 10 else "")


def message(lacks, extra, sha="", day=None, seen="", today=None, data_day=None):
    """-> the one line for Discord, or "" when there is nothing to say today."""
    today = today or datetime.date.today()
    monday = today.weekday() == 0
    bits = []
    if monday or (data_day and (today - data_day).days <= 1):
        if lacks:
            bits.append(names("zones the guide lacks", lacks))
        if extra:
            bits.append(names("zones the game no longer has", extra))
    if sha and sha != seen and (monday or (day and (today - day).days <= 1)):
        bits.append(f"poe2leveling.com changed its guide on {day}")
    link = LINK if bits and "poe2leveling" in bits[-1] else "https://github.com/StashOfExile/StashOfExile2/blob/main/data/campaign.json"
    return "SoE2 campaign guide, " + "; ".join(bits) + f". {link}" if bits else ""


def main(argv):
    with open(os.path.join(argv[0], "world_areas.json"), encoding="utf-8") as f:
        areas = json.load(f)
    with open(repo_file(ROOT, "campaign.json"), encoding="utf-8") as f:
        guide = json.load(f)
    lacks, extra = differences(guide, areas)
    print(names("Zones the guide lacks", lacks) if lacks else "The guide has every campaign zone.")
    print(names("Zones the game no longer has", extra) if extra else "Every guide zone is in the game files.")
    if "--post" in argv:
        import freshness
        sha, day = last_commit()
        text = message(lacks, extra, sha, day, seen_commit(), data_day=freshness.last_merge())
        if text:
            league_watch.post(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
