"""Talking to the trade site: the rate limiter and call().

Part of StashOfExile2. Split out of the single-file app in 1.37 (see the launcher's VERSION HISTORY)."""

import collections
import math
import requests
import threading
import time
from datetime import datetime
from urllib.parse import urlsplit
from . import buglog, ratewatch
from .config import APP_VERSION, HEADERS, load_json, save_json, SETTINGS


# ------------------------------------------------------------------ networking + rate limiting
# The trade site tells us its limits and how much of them we have used in the response headers:
#   X-Rate-Limit-Rules: Ip,Account       X-Rate-Limit-Ip: 30:300:600  (max hits : seconds : penalty seconds)
#   X-Rate-Limit-Ip-State: 12:300:0      (hits so far : seconds : seconds still restricted)
# The limiter keeps a list of recent hits per kind of request (search / fetch / other) and waits
# BEFORE a request would go over any limit, so we never trigger the 5-10 minute penalties.
PACE = {
    # margin: fraction of every limit we keep unused; gap: minimum seconds between two searches
    # cap300: most searches (and most fetches) we allow ourselves per 5 minutes - real 429s came at 10-15 even though
    #         the site reports 30, so this is deliberately lower. Every penalty lowers it by 1 (never below 3).
    #         2.105.0: 15 - half the site's 30 (the trade site in your browser counts against the same limit).
    # 2.119.0 (UX pass): one fixed pace (was Fast / Balanced / Gentle in Settings) - this is the old Balanced
    # 2.123.1 (feedback: penalties at 9-15 searches per 5 min): the site also has a rule it doesn't report (a 429
    #   with Retry-After 600 and no X-Rate-Limit headers, at 15, then 14 and 9 per 5 min after a first penalty).
    #   cap300 12 by default; after such a 429 the app learns a lower cap (what it had sent, minus 3) for a day, and
    #   for 30 minutes after any penalty it allows at most 5 per 5 minutes.
    "margin": 0.15, "gap": 4.0, "cap300": 12,
}
COOLDOWN_CAP300 = 5                 # most searches / fetches per 5 minutes while cooling down after a penalty


DEFAULT_RULES = {   # used until the first response tells us the real numbers (values from the live site)
    "search": [(5, 10, 60), (15, 60, 300), (30, 300, 600), (600, 21600, 3600)],
    "fetch":  [(12, 4, 10), (16, 12, 60), (50, 300, 600), (1000, 21600, 3600)],
    "other":  [(4, 10, 60), (10, 60, 300)],
    "exchange": [(5, 10, 60), (15, 60, 300), (30, 300, 600)],      # 2.72.1: the bulk exchange (its own limits)
}


COOLDOWN_AFTER_PENALTY = 1800  # after a 429, stay extra careful for 30 minutes (2.123.1: was 15)
# 3.4.1 (GGG developer guidelines, 12 Nov 2026: "Any HTTP 4xx response counts as invalid", 401, 403 and 429 too, and
# too many in a short period restricts access): BAD_4XX_MAX refused requests within BAD_4XX_WINDOW seconds pause
# every trade site request for BAD_4XX_PAUSE seconds, like a 429 - never a retry.
BAD_4XX_MAX, BAD_4XX_WINDOW, BAD_4XX_PAUSE = 3, 60, 60


def per_text(p):
    return f"{p}s" if p < 60 else f"{p // 60} min" if p < 3600 else f"{p // 3600} h"


def fmt_stamp(ts):
    """'Oct 11, 3:42 PM' in your local time."""
    if not ts:
        return ""
    d = datetime.fromtimestamp(ts)
    h = d.hour % 12 or 12
    return f"{d.strftime('%b')} {d.day}, {h}:{d.minute:02d} {'AM' if d.hour < 12 else 'PM'}"


def rl_log(text):
    """2.115.0: rate limits go to the one log (buglog, "net"), like every other problem."""
    try:
        from . import buglog
        buglog.record("net", "rate limit", detail=text)
    except Exception:
        buglog.caught()


