"""Stats page: the Overview's numbers, play time by day and best maps, from the session tracker's sessions and the
Map Profit log. No tkinter, no files: the page passes the sessions and the log lines in.

Time comes from the sessions, never from reading Client.txt. A session counts on the day it started, as on Play
Time; a map run counts on the day it ended. Profit and per hour are maps only: Map Profit's divines over the time
spent in those maps."""
from datetime import datetime

from . import leagues as LG

MIN_MAP_SECS = 60          # less map time than this gives no per hour, as Map Profit's own per hour


def _of_league(items, league):
    return LG.keep(items, league) if league else list(items)


def _day(ts):
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def _played(s):
    try:
        return max(0.0, float(s.elapsed()))
    except (AttributeError, TypeError, ValueError):
        return 0.0


def overview(sessions, runs, league=""):
    """-> {"played": secs, "maps": n, "avg_secs": map secs per map or None, "profit": div, "map_secs": secs,
    "per_hour": div per hour of maps or None}. league "" means every league."""
    ss, rs = _of_league(sessions, league), _of_league(runs, league)
    map_secs = sum(float(r.get("secs") or 0) for r in rs)
    profit = sum(float(r.get("div") or 0) for r in rs)
    return {"played": sum(_played(s) for s in ss), "maps": len(rs),
            "avg_secs": map_secs / len(rs) if rs else None, "profit": profit, "map_secs": map_secs,
            "per_hour": profit * 3600 / map_secs if map_secs >= MIN_MAP_SECS else None}


def by_day(sessions, runs, league=""):
    """-> [{"day": YYYY-MM-DD, "played": secs, "maps": n, "profit": div}], newest first. A day with maps and no
    session still shows, with no time played."""
    out = {}
    for s in _of_league(sessions, league):
        try:
            d = out.setdefault(_day(s.started), {"played": 0.0, "maps": 0, "profit": 0.0})
        except (AttributeError, TypeError, ValueError, OSError):
            continue
        d["played"] += _played(s)
    for r in _of_league(runs, league):
        try:
            d = out.setdefault(_day(r["t"]), {"played": 0.0, "maps": 0, "profit": 0.0})
        except (KeyError, TypeError, ValueError, OSError):
            continue
        d["maps"] += 1
        d["profit"] += float(r.get("div") or 0)
    return [dict(v, day=k) for k, v in sorted(out.items(), reverse=True)]


def best_maps(runs, league="", n=None):
    """-> [{"map", "runs", "avg", "total"}], best average profit first; runs with no map name are left out."""
    agg = {}
    for r in _of_league(runs, league):
        name = str(r.get("map") or "").strip()
        if not name:
            continue
        a = agg.setdefault(name, [0, 0.0])
        a[0] += 1
        a[1] += float(r.get("div") or 0)
    rows = [{"map": k, "runs": c, "avg": t / c, "total": t} for k, (c, t) in agg.items()]
    rows.sort(key=lambda x: (-x["avg"], -x["runs"], x["map"]))
    return rows[:n] if n else rows


def day_words(day):
    """2026-12-12 -> Sat 12 Dec, as Map Profit's daily view writes a day."""
    try:
        return datetime.strptime(day, "%Y-%m-%d").strftime("%a %d %b")
    except (TypeError, ValueError):
        return str(day or "")


def duration(secs):
    """31 h 12 m, 4 m 10 s, 0 m."""
    secs = int(secs or 0)
    h, m, s = secs // 3600, secs % 3600 // 60, secs % 60
    if h:
        return f"{h} h {m:02d} m"
    if s and m < 10:
        return f"{m} m {s:02d} s"
    return f"{m} m"
