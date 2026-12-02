"""How close the app is to the trade site's rate limits, read from the response headers.

The trade site sends its rules and their state with every answer:
    X-Rate-Limit-Rules: Ip,Account
    X-Rate-Limit-Ip: 5:10:60,15:60:300        most requests : window seconds : penalty seconds
    X-Rate-Limit-Ip-State: 4:10:0,12:60:0     requests used : window seconds : seconds still blocked
    Retry-After: 60                           on a 429: seconds until a request is accepted again

Pure: no Tk, no network, no clock of its own - `now` is passed in. net.Limiter feeds every answer to a Watch and
paces requests from the same parsed rules; the window asks the Watch what to say (app.update_limit_ui)."""
import collections
import threading

# ---- UI text (the limit line above Price Checks, Favorites and Bulk Pricing; the price card's reason)
RL_NEAR = "⚠ Near the rate limit: {used} of {max} requests used in {window}."
RL_BLOCKED = "⏳ Rate limited: you can search again in {wait}."
RL_WORD = "⏳ Rate limited"
RL_WHY = "The trade site pauses searches after too many requests in a short time."
RL_READY = "✓ Wait over: press Search again."

NEAR = 0.8                  # warn at this share of any window the site reported
NOTICE_SECONDS = 20         # how long one warning stays on the limit line

# One rule of one policy: `used` of `max` requests in `window` seconds; `penalty` seconds is what going over costs;
# `blocked` seconds is how long the site still refuses requests under this rule (0: not blocked).
Rule = collections.namedtuple("Rule", "name used max window penalty blocked")


def remaining(rule):
    """Requests left in this rule's window."""
    return max(0, rule.max - rule.used)


def share(rule):
    """Used / max, 0.0 - 1.0 and over."""
    return rule.used / rule.max if rule.max > 0 else 0.0


def _get(headers, name):
    """A header by name, any letter case (requests' headers do this already; a plain dict doesn't)."""
    try:
        v = headers.get(name)
    except Exception:
        return ""
    if v is None:
        low = name.lower()
        for k in headers:
            if str(k).lower() == low:
                v = headers[k]
                break
    return str(v) if v is not None else ""


def _triples(text):
    """'5:10:60,15:60:300' -> [(5, 10, 60), (15, 60, 300)]; a part that isn't three whole numbers is left out."""
    out = []
    for part in (text or "").split(","):
        bits = part.strip().split(":")
        if len(bits) != 3:
            continue
        try:
            out.append(tuple(int(b) for b in bits))
        except ValueError:
            continue
    return out


def parse(headers):
    """Every rule the answer reports, in the site's order: [Rule]. A rule with no state counts as 0 used; a state
    with no rule is left out (there is no max to compare with)."""
    out = []
    for name in (n.strip() for n in _get(headers, "X-Rate-Limit-Rules").split(",")):
        if not name:
            continue
        states = {per: (cur, blocked) for cur, per, blocked in _triples(_get(headers, f"X-Rate-Limit-{name}-State"))}
        for mx, per, pen in _triples(_get(headers, f"X-Rate-Limit-{name}")):
            cur, blocked = states.get(per, (0, 0))
            out.append(Rule(name, max(0, cur), mx, per, pen, max(0, blocked)))
    return out


def retry_after(headers):
    """Retry-After in whole seconds, or None when the answer has none (or it isn't a number)."""
    try:
        return max(0, int(float(_get(headers, "Retry-After").strip())))
    except ValueError:
        return None


def blocked_seconds(rules, retry=None):
    """Seconds until the site accepts a request again: the longest of every rule's block and Retry-After."""
    return max([r.blocked for r in rules] + [retry or 0] + [0])


def near(rules, at=NEAR):
    """The rules at or above `at` of their window, the fullest first."""
    return sorted((r for r in rules if r.max > 0 and share(r) >= at), key=share, reverse=True)


def by_window(rules):
    """What the limiter paces by: {window: (strictest max, window, penalty)} and {window: (most used, longest
    block)} over every policy."""
    limits, states = {}, {}
    for r in rules:
        if r.window not in limits or r.max < limits[r.window][0]:
            limits[r.window] = (r.max, r.window, r.penalty)
        cur, blocked = states.get(r.window, (0, 0))
        states[r.window] = (max(cur, r.used), max(blocked, r.blocked))
    return limits, states


def window_text(seconds):
    """10 -> '10 seconds', 60 -> '1 minute', 300 -> '5 minutes', 21600 -> '6 hours'."""
    n, word = ((seconds, "second") if seconds < 60 else (seconds // 60, "minute") if seconds < 3600 else
               (seconds // 3600, "hour"))
    return f"{n} {word}{'' if n == 1 else 's'}"


def near_text(rule):
    return RL_NEAR.format(used=rule.used, max=rule.max, window=window_text(rule.window))


def blocked_text(wait):
    """`wait`: the time left, already as text (util.mmss)."""
    return RL_BLOCKED.format(wait=wait)


class Watch:
    """The newest state the site reported per kind of request, and the one warning it is worth.

    feed() runs on the thread that made the request, notice() on the window thread - hence the lock."""

    def __init__(self):
        self.lock = threading.Lock()
        self.seen = {}              # kind -> (when, [Rule])
        self.quiet = {}             # (kind, rule name, window) -> no new warning for this window before then
        self.showing = None         # (Rule, shown until)

    def feed(self, kind, headers, now):
        """Remember what this answer says. -> ([Rule], Retry-After or None)."""
        rules = parse(headers)
        if rules:
            with self.lock:
                self.seen[kind] = (now, rules)
        return rules, retry_after(headers)

    def rules(self, now):
        """[(kind, Rule)] still true at `now`: a window that has run out since the answer says nothing any more."""
        with self.lock:
            return [(kind, r) for kind, (when, rules) in self.seen.items() for r in rules if now - when < r.window]

    def notice(self, now):
        """The rule to warn about, or None. One warning per window of a rule: it stays for NOTICE_SECONDS, then
        that rule is quiet until its window has passed - never one warning per search."""
        with self.lock:
            if self.showing and now < self.showing[1]:
                return self.showing[0]
            self.showing = None
            best = None
            for kind, (when, rules) in self.seen.items():
                for r in near(rules):
                    key = (kind, r.name, r.window)
                    if now - when >= r.window or now < self.quiet.get(key, 0):
                        continue
                    if best is None or share(r) > share(best[1]):
                        best = (key, r)
            if best is None:
                return None
            key, rule = best
            self.quiet[key] = now + max(rule.window, NOTICE_SECONDS)
            self.showing = (rule, now + NOTICE_SECONDS)
            return rule
