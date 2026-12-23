"""3.3.0 owner: Calendar, a child of Dashboard. Leagues, Twitch Drops, events and races from the community board.
This file is the data and the sums; calendar_page.py draws it. 3.4.0 owner: reminders and your own events are gone
(they only worked while the app was open); migrations._calendar_reminders_gone_340 clears what they saved.

An event: {"id", "kind", "name", "start", "end", "link", "by", "note"}
  kind    one of KINDS. Every kind has a mark and a word: never told apart by color alone.
  start   when it begins, seconds since 1970. end is 0 when nobody set one.
  by      who posted it: "StashOfExile2" for a board event (3.4.1: never "Official", which could read as GGG's).

calendar.json keeps the board's last list on this PC. Board events are posted by admins only.
GGG policy: nothing is read from the game and no keys are sent."""
import calendar as _cal
import datetime as _dt
import time

from .config import load_json, save_json
from .core import links as LK

FILE = "calendar.json"
KINDS = {                      # kind: its mark, its word, the theme color it is drawn in
    "league": ("◆", "League", "orange"),
    "drops": ("▶", "Twitch Drops", "purple"),
    "event": ("★", "Event", "blue"),
    "race": ("⚑", "Race", "green"),
    "sale": ("%", "Stash Tab Sale", "good"),   # r75 owner: the board drafts it from the 3-week pattern, an admin confirms
}
ORDER = ("league", "drops", "event", "race", "sale")
FILTER_WORDS = {"league": "Leagues", "drops": "Twitch Drops", "event": "Events", "race": "Races",
                "sale": "Stash Tab Sales"}
DAY = 86400
NAME_MAX = 60
_STATE = None


def state():
    """What this PC keeps: the board's last list."""
    global _STATE
    if _STATE is None:
        d = load_json(FILE, {})
        if not isinstance(d, dict):
            d = {}
        d.setdefault("board", [])
        _STATE = d
    return _STATE


def save():
    return save_json(FILE, state())


def reset(data=None):
    """Tests: start from this."""
    global _STATE
    _STATE = None if data is None else data
    if data is not None:
        data.setdefault("board", [])


def mark(kind):
    return KINDS.get(kind, KINDS["event"])[0]


def word(kind):
    return KINDS.get(kind, KINDS["event"])[1]


def label(ev):
    """'◆ League': the mark and the word, together everywhere."""
    return f"{mark(ev.get('kind'))} {word(ev.get('kind'))}"


def events():
    """Every event this PC knows from the board, earliest first."""
    out = [dict(e, by="StashOfExile2" if e.get("by") in (None, "", "Official") else e["by"])   # (older boards say
           for e in state()["board"] if _ok(e)]                                                # "Official")
    return sorted(out, key=lambda e: (e["start"], e.get("name", "")))


def _ok(e):
    return isinstance(e, dict) and e.get("id") and isinstance(e.get("start"), (int, float)) and e.get("name")


def set_board(rows):
    """The board's list replaces the last one."""
    state()["board"] = [dict(e) for e in rows if _ok(e) and e.get("kind") in KINDS]
    save()


LINK_MAX, NOTE_MAX, BOARD_MAX = 300, 400, 200
BOARD_KINDS = ORDER


def clean_board_rows(rows):
    """What the board sent, kept only when it is plain and sane: the app never trusts a download as it comes."""
    from . import cleantext
    out = []
    if not isinstance(rows, list):
        return out
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x < 1e11     # noqa: E731
    for r in rows[:BOARD_MAX]:
        if not isinstance(r, dict):
            continue
        eid, name, link, note = r.get("id"), r.get("name"), r.get("link") or "", r.get("note") or ""
        if not (isinstance(eid, str) and 0 < len(eid) <= 20 and eid.startswith("b") and eid[1:].isdigit()):
            continue
        if r.get("kind") not in BOARD_KINDS or not isinstance(name, str) or not num(r.get("start")):
            continue
        name = " ".join(name.split())[:NAME_MAX]
        if not name or cleantext.problem(name) or not isinstance(link, str) or not isinstance(note, str):
            continue
        end = r.get("end") if num(r.get("end")) and r.get("end") >= r["start"] else 0
        if link and (len(link) > LINK_MAX or LK.check(link, "event") != LK.OK):     # A34: the one link check
            link = ""
        out.append({"id": eid, "kind": r["kind"], "name": name, "start": float(r["start"]), "end": float(end),
                    "link": link, "note": "" if cleantext.problem(note) else note[:NOTE_MAX], "by": "StashOfExile2"})
    return out