class Limiter:
    def __init__(self):
        self.lock = threading.RLock()
        # Held only for quick counting: never a file write, a log line, Tk or STATUS. The window reads with a short
        # wait and keeps the last answer, so a stuck worker can't freeze the app - the 9 Dec "Not Responding".
        self._save_lock = threading.Lock()           # one rate_state.json write at a time, newest data last
        self._last_state = {"blocked_until": 0.0, "wait_until": 0.0, "why": "", "cooldown_until": 0.0,
                            "penalties": 0, "hidden": None}
        self._last_usage = {}
        self._last_own = {}
        self.rules = {k: list(v) for k, v in DEFAULT_RULES.items()}
        self.hits = {k: [] for k in DEFAULT_RULES}
        self.last = {k: 0.0 for k in DEFAULT_RULES}
        self.blocked_until = 0.0
        self.cooldown_until = 0.0
        self.wait_until, self.wait_reason = 0.0, ""
        self.penalties = 0
        self.extra_margin = 0.0                      # grows with every penalty and never shrinks during a session
        self.hidden_cap = {}                         # 2.123.1: cls -> most per 5 min, learned from an unreported 429
        self.seen_rules = {}
        self.watch = ratewatch.Watch()               # what the site last reported: the warning before a limit
        self.recent = collections.deque(maxlen=40)   # last requests with what the server said - dumped on a 429
        self.bad_4xx = collections.deque(maxlen=BAD_4XX_MAX)   # 3.4.1: when the last refused (4xx) requests came
        self.saved_at = 0.0
        self.last_penalty = 0.0
        self.started = time.time()
        self.sent_total = 0
        self._load()

    # ---- remember the request history and penalty clock across restarts (rate_state.json)
    def _load(self):
        d = load_json("rate_state.json", {})
        now = time.time()
        try:
            for cls in self.hits:
                self.hits[cls] = [t for t in d.get("hits", {}).get(cls, []) if now - t < 21600]
            self.blocked_until = float(d.get("blocked_until", 0))
            self.cooldown_until = float(d.get("cooldown_until", 0))
            self.last_penalty = float(d.get("last_penalty", 0))
            self.penalties = int(d.get("penalties", 0)) if now - self.last_penalty < 86400 else 0
            self.extra_margin = float(d.get("extra_margin", 0)) if now - self.last_penalty < 86400 else 0.0
            self.hidden_cap = {k: int(v) for k, v in (d.get("hidden_cap") or {}).items()} \
                if now - self.last_penalty < 86400 else {}
            for cls in self.hits:
                if self.hits[cls]:
                    self.last[cls] = max(self.hits[cls])
        except Exception:
            buglog.caught()

    def _save(self, force=False):
        """Write rate_state.json. Never call it while holding self.lock: the copy is taken under the lock, the file
        is written outside it, so a slow disk never holds up the window."""
        now = time.time()
        if not force and now - self.saved_at < 5:
            return
        self.saved_at = now
        with self._save_lock:
            with self.lock:
                now = time.time()
                data = {"hits": {k: [t for t in v if now - t < 21600] for k, v in self.hits.items()},
                        "blocked_until": self.blocked_until, "cooldown_until": self.cooldown_until,
                        "penalties": self.penalties, "extra_margin": self.extra_margin,
                        "last_penalty": self.last_penalty, "hidden_cap": dict(self.hidden_cap)}
            save_json("rate_state.json", data)

    @staticmethod
    def cls_of(method, url):
        return ("search" if "/search/" in url else "fetch" if "/fetch/" in url else
                "exchange" if "/exchange/" in url else "other")

    def _pace(self, cls=None):
        pc = dict(PACE)
        pc["margin"] += self.extra_margin
        if time.time() < self.cooldown_until:           # recently penalised: slower and with a bigger safety margin
            pc["margin"] += 0.15
            pc["gap"] *= 2
        pc["margin"] = min(0.6, pc["margin"])
        pc["cap300"] = max(3, pc["cap300"] - self.penalties)
        if cls in self.hidden_cap:
            pc["cap300"] = min(pc["cap300"], self.hidden_cap[cls])
        if time.time() < self.cooldown_until:
            pc["cap300"] = min(pc["cap300"], COOLDOWN_CAP300)
        return pc

    def _window(self, cls, period, now):
        return sorted(t for t in self.hits[cls] if now - t < period)

    def _need_wait(self, cls, now):
        pc = self._pace(cls)
        gap = pc["gap"] if cls == "search" else 1.0
        wait, why = self.last[cls] + gap - now, "pacing"
        for mx, period, _pen in self.rules[cls]:
            allowed = max(1, mx - max(1, math.ceil(mx * pc["margin"])))
            if period == 300 and cls in ("search", "fetch"):
                allowed = min(allowed, pc["cap300"])
            win = self._window(cls, period, now)
            if len(win) + 1 > allowed:
                need = len(win) - allowed + 1
                w = win[need - 1] + period - now + 0.3
                if w > wait:
                    wait, why = w, f"{cls} limit {len(win)}/{mx} per {per_text(period)}"
        return wait, why

    def acquire(self, cls):
        """Block until one more request of this kind is safe, then reserve it. While the site blocks us, a search,
        fetch or exchange request raises RateLimited instead."""
        while True:
            with self.lock:
                now = time.time()
                if now < self.blocked_until and cls != "other":
                    # Rate limited: a search is not sent, and it does not wait here to go out when the block lifts -
                    # the person presses Search again after the wait (never an automatic retry).
                    raise RateLimited(f"{SLOW_DOWN} - try again in {int(math.ceil(self.blocked_until - now))} s")
                if now < self.blocked_until:        # the start's data lists: they wait, as they always did
                    wait, why = self.blocked_until - now, "the trade site asked us to slow down"
                else:
                    wait, why = self._need_wait(cls, now)
                if wait <= 0:
                    self.hits[cls].append(now)
                    self.sent_total += 1
                    self.last[cls] = now
                    self.wait_until, self.wait_reason = 0.0, ""
                    cut = now - 21700
                    self.hits[cls] = [t for t in self.hits[cls] if t > cut]
                else:
                    self.wait_until, self.wait_reason = now + wait, why
            if wait <= 0:
                self._save()                        # after the lock is let go: the reservation above is already made
                return
            time.sleep(min(wait, 0.5))

    def update(self, cls, headers):
        """Learn the real limits and how much has been used from the response headers."""
        try:
            now = time.time()
            parsed, _retry = self.watch.feed(cls, headers, now)      # ratewatch: the one reader of these headers
            if not parsed:
                return
            rules, states = ratewatch.by_window(parsed)
            note = ""
            with self.lock:
                self.recent.append((now, cls, {k: v for k, v in headers.items() if k.lower().startswith("x-rate-limit")}))
                if rules:
                    self.rules[cls] = sorted(rules.values(), key=lambda r: r[1])
                    if self.seen_rules.get(cls) != self.rules[cls]:
                        self.seen_rules[cls] = list(self.rules[cls])
                        note = f"limits the site reports for {cls}: " + ", ".join(f"{mx} per {per}s (penalty {pen}s)" for mx, per, pen in self.rules[cls])
                prev = 0
                for per in sorted(states):
                    cur, restricted = states[per]
                    if restricted > 0:
                        self.blocked_until = max(self.blocked_until, now + restricted + 1)
                    own = len(self._window(cls, per, now))
                    if cur > own:       # hits we didn't make (another tool, an earlier session) - add as phantoms
                        stamp = now if prev == 0 else now - prev - 1
                        self.hits[cls].extend([stamp] * (cur - own))
                    prev = per
            if note:
                rl_log(note)                        # the log file is written outside the lock
        except Exception:
            buglog.caught()

    def log_429(self, cls, url, headers, retry_after, body=""):
        """Write down everything needed to see why we were limited: what we thought we'd used vs what the server said."""
        try:
            with self.lock:
                now = time.time()
                lines = [f"=== {time.strftime('%Y-%m-%d %H:%M:%S')}  429 on {cls}  ({url.split('/api/')[-1][:60]})  Retry-After {retry_after}s  [v{APP_VERSION}]",
                         f"    extra margin {self.extra_margin:.2f}, penalties so far {self.penalties}",
                         f"    app running for {int(time.time() - self.started)}s, sent {self.sent_total} requests since it started; "
                         f"in the last 300s: search {len(self._window('search', 300, time.time()))}, fetch {len(self._window('fetch', 300, time.time()))}, other {len(self._window('other', 300, time.time()))}",
                         "    our own count per rule (hits/max per seconds): " +
                         ", ".join(f"{h}/{mx} per {per}s" for h, mx, per in self.usage(cls)),
                         "    rate-limit headers on the 429: " + "; ".join(f"{k}={v}" for k, v in headers.items()   # 2.89.3:
                                                                       if k.lower().startswith("x-rate-limit") or        # never
                                                                       k.lower() == "retry-after"),                     # cookies
                         "    body on the 429: " + (body or "").replace("\n", " ")[:300]]
                for t, c, hd in list(self.recent)[-12:]:
                    st = "; ".join(f"{k}={v}" for k, v in hd.items() if k.lower().endswith("state"))
                    lines.append(f"    {now - t:6.1f}s ago  {c:6} {st}")
            rl_log("\n".join(lines))
        except Exception:
            buglog.caught()

    def penalized(self, retry_after, cls=None, hidden=False):
        """hidden (2.123.1): the 429 came with no X-Rate-Limit state - a rule the site doesn't report. Learn a cap
        under what we had sent in the last 5 minutes."""
        with self.lock:
            if hidden and cls in ("search", "fetch"):
                sent = len(self._window(cls, 300, time.time()))
                self.hidden_cap[cls] = max(3, min(self.hidden_cap.get(cls, 99), sent - 3))
            self.extra_margin = min(0.4, self.extra_margin + 0.10)
            now = time.time()
            self.blocked_until = max(self.blocked_until, now + retry_after + 1)
            self.cooldown_until = self.blocked_until + COOLDOWN_AFTER_PENALTY
            self.penalties += 1
            self.last_penalty = now
        self._save(force=True)

    def refused(self, now=None):
        """3.4.1: a 4xx answer (not 429, which penalized() handles). -> seconds to pause (0: go on)."""
        now = time.time() if now is None else now
        with self.lock:
            self.bad_4xx.append(now)
            if len(self.bad_4xx) >= BAD_4XX_MAX and now - self.bad_4xx[0] <= BAD_4XX_WINDOW:
                self.blocked_until = max(self.blocked_until, now + BAD_4XX_PAUSE)
                self.bad_4xx.clear()
                return BAD_4XX_PAUSE
        return 0

    # The window's reads: wait at most READ_WAIT for the lock, else answer with the last known numbers. The lock is
    # only ever held for quick counting, so this is a guard, never the usual path.
    READ_WAIT = 0.05

    def usage(self, cls):
        """[(hits in window, max, period)] for every rule of this kind of request."""
        now = time.time()
        if not self.lock.acquire(timeout=self.READ_WAIT):
            return list(self._last_usage.get(cls, []))
        try:
            out = [(len(self._window(cls, per, now)), mx, per) for mx, per, _ in self.rules[cls]]
            self._last_usage[cls] = out
            return out
        finally:
            self.lock.release()

    def own_use(self, cls="search"):
        """(searches sent in the last 5 minutes, the most the app allows itself there now) - r140 owner: the card
        warns before the app has to hold a search back."""
        now = time.time()
        if not self.lock.acquire(timeout=self.READ_WAIT):
            return self._last_own.get(cls, (0, PACE["cap300"]))
        try:
            out = len(self._window(cls, 300, now)), self._pace(cls)["cap300"]
            self._last_own[cls] = out
            return out
        finally:
            self.lock.release()

    def usage_ratio(self, cls="search"):
        return max((h / mx for h, mx, _ in self.usage(cls)), default=0)

    def state(self):
        """Read from the window on every poll: never waits long on the lock - see READ_WAIT."""
        if self.lock.acquire(timeout=self.READ_WAIT):
            try:
                self._last_state = {"blocked_until": self.blocked_until, "wait_until": self.wait_until,
                                    "why": self.wait_reason, "cooldown_until": self.cooldown_until,
                                    "penalties": self.penalties,
                                    "hidden": min(self.hidden_cap.values()) if self.hidden_cap else None}
            finally:
                self.lock.release()
        s = self._last_state
        now = time.time()
        cool = max(0, s["cooldown_until"] - now)
        careful = (f"at most {COOLDOWN_CAP300} searches per 5 min for {int(cool // 60) + 1} min" if cool else "")
        if s["hidden"] is not None and not careful:
            careful = f"at most {s['hidden']} per 5 min today"
        return {"blocked": max(0, s["blocked_until"] - now), "wait": max(0, s["wait_until"] - now),
                "why": s["why"], "cooldown": cool, "penalties": s["penalties"], "careful": careful}


