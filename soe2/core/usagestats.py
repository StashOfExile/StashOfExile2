"""Usage Statistics, owner 14 Dec 2026: its own switch, opt-in, off until you turn it on.

Counts on this PC which pages you opened and which tools you used, each week. Once a week the last full week's counts
and the app version go to the board, with no ID of any kind. Off: nothing is counted and nothing is sent, and the
counts kept so far are deleted.

  count(kind, name, state) -> state, with one more page or tool use; kind is "pages" or "tools"
  roll(state, week)        -> state, with a finished week set aside to send
  report(state, version)   -> the body to send, or None
  sent(state, week)        -> state, with that week's report gone

The functions take and give the saved state, a dict, so nothing here reads files, the clock or settings: the app's
side is soe2/online/usagestats_send.py. No tkinter here."""
import datetime

KINDS = ("pages", "tools")
CAP = 500                         # uses of one name in a week; the board caps the same
MAX_NAMES = 100                   # names in one week's report
# the tools counted, each a key press or button that runs one; the board takes these names only
TOOLS = ("Read Key", "Item copy", "Regex key", "Quick link key", "Boss Ledger key", "Go to anything", "Drawer key",
         "Calculator", "Notes")
# poll_events' event kind -> the tool it is
EVENT_TOOLS = {"look": "Read Key", "clipread": "Item copy", "regexkey": "Regex key", "quicklink": "Quick link key",
               "ledger_key": "Boss Ledger key", "goto": "Go to anything", "drawer": "Drawer key"}


def week_of(day):
    """A date or datetime -> its ISO week, like "2026-W51"."""
    y, w, _d = day.isocalendar()
    return f"{y}-W{w:02d}"


def this_week(now=None):
    return week_of(now or datetime.datetime.now(datetime.timezone.utc))


def _fresh(week):
    return {"week": week, "pages": {}, "tools": {}, "done": None}


def _clean(state, week):
    s = state if isinstance(state, dict) else {}
    out = _fresh(str(s.get("week") or week))
    for k in KINDS:
        got = s.get(k) if isinstance(s.get(k), dict) else {}
        out[k] = {str(n): min(CAP, int(v)) for n, v in got.items() if isinstance(v, int) and v > 0}
    d = s.get("done")
    if isinstance(d, dict) and d.get("week"):
        out["done"] = {"week": str(d["week"]), **{k: dict(d.get(k) or {}) for k in KINDS}}
    return out


def roll(state, week):
    """A new week: the week before is set aside to send, replacing an older one never sent."""
    s = _clean(state, week)
    if s["week"] != week:
        if any(s[k] for k in KINDS):
            s["done"] = {"week": s["week"], "pages": s["pages"], "tools": s["tools"]}
        s.update(week=week, pages={}, tools={})
    return s


def count(kind, name, state, week):
    s = roll(state, week)
    name = str(name or "").strip()
    if kind not in KINDS or not name or len(name) > 60:
        return s
    got = s[kind]
    if name not in got and len(s["pages"]) + len(s["tools"]) >= MAX_NAMES:
        return s
    got[name] = min(CAP, got.get(name, 0) + 1)
    return s


def report(state, version):
    d = (state or {}).get("done") if isinstance(state, dict) else None
    if not isinstance(d, dict) or not d.get("week"):
        return None
    return {"week": d["week"], "v": str(version)[:20], "pages": dict(d.get("pages") or {}),
            "tools": dict(d.get("tools") or {})}


def sent(state, week):
    s = dict(state or {})
    if isinstance(s.get("done"), dict) and s["done"].get("week") == week:
        s["done"] = None
    return s
