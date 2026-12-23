"""A95 fallback, Worm, 19 Dec 2026: the daily game data job tells Worm in Discord when the app can't learn a league.

The app learns new leagues from poe.ninja's league list, through our community server, and keeps the last list it
had when that fails (soe2/online/leaguefetch.py). This runs once a day in .github/workflows/game-data.yml and posts
to Discord, with the ALERTS_WEBHOOK or DISCORD_WEBHOOK secret, when:
  - poe.ninja's league list can't be read, or names no challenge league;
  - the newest game data is a patch no league names, and the list has no league the app doesn't already know.
Without the secret it prints the alert and stops. It never fails the job.

    python tools/league_watch.py
"""
import gzip
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

UA = "StashOfExile2-game-data (contact: stashofexile@gmail.com)"


def fetch(get=None):
    """poe.ninja's league names, through the board -> (names, problem)."""
    from soe2.board import BOARD_URL
    from soe2.online.leaguefetch import PATH
    try:
        if get is None:
            import requests
            get = requests.get
        r = get(BOARD_URL + "/ninja" + PATH, headers={"X-SOE2": "1", "User-Agent": UA}, timeout=20)
        if r.status_code != 200:
            return [], f"the community server answered {r.status_code}"
        body = r.json()
        return [x.get("name") or x.get("id") for x in body if isinstance(x, dict)] if isinstance(body, list) else [], ""
    except Exception as e:
        return [], f"{type(e).__name__}"


def newest_version(folder=None):
    from soe2 import gamesnap
    vs = gamesnap.versions(folder or os.path.join(ROOT, "snapshots"))
    return vs[-1] if vs else ""


def alert(names, problem, newest, history):
    """-> the alert's text, or "" when nothing is wrong."""
    from soe2.core import leaguelist
    live = leaguelist.live(names)
    if problem or not live:
        why = problem or "it names no challenge league"
        return (f"SoE2 game data job: poe.ninja's league list couldn't be read today: {why}. "
                "Apps keep the last league list they saved. Nothing breaks; a new league stays unnamed until it reads.")
    nb = leaguelist.patch_line(newest)
    named = any(leaguelist.patch_line(gv) == nb for _lg, gv, *_r in history)
    known = {lg for lg, *_r in history}
    if newest and not named and not [n for n in live if n not in known]:
        return (f"SoE2 game data job: game data {newest} has no league name, and poe.ninja's league list doesn't "
                "have a new league yet. Game Search shows the bare version until poe.ninja lists it.")
    return ""


def post(text, hook=None, send=None, ping=None):
    """One Discord message. A144: it goes to the alerts channel, ALERTS_WEBHOOK, when that secret is set, else to
    DISCORD_WEBHOOK, and names Worm with ALERTS_PING_ID when that is set. Nobody else can be pinged, whatever the text."""
    hook = hook if hook is not None else os.environ.get("ALERTS_WEBHOOK") or os.environ.get("DISCORD_WEBHOOK", "")
    ping = ping if ping is not None else os.environ.get("ALERTS_PING_ID", "")
    ping = ping if ping.isascii() and ping.isdigit() else ""
    print(text)
    if not hook:
        print("No ALERTS_WEBHOOK or DISCORD_WEBHOOK secret: printed only.")
        return False
    try:
        if send is None:
            import requests
            send = requests.post
        r = send(hook, json={"content": (f"<@{ping}> " if ping else "") + text[:1900],
                             "allowed_mentions": {"parse": [], "users": [ping] if ping else []}}, timeout=20)
        code = getattr(r, "status_code", 200)
        if code >= 300:
            print(f"Discord post failed: {code}")
            return False
        return True
    except Exception as e:
        print(f"Discord post failed: {type(e).__name__}")
        return False


def main():
    from soe2.moneymakers import LEAGUE_HISTORY
    names, problem = fetch()
    text = alert(names, problem, newest_version(), LEAGUE_HISTORY)
    if text:
        post(text)
    else:
        print("League list OK: " + ", ".join(names))
    return 0


if __name__ == "__main__":
    sys.exit(main())