_STATUS_HOOK = [lambda s: None]     # the window puts its own function here


def STATUS(s):
    _STATUS_HOOK[0](s)


SLOW_DOWN = "The trade site asked us to slow down"       # how every RateLimited message starts


def trade_site(url):
    """Is this address the trade site's?"""
    try:
        host = (urlsplit(str(url)).hostname or "").lower()
    except ValueError:
        return False
    return host == "pathofexile.com" or host.endswith(".pathofexile.com")


class RateLimited(RuntimeError):
    """3.0.7 (GGG policy): the trade site said 429, or it is still blocking us (Limiter.acquire). The request is NOT
    tried again by the app - the person presses Search again after the wait."""


class Refused(RuntimeError):
    """The site said 4xx or 5xx. status: the HTTP status; code: GGG's error code from the reply's JSON, or None.
    GGG's developer guidelines: decide on the code, never on the message."""

    def __init__(self, note, status=None, code=None):
        super().__init__(note)
        self.status, self.code = status, code


def error_code(r):
    """GGG's error code in a refused reply, {"error": {"code": 2, ...}} -> 2; None when there is none."""
    try:
        code = (r.json().get("error") or {}).get("code")
    except Exception:
        buglog.caught()                                 # a reply that isn't JSON: no code
        return None
    return code if isinstance(code, int) else None