def pull(call=None):
    """Ask the board for its events. -> the cleaned rows, or None when it did not answer. Nothing is saved here:
    the window puts them in place with set_board, on its own thread."""
    from . import board as B
    if not B.configured():
        return None
    ok, res = (call or B.call)("GET", "/events")
    if not ok or not isinstance(res, dict):
        return None
    return clean_board_rows(res.get("events"))


def board_number(ev):
    """The board's own number for one of its events: 'b12' -> 12."""
    eid = str((ev or {}).get("id") or "")
    return int(eid[1:]) if eid.startswith("b") and eid[1:].isdigit() else 0


def event_body(kind, name, start, end=0, link="", note=""):
    """What an admin's Post Event sends, or a line saying what is wrong with it."""
    from . import cleantext
    name = " ".join(str(name or "").split())
    link = str(link or "").strip()
    if kind not in BOARD_KINDS:
        return "Pick what kind of event it is."
    if not name:
        return "It needs a name."
    if len(name) > NAME_MAX:
        return f"The name is over {NAME_MAX} letters."
    if cleantext.problem(name) or cleantext.problem(note):
        return "That wording is not allowed."
    if end and end < start:
        return "It ends before it starts."
    why = LK.check(link, "event") if link else LK.OK
    if link and (len(link) > LINK_MAX or why in (LK.R_HTTPS, LK.R_BAD, LK.R_LONG)):
        return "The link must start with https://"
    if why != LK.OK:
        return "The link: " + why + "."
    return {"kind": kind, "name": name, "start": int(start), "end": int(end or 0), "link": link,
            "note": str(note or "").strip()[:NOTE_MAX]}


# ---------------------------------------------------------------- days and words
def local_day(ts):
    return _dt.datetime.fromtimestamp(ts).date()


def span(ev):
    """The first and last day it is on, in this PC's time. One that ends at midnight is not on the day after."""
    a = local_day(ev["start"])
    b = local_day(ev["end"] - 1) if ev.get("end") and ev["end"] > ev["start"] else a
    return a, b


def on_day(evs, day):
    return [e for e in evs if span(e)[0] <= day <= span(e)[1]]


def lanes(evs, days):
    """owner, 23 Dec 2026: a week of the month view, line by line. An event of several days takes one line across all
    its days, above the one-day events. days: the week's days that are shown. -> (bars [(line, first, last, event)],
    {day: [(line, event)]} for the one-day events)"""
    taken, bars, ones = {d: set() for d in days}, [], {d: [] for d in days}
    if not days:
        return bars, ones

    def line(over):
        n = 0
        while any(n in taken[d] for d in over):
            n += 1
        for d in over:
            taken[d].add(n)
        return n
    spans = [(span(e), e) for e in evs]
    for (a, b), ev in sorted((x for x in spans if x[0][0] < x[0][1]), key=lambda x: (x[0][0], -x[0][1].toordinal())):
        over = [d for d in days if a <= d <= b]
        if over:
            bars.append((line(over), over[0], over[-1], ev))
    for (a, b), ev in spans:
        if a == b and a in ones:
            ones[a].append((line([a]), ev))
    return bars, ones


def weeks(year, month):
    """The month as weeks of 7 days, Monday first, with the days of the months beside it that share a week."""
    return _cal.Calendar(0).monthdatescalendar(year, month)


def step_month(year, month, by):
    n = year * 12 + (month - 1) + by
    return n // 12, n % 12 + 1


def month_name(year, month):
    return f"{_cal.month_name[month]} {year}"


def day_words(day):
    """'Fri 11 Dec'."""
    return f"{_cal.day_abbr[day.weekday()]} {day.day} {_cal.month_abbr[day.month]}"


def h24():
    """True when the app's clock shows 24 hours: the same choice as the clock in the app's corner."""
    try:
        from . import shell
        fmt = shell.CLOCK.get("format", "auto")
        return shell.windows_24h() if fmt == "auto" else fmt == "24"
    except Exception:
        return True


def clock(ts):
    """'8:00 PM' or '20:00', the way the app's own clock is set."""
    t = _dt.datetime.fromtimestamp(ts)
    return t.strftime("%H:%M") if h24() else t.strftime("%I:%M %p").lstrip("0")


def clock_hint():
    return "Like 20:00." if h24() else "Like 8pm or 8:30 PM."


MINUTE_STEP = 5


def clock_choices():
    """What the time pickers offer: (hours, minutes, AM and PM or nothing), in the app clock's own format."""
    mins = [f"{m:02d}" for m in range(0, 60, MINUTE_STEP)]
    if h24():
        return [f"{h:02d}" for h in range(24)], mins, []
    return [str(h) for h in (12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)], mins, ["AM", "PM"]


