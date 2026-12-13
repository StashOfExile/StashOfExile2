"""Price Checks › History: date headings, each check's date and time, how long ago, and where a league started.
No tkinter here.

r194 owner: "more organized date logging so a person can see their price checks history from something like league
start vs 3 months later, 10hrs ago, 1 day ago, 1 week ago, Month name, prior month name, prior month name, etc with
dates logged on every item"."""
import datetime as _dt

HOUR, DAY = 3600, 86400


def _day(ts):
    return _dt.datetime.fromtimestamp(ts).date()


def heading(ts, now):
    """Today, Yesterday, This week, then the month's name; a month of another year adds its year."""
    d, today = _day(ts), _day(now)
    days = (today - d).days
    if days <= 0:
        return "Today"
    if days == 1:
        return "Yesterday"
    if days < 7:
        return "This week"
    t = _dt.datetime.fromtimestamp(ts)
    return t.strftime("%B") if d.year == today.year else t.strftime("%B %Y")


def _n(n, one, many):
    return f"{n} {one if n == 1 else many} ago"


def ago(ts, now):
    """just now, 5 min ago, 10 hrs ago, 1 day ago, 1 week ago, 3 months ago."""
    s = max(0, int(now - (ts or 0)))
    if s < 60:
        return "just now"
    if s < HOUR:
        return f"{s // 60} min ago"
    if s < DAY:
        return _n(s // HOUR, "hr", "hrs")
    if s < 7 * DAY:
        return _n(s // DAY, "day", "days")
    if s < 30 * DAY:
        return _n(s // (7 * DAY), "week", "weeks")
    if s < 365 * DAY:
        return _n(s // (30 * DAY), "month", "months")
    return _n(s // (365 * DAY), "year", "years")


def stamp(ts, now, h24=True):
    """Dec 9, 23:41 or Dec 9, 11:41 PM, as the app's clock is set; another year adds the year."""
    t, today = _dt.datetime.fromtimestamp(ts), _day(now)
    day = f"{t.strftime('%b')} {t.day}" + (f", {t.year}" if t.year != today.year else "")
    clock = t.strftime("%H:%M") if h24 else t.strftime("%I:%M %p").lstrip("0")
    return f"{day}, {clock}"


def league_starts(events, now):
    """The start of every league in the calendar's events that has begun, newest first."""
    out = {float(e["start"]) for e in events or () if isinstance(e, dict) and e.get("kind") == "league"
           and isinstance(e.get("start"), (int, float)) and e["start"] <= now}
    return sorted(out, reverse=True)


def entries(recs, now, starts=()):
    """The History list, newest first -> [("head", text) | ("start", ts) | ("rec", rec)]. Each date heading comes
    once, before its first check. A league start sits between the checks after it and those before it; one older
    than every check is left out."""
    recs = sorted(recs, key=lambda r: -(r.get("time") or 0))
    oldest = (recs[-1].get("time") or 0) if recs else 0
    starts = [s for s in sorted(starts, reverse=True) if s >= oldest]
    out, last = [], None
    for r in recs:
        ts = r.get("time") or 0
        while starts and ts < starts[0]:
            out.append(("start", starts.pop(0)))
        h = heading(ts, now)
        if h != last:
            out.append(("head", h))
            last = h
        out.append(("rec", r))
    return out
