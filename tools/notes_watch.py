"""A144, Worm, 23 Dec 2026: GGG's patch notes against Game Search. When a patch note comes out that Game Search hasn't
been checked against, the daily game data job posts ONE Discord line with its link.

GGG's Terms of Use, 7.3 and 7.6, don't allow a program to read their website, so this never opens it. It reads two
things: our community server's list of patch notes, title and link, and Steam's news for the game through Steam's
public Web API, where GGG posts its bigger notes in full. For those it names each item the note says is gone or renamed
and Game Search doesn't mark. A hotfix that isn't on Steam gets the link only, and a person or a chat reads it.

tools/notes_checked.json holds the time of the last note Game Search was checked against. Whoever checks one raises it.

    python tools/notes_watch.py [--post]"""
import datetime
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import league_watch  # noqa: E402 - after the path setup above
from soe2.core import removed  # noqa: E402
from soe2.core.datafiles import repo_file  # noqa: E402

STEAM = ("https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=2694490&count=20&maxlength=0"
         "&feeds=steam_community_announcements")
CHECKED = os.path.join(ROOT, "tools", "notes_checked.json")
NOTE = re.compile(r"\b(patch notes?|hotfix)\b", re.I)
OFFICIAL = re.compile(r"^https://(?:pathofexile2\.com|www\.pathofexile\.com|steamcommunity\.com|store\.steampowered\.com|"
                      r"steamstore-a\.akamaihd\.net)/[\w./?=&%:-]+$")
GONE = re.compile(r"can no longer (?:be obtained|be found|drop|roll|be crafted)|no longer drops?\b|"
                  r"(?:has|have) been removed from the game|(?:has|have) been renamed|(?:is|are) now (?:called|named)|"
                  r"renamed to", re.I)
SHORTEST = 6                                          # a shorter name, such as Pin or Bounty, is an everyday word too
SHOWN = 10


def marked(sd):
    """Every name Game Search already marks Removed or Renamed, lower case."""
    out = {k.split("|")[0] for part in ("gone", "off", "renamed", "mods_off") for k in sd.get(part) or {}}
    out |= {v for v in (sd.get("renamed") or {}).values() if isinstance(v, str)}
    for pairs in removed.RENAMES.values():
        out |= set(pairs) | set(pairs.values())
    for groups in removed.NO_LONGER.values():
        for names in groups.values():
            out |= set(names)
    return {n.lower() for n in out}


def plain(text):
    """Steam's note, BBCode or HTML -> plain lines."""
    t = re.sub(r"\[/?(?:\*|list|li|p|h\d|br)[^\]]*\]|<(?:br|/?li|/?p|/?ul|/?h\d)[^>]*>", "\n", text or "", flags=re.I)
    return [x.strip() for x in html.unescape(re.sub(r"\[[^\]]{0,200}\]|<[^>]{0,200}>", "", t)).splitlines() if x.strip()]


def unmarked(text, sd):
    """-> the names a note says are gone or renamed that Game Search doesn't mark."""
    have = marked(sd)
    rows = sorted({r[0] for r in sd.get("rows") or [] if len(r[0]) >= SHORTEST}, key=len, reverse=True)
    out = []
    for line in plain(text):
        if not GONE.search(line):
            continue
        left = line
        for n in rows:                                # the longest name first, so its parts aren't named again
            if n not in left:
                continue
            hit = re.compile(rf"(?<![\w']){re.escape(n)}(?![\w'])")
            if hit.search(left):
                left = hit.sub(" ", left)
                if n.lower() not in have and n not in out:
                    out.append(n)
    return out


def new_notes(listed, since):
    """The board's notes newer than the last one checked, oldest first. Its text is untrusted: a title in plain
    characters and a link to an official page, or the note is left out."""
    out = []
    for n in listed or []:
        if not isinstance(n, dict) or not isinstance(n.get("at"), (int, float)) or n["at"] <= since:
            continue
        title, url = str(n.get("title") or "")[:90], str(n.get("url") or "")
        if NOTE.search(title) and re.fullmatch(r"[\w .,:'()&+-]+", title) and OFFICIAL.match(url):
            out.append({"title": title, "url": url, "at": n["at"]})
    return sorted(out, key=lambda n: n["at"])


def message(notes, names, today=None):
    """-> the one line for Discord, or "" when there is nothing to say today."""
    if not notes:
        return ""
    today = today or datetime.datetime.now(datetime.timezone.utc)
    if today.weekday() != 0 and today.timestamp() - notes[-1]["at"] > 36 * 3600:
        return ""
    last = notes[-1]
    more = f" and {len(notes) - 1} before it" if len(notes) > 1 else ""
    what = ""
    if names:
        what = " Not marked in Game Search: " + ", ".join(names[:SHOWN]) + \
               (f" and {len(names) - SHOWN} more" if len(names) > SHOWN else "") + "."
    return f"SoE2 patch notes not checked against Game Search: {last['title']}{more}.{what} {last['url']}"


def fetch(url, get=None, headers=None):
    try:
        if get is None:
            import requests
            get = requests.get
        r = get(url, headers={"User-Agent": league_watch.UA, **(headers or {})}, timeout=20)
        return r.json() if r.status_code == 200 else {}
    except Exception:
        return {}


def main(argv, get=None):
    from soe2.board import BOARD_URL
    with open(CHECKED, encoding="utf-8") as f:
        since = json.load(f)["at"]
    listed = fetch(BOARD_URL + "/patchnotes", get, {"X-SOE2": "1"}).get("notes")
    if listed is None:
        print("The community server's patch note list didn't load.")
        return 0
    notes = new_notes(listed, since)
    names = []
    if notes:
        with open(repo_file(ROOT, "searchdata.json"), encoding="utf-8") as f:
            sd = json.load(f)
        news = (fetch(STEAM, get).get("appnews") or {}).get("newsitems") or []
        for it in news:
            if int(it.get("date") or 0) > since and NOTE.search(it.get("title") or ""):
                names += [n for n in unmarked(it.get("contents") or "", sd) if n not in names]
    text = message(notes, names)
    print(text or "Nothing to say today.")
    if text and "--post" in argv:
        league_watch.post(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