def clock_parts(hour, minute):
    """An hour and a minute as the three picker values: ('8', '30', 'PM') or ('20', '30', '')."""
    if h24():
        return f"{hour:02d}", f"{minute:02d}", ""
    return str(hour % 12 or 12), f"{minute:02d}", "PM" if hour >= 12 else "AM"


def clock_from_parts(hour, minute, half=""):
    """The pickers' three values back to (hour, minute), or None when one is not a number in range."""
    try:
        h, m = int(str(hour)), int(str(minute))
    except ValueError:
        return None
    if half in ("AM", "PM"):
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if half == "PM" else 0)
    if not (0 <= h <= 23 and 0 <= m <= 59):
        return None
    return h, m


def away(ts, now=None):
    """'in 9 days', 'tomorrow', 'in 3 hours', 'now'. Days are counted by the date, not by 24 hours."""
    now = time.time() if now is None else now
    d = (local_day(ts) - local_day(now)).days
    if d > 1:
        return f"in {d} days"
    if d == 1:
        return "tomorrow"
    if d < 0:
        return "over" if d < -1 else "yesterday"
    left = ts - now
    if left <= 0:
        return "now"
    if left < 3600:
        return f"in {max(1, int(left // 60))} min"
    return f"in {int(left // 3600)} hours" if left >= 7200 else "in 1 hour"


def live(ev, now=None):
    now = time.time() if now is None else now
    return ev["start"] <= now and bool(ev.get("end")) and now < ev["end"]


def over(ev, now=None):
    now = time.time() if now is None else now
    return now >= (ev["end"] if ev.get("end") else ev["start"] + 3600)


def when_line(ev, now=None):
    """The gray line beside an upcoming event: 'in 9 days · Fri 11 Dec', or 'Live · ends Fri 18 Dec'."""
    if live(ev, now):
        return f"Live · ends {day_words(local_day(ev['end']))}"
    return f"{away(ev['start'], now)} · {day_words(local_day(ev['start']))}"


def starts_line(ev, now=None):
    said = "Live" if live(ev, now) else away(ev["start"], now)      # (it said "over" while the event was on)
    return f"{day_words(local_day(ev['start']))}, {clock(ev['start'])} · {said}"


def ends_line(ev):
    if not ev.get("end"):
        return "Not set"
    return f"{day_words(local_day(ev['end']))}, {clock(ev['end'])}"


def upcoming(evs=None, now=None, n=3, kinds=None, started=True):
    """The next n that are not over, earliest first; a live one counts. started=False: only the ones still to start,
    for the Dashboard, where HAPPENING NOW shows the rest."""
    now = time.time() if now is None else now
    evs = events() if evs is None else evs
    out = [e for e in evs if not over(e, now) and (kinds is None or e.get("kind") in kinds)
           and (started or e["start"] > now)]
    return out[:n]


def matches(ev, q):
    q = " ".join(str(q or "").lower().split())
    if not q:
        return True
    hay = f"{ev.get('name', '')} {word(ev.get('kind'))} {ev.get('note', '')} {ev.get('by', '')}".lower()
    return all(part in hay for part in q.split())


def shown(evs, q="", kinds=None):
    return [e for e in evs if (kinds is None or e.get("kind") in kinds) and matches(e, q)]


def parse_clock(text):
    """'20:00' or '8pm' or '2030' -> (hour, minute), or None."""
    import re
    s = str(text or "").strip().lower().replace(".", ":")
    m = re.fullmatch(r"(\d{1,2})(?::?(\d{2}))?\s*(am|pm)?", s)
    if not m:
        return None
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if ap == "pm" else 0)
    if h > 23 or mi > 59:
        return None
    return h, mi


def at(day, hour=0, minute=0):
    """This PC's time on that day, as seconds since 1970."""
    return _dt.datetime(day.year, day.month, day.day, hour, minute).timestamp()


OVERLAY_DAYS = 7               # the overlay's line shows an event from a week before it starts until it is over


def overlay_text(now=None, evs=None):
    """The overlay's one line: the next event that is live or starts within a week, or "" when there is none.
    '◆ League: 1.0 Release · in 3 days'."""
    now = time.time() if now is None else now
    for ev in upcoming(evs, now, n=1):
        if live(ev, now):
            return f"{label(ev)}: {ev['name']} · live, ends {day_words(local_day(ev['end']))}"
        if ev["start"] - now <= OVERLAY_DAYS * DAY:
            return f"{label(ev)}: {ev['name']} · {away(ev['start'], now)}"
    return ""


def plan_goal_text(ev):
    """The words of the League Plan goal an event becomes: one you tick yourself."""
    return f"Be ready for {ev['name']} · {day_words(local_day(ev['start']))}"