LIMITER = Limiter()


def rate_blocked_text():
    """'⏳ Rate limited: you can search again in 4:12.' while the trade site blocks searches, else ''."""
    from .util import mmss
    left = LIMITER.state()["blocked"]
    return ratewatch.blocked_text(mmss(math.ceil(left))) if left > 0 else ""


class TradeOff(RateLimited):
    """The board said trade site requests are off for every install (online/tradeswitch.py). Nothing is sent."""


def call(method, url, **kw):
    from .online import tradeswitch
    if tradeswitch.off() and trade_site(url):
        STATUS(tradeswitch.OFF_TEXT)
        raise TradeOff(tradeswitch.OFF_TEXT)
    cls = LIMITER.cls_of(method, url)
    # (one try: a 429 stops here, never an automatic retry)
    LIMITER.acquire(cls)
    r = requests.request(method, url, headers=HEADERS, timeout=25, allow_redirects=False, **kw)
    hops = 0
    while r.status_code in (301, 302, 303, 307, 308) and r.headers.get("Location") and hops < 3:
        hops += 1                                   # follow redirects ourselves, KEEPING the method (POST must stay POST)
        url = requests.compat.urljoin(url, r.headers["Location"])
        r = requests.request(method, url, headers=HEADERS, timeout=25, allow_redirects=False, **kw)
    LIMITER.update(cls, r.headers)
    try:                                            # 2.116.0: Debug mode - every request, its answer and time
        from . import buglog
        buglog.STATS["requests"] += 1
        ms = int(r.elapsed.total_seconds() * 1000) if getattr(r, "elapsed", None) else 0
        if ms > 3000:
            buglog.STATS["slow_requests"] += 1
        if buglog.debug_on():
            buglog.debug(f"{method} {cls}", f"{r.status_code} in {ms} ms  {requests.compat.urlparse(url).path}")
    except Exception:
        buglog.caught()
    if r.status_code == 429:
        retry = ratewatch.retry_after(r.headers)
        if retry is None:
            retry = max(60, ratewatch.blocked_seconds(ratewatch.parse(r.headers)))
        LIMITER.log_429(cls, url, r.headers, retry, r.text)
        LIMITER.penalized(retry, cls, hidden=not any(k.lower().endswith("-state") for k in r.headers))
        msg = f"{SLOW_DOWN} - try again in {retry} s"
        STATUS(msg)
        raise RateLimited(msg)
    if 400 <= r.status_code < 500:                  # 3.4.1: refused requests in a row pause, like a 429
        pause = LIMITER.refused()
        if pause:
            rl_log(f"{BAD_4XX_MAX} refused requests within {BAD_4XX_WINDOW} s: paused {pause} s")
            msg = f"{SLOW_DOWN} - try again in {pause} s"
            STATUS(msg)
            raise RateLimited(msg)
    if r.status_code >= 400:
        note = f"{r.status_code} for {method} {url}  | server said: {r.text[:200].strip()!r}"
        try:
            from . import buglog                                     # 2.115.0: the one log
            keep = {k: v for k, v in r.headers.items()          # 2.89.2: only the rate-limit ones - never
                    if k.lower().startswith("x-rate-limit") or k.lower() == "retry-after"}   # cookies
            buglog.record("net", f"HTTP {r.status_code}", detail=note + f"  | headers: {keep}")
        except Exception:
            buglog.caught()
        raise Refused(note, r.status_code, error_code(r))
    return r.json()
