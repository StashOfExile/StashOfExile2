"""A95: poe.ninja's league list, through our community server, once a day with the game data sync
(soe2/datasync.py). A league new to the app is saved in leagues_seen.json; core/leaguelist.py decides what is new.

Fallback, Worm, 19 Dec 2026: when the list can't be had or is empty, the saved list stays as it was. Worm hears of
it in Discord from the daily game data job, tools/league_watch.py, not from the app."""
import datetime

FILE = "leagues_seen.json"
PATH = "/poe2/api/economy/leagues"
_kept = []                      # the saved list once read: Game Search names patches on every draw


def saved():
    if not _kept:
        from ..config import load_json
        d = load_json(FILE, {})
        _kept.append(d.get("leagues") if isinstance(d, dict) and isinstance(d.get("leagues"), list) else [])
    return _kept[0]


def refresh(get=None, newest=None, today=None):
    """Fetch the list and save any new league -> the saved list, the old one when the fetch fails."""
    from .. import buglog
    from ..config import save_json
    from ..core import leaguelist
    from ..moneymakers import LEAGUE_HISTORY
    old = saved()
    try:
        if get is None:
            from .. import ninja
            get = ninja.get
        r = get(PATH, timeout=15)
        body = r.json() if getattr(r, "status_code", 200) == 200 else None
        names = [x.get("name") or x.get("id") for x in body if isinstance(x, dict)] if isinstance(body, list) else []
    except Exception:
        buglog.caught()
        return old
    if not leaguelist.live(names):
        return old
    if newest is None:
        from .. import gamesnap
        vs = gamesnap.versions()
        newest = vs[-1] if vs else ""
    today = today or datetime.date.today().isoformat()
    new = leaguelist.learn(old, names, today, newest, LEAGUE_HISTORY)
    if new != old:
        save_json(FILE, {"leagues": new})
        _kept[:] = [new]
        from .. import gamesnap
        gamesnap.reset()
    return new
