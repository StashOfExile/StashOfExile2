"""Per-league data: this league first, every old league kept, All leagues one pick away.

A page's League pick lists your league from Settings, then the other leagues its own entries name, newest first,
then All leagues. An entry saved before leagues were recorded names no league: it shows under All leagues only.
Used by Map Profit, Map Library's Your runs, the Dashboard and Farming Strategies' run log; the Boss Ledger's
entries carry the same "league" field."""
import re

ALL_LEAGUES = "All leagues"


def choices(current, entries=(), key="league", time_key="t"):
    """[current, other leagues these entries name (newest first), All leagues]; blanks are left out."""
    last = {}
    for e in entries:
        lg = (e.get(key) if isinstance(e, dict) else getattr(e, key, "")) or ""
        t = (e.get(time_key) if isinstance(e, dict) else getattr(e, time_key, 0)) or 0
        if lg and lg != ALL_LEAGUES:
            last[lg] = max(last.get(lg, 0), t)
    others = sorted((lg for lg in last if lg != current), key=lambda lg: -last[lg])
    return ([current] if current else []) + others + [ALL_LEAGUES]


def picked(value, current):
    """The league a pick means: "" for All leagues (no filter); an empty pick means your league."""
    v = (value or "").strip()
    if v == ALL_LEAGUES:
        return ""
    return v or (current or "")


def keep(entries, league, key="league"):
    """The entries of one league; every entry when league is "" (All leagues)."""
    if not league:
        return list(entries)
    out = []
    for e in entries:
        lg = e.get(key) if isinstance(e, dict) else getattr(e, key, "")
        if lg == league:
            out.append(e)
    return out


PLAIN = ("standard", "hardcore")


def challenge(league):
    """True for a challenge league's own name: not Standard or Hardcore, not an HC, SSF or private version."""
    low = str(league or "").strip().lower()
    return bool(low) and low not in PLAIN and not low.startswith(("hc ", "hardcore ", "ssf ")) \
        and "solo self-found" not in low and "(pl" not in low


def ask_switch(saved, leagues, newest, seen):
    """Ask "New league: X. Switch?" - once per league, only when the trade site lists a challenge league that
    wasn't its newest on the last start, and the player's own league is still listed. Never on a new install
    (nothing seen yet) and never for the league already set."""
    return bool(seen) and challenge(newest) and newest != seen and newest != saved and saved in (leagues or ())


def on_default(settings):
    """True while the player never picked a league: the app set it. SETTINGS["league_picked"] says so from now on. An
    install from before has no such mark: it counts as on the default when it has no league, or is on the league that
    was newest at its last start. Any other league, such as Standard, counts as picked."""
    picked_one = settings.get("league_picked")
    if picked_one is not None:
        return not picked_one
    lg = settings.get("league")
    return not lg or lg == settings.get("league_newest")


def default_move(settings, leagues, newest, listed=True, order=()):
    """The league the app sets by itself now, or "" to leave it. newest: the first challenge league in the trade
    site's list. listed: False when that list couldn't be had and only the permanent leagues are known: a player who
    has a league keeps it then. order: the leagues the app knows, oldest first, so nobody is moved to an older one."""
    lg = settings.get("league") or ""
    if not lg:
        return newest
    if not listed or newest == lg:
        return ""
    if lg not in (leagues or ()):
        return newest                                  # the league is over: picked or not, it can't be searched
    if not on_default(settings) or not challenge(newest):
        return ""
    order = list(order)
    if lg in order and newest in order and order.index(newest) < order.index(lg) and challenge(lg):
        return ""
    return newest


def starts():
    """{league: its start, unix seconds UTC}: nothing from before it can belong to it. GGG's launch times, kept in
    moneymakers.LEAGUE_STARTS beside the other league tables; a league that isn't listed takes the time the app first
    switched to it, saved in SETTINGS["league_since"]."""
    from ..moneymakers import LEAGUE_STARTS
    return dict(LEAGUE_STARTS)


PERMANENT = ("Standard", "Hardcore")


def is_new_league(league, newest):
    """True for the newest challenge league or its Hardcore and Solo Self-Found versions, never a permanent one:
    only such a league's start can be the time the app first switched to it."""
    lg, nw = str(league or ""), str(newest or "")
    return bool(nw) and nw in lg and lg not in PERMANENT


def started(league, since=None):
    """The league's start in unix seconds, or 0 when it isn't known, as for Standard."""
    if not league or league in PERMANENT:
        return 0
    return starts().get(league) or int((since or {}).get(league) or 0)


def in_time(at, league, since=None):
    """True when a time stamped `at`, rounded down to its day as the leaderboards keep it, can be in the league."""
    start = started(league, since)
    return not start or int(at or 0) >= start // 86400 * 86400


_STAMP = re.compile(rb"^\d{4}/\d\d/\d\d \d\d:\d\d:\d\d")


def log_offset(path, start, stamp_of):
    """Byte offset of the first Client.txt line at or after `start`, unix seconds, found by halving the file.
    stamp_of(start) gives that moment as the log writes it, in the player's own clock: "2026/12/11 14:00:00".
    Lines in the log only go forward in time, so only the league's part of a big log is ever read."""
    target = stamp_of(start).encode()
    with open(path, "rb") as f:
        f.seek(0, 2)
        lo, hi = 0, f.tell()
        while hi - lo > 65536:
            mid = (lo + hi) // 2
            f.seek(mid)
            f.readline()                                    # a line cut in half
            line = f.readline()
            while line and not _STAMP.match(line):       # a line with no time of its own: take the next one
                line = f.readline()
            if line and line[:19] < target:
                lo = mid
            else:
                hi = mid
        f.seek(lo)
        if lo:
            f.readline()
        while True:                                     # from lo, step to the first line at or after the start
            pos = f.tell()
            line = f.readline()
            if not line or (_STAMP.match(line) and line[:19] >= target):
                return pos
