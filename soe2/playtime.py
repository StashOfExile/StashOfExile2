"""3.3.0 owner: Play Time - how long you play each day, split into active and AFK time and by where you were (maps,
hideout, elsewhere), with deaths and map runs, and your Wealth gain per active hour.

r75 owner: it comes from the session tracker's sessions (sessions.json and the running one) - the same time the
Leaderboards use. Client.txt is never read in full: with chat on it grows to hundreds of MB, and reading it froze
the app. A session counts on the day it started; its time is its active time (pauses taken out); AFK is the time in
the game's AFK mode while the session ran."""
from datetime import datetime

FIELDS = ("played", "afk", "map", "hideout", "other", "deaths", "runs")
MIN_RUN = 30                        # a visit shorter than this isn't a map run (as the tracker's Map stats)


def _day():
    return dict.fromkeys(FIELDS, 0)


def from_sessions(sessions, current=None, now=None):
    """Past sessions plus the running one -> {YYYY-MM-DD: counts}."""
    out = {}
    every = list(sessions) + ([current] if current is not None and current not in sessions else [])
    for s in every:
        try:
            k = datetime.fromtimestamp(s.started).strftime("%Y-%m-%d")
            d = out.setdefault(k, _day())
            d["played"] += s.elapsed(now)
            d["afk"] += s.afk_secs(now) if hasattr(s, "afk_secs") else 0
            d["map"] += sum(m.get("time", 0) for m in s.maps)
            d["hideout"] += s.hideout_time or 0
            d["other"] += s.other_time or 0
            d["deaths"] += s.deaths or 0
            d["runs"] += sum(1 for m in s.maps if m.get("time", 0) >= MIN_RUN)
        except (AttributeError, TypeError, ValueError, OSError):
            continue
    return out


def days(app=None):
    """The tracker's sessions, from the app when it has them loaded, else from sessions.json."""
    cur = getattr(app, "tk_session", None)
    ss = getattr(app, "tk_sessions", None)
    if ss is None:
        from .tracker import Sessions
        ss = Sessions()
    return from_sessions(ss.items, cur)


def totals(dd, since=None, until=None):
    """Sum of the days between since and until (YYYY-MM-DD, both kept)."""
    out = _day()
    for k, v in dd.items():
        if (since and k < since) or (until and k > until):
            continue
        for f in FIELDS:
            out[f] += v.get(f, 0)
    return out


def active(day):
    return max(0, day.get("played", 0) - day.get("afk", 0))


def hours(secs):
    h, m = int(secs // 3600), int(secs % 3600 // 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


def wealth_by_day():
    """Your net worth at the end of each day, from Wealth's snapshots: {YYYY-MM-DD: divines}."""
    try:
        from .wealth import WEALTH
        snaps = list(WEALTH.snapshots)
    except Exception:
        return {}
    out = {}
    for s in sorted(snaps, key=lambda s: s.get("ts") or 0):
        if s.get("ts") and s.get("total") is not None:
            out[datetime.fromtimestamp(s["ts"]).strftime("%Y-%m-%d")] = float(s["total"])
    return out


def gain_per_hour(dd, worth, since, until):
    """Divines gained per active hour between two days with a stash scan. -> (gain, active secs, per hour) or None
    when either day has no scan or there was no active time."""
    if since not in worth or until not in worth or until <= since:
        return None
    secs = sum(active(v) for k, v in dd.items() if since < k <= until)
    if secs <= 0:
        return None
    gain = worth[until] - worth[since]
    return gain, secs, gain / (secs / 3600)


def scanned_today(worth=None):
    """Has Wealth a snapshot from today? (the start-of-day scan)"""
    return datetime.now().strftime("%Y-%m-%d") in (worth if worth is not None else wealth_by_day())
