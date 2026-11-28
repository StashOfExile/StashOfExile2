"""3.3.0 owner: Play Time - how long you play each day, split into active and AFK time and by where you were (maps,
hideout, town, campaign), with deaths, trades and levels, and your Wealth gain per active hour.

Everything comes from Client.txt, read on this PC; only counts and seconds are kept (playtime.json), never a name.
How the time is counted:
- A game run starts at the log's "LOG FILE OPENING" line. Time between two log lines counts when the gap is under
  GAP seconds; a longer gap means the game was closed or left alone, and it doesn't count.
- AFK time runs from "AFK mode is now ON" to "AFK mode is now OFF" (or the end of the run).
- Where you were comes from each "Generating level ... area" line (maplib.area_kind).
The file is read once in full, then only from where the last read ended."""
import os
import re
import time
from datetime import datetime

from .config import load_json, save_json

FILE = "playtime.json"
GAP = 20 * 60                       # longer than this with no log line: not played
_TS = re.compile(rb"^(\d{4})/(\d\d)/(\d\d) (\d\d):(\d\d):(\d\d)")
_AREA = re.compile(rb'Generating level (\d+) area "([^"]+)" with seed (\d+)')
_SLAIN = re.compile(rb"\] : (.+?) has been slain\.")
_LEVEL = re.compile(rb"\] : (.+?) \(.+?\) is now level (\d+)")
KINDS = ("map", "hideout", "town", "other")
FIELDS = ("played", "afk") + KINDS + ("deaths", "trades", "buys", "levels", "runs")


def _day():
    return dict.fromkeys(FIELDS, 0)


def _ts(raw):
    m = _TS.match(raw)
    if not m:
        return None
    try:
        return time.mktime(tuple(int(x) for x in m.groups()) + (0, 0, -1))
    except (OverflowError, ValueError):
        return None


class Reader:
    """Reads Client.txt into per-day counts. state = the saved dict ({"pos", "days", "st"})."""

    def __init__(self, state=None, mine=None):
        s = state or {}
        self.pos = int(s.get("pos") or 0)
        self.days = s.get("days") or {}
        st = s.get("st") or {}
        self.last, self.afk, self.kind = st.get("last"), bool(st.get("afk")), st.get("kind") or "other"
        self.mine = {n.lower() for n in (mine or ())}         # your own characters: their deaths count

    def state(self):
        return {"pos": self.pos, "days": self.days, "st": {"last": self.last, "afk": self.afk, "kind": self.kind}}

    def _add(self, t0, t1):
        """Seconds from t0 to t1 into the days they fall on (split at midnight)."""
        while t0 < t1:
            d = datetime.fromtimestamp(t0)
            nxt = datetime(d.year, d.month, d.day).timestamp() + 86400
            end = min(t1, nxt)
            day = self.days.setdefault(d.strftime("%Y-%m-%d"), _day())
            secs = end - t0
            day["played"] += secs
            day[self.kind if self.kind in KINDS else "other"] += secs
            if self.afk:
                day["afk"] += secs
            t0 = end

    def _count(self, ts, key, n=1):
        day = self.days.setdefault(datetime.fromtimestamp(ts).strftime("%Y-%m-%d"), _day())
        day[key] = day.get(key, 0) + n

    def line(self, raw):
        ts = _ts(raw)
        if ts is None:
            return
        if b"***** LOG FILE OPENING *****" in raw:
            self.last, self.afk, self.kind = ts, False, "other"
            return
        if self.last is not None and 0 <= ts - self.last <= GAP:
            self._add(self.last, ts)
        self.last = ts
        if b"AFK mode is now ON" in raw:
            self.afk = True
        elif b"AFK mode is now OFF" in raw:
            self.afk = False
        elif b"Generating level " in raw:
            m = _AREA.search(raw)
            if m:
                try:
                    from .maplib import area_kind
                    self.kind = area_kind(m.group(2).decode("utf-8", "replace"), int(m.group(3)), int(m.group(1)))
                except Exception:
                    self.kind = "other"
                if self.kind == "map":
                    self._count(ts, "runs")
        elif b" has been slain." in raw:
            m = _SLAIN.search(raw)
            if m and m.group(1).decode("utf-8", "replace").strip().lower() in self.mine:
                self._count(ts, "deaths")
        elif b"Trade accepted." in raw:
            self._count(ts, "trades")
        elif b"@From " in raw and b"I would like to buy" in raw:
            self._count(ts, "buys")
        elif b" is now level " in raw:
            m = _LEVEL.search(raw)
            if m and m.group(1).decode("utf-8", "replace").strip().lower() in self.mine:
                self._count(ts, "levels")

    def read(self, path, save_every=None):
        """Reads from the last position to the end. -> days changed (bool)."""
        try:
            size = os.path.getsize(path)
        except OSError:
            return False
        if size < self.pos:                                   # (a new or cut file: start over)
            self.pos, self.days, self.last = 0, {}, None
        if size == self.pos:
            return False
        n = 0
        with open(path, "rb") as f:
            f.seek(self.pos)
            for raw in f:
                if not raw.endswith(b"\n"):
                    break                                      # (a half-written last line: next time)
                self.line(raw)
                self.pos += len(raw)
                n += 1
                if not n % 2000:                               # (r74: a 600 MB log froze the app - the window
                    time.sleep(0.001)                          # thread gets its turn every 2000 lines)
                if save_every and not n % 500000:              # (progress kept: a closed app reads on from here)
                    save_every(self.state())
        return True


def refresh(path, mine=None):
    """Reads what's new in Client.txt and saves the counts. -> the days. Safe on a background thread."""
    r = Reader(load_json(FILE, {}), mine)
    if path and r.read(path, save_every=lambda st: save_json(FILE, st)):
        save_json(FILE, r.state())
    return r.days


def days():
    return (load_json(FILE, {}) or {}).get("days") or {}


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
