"""Odd prices (owner, 8 Dec 2026; claude/rules/price.md): a poe.ninja price far off its usual range is never shown
or counted as if it were normal, and judging it never adds a request. A price is odd when it is over 10 times, or
under a tenth of, the middle of the week poe.ninja already sent with it, or when a shard is priced above its own
orb. No UI code here."""

ODD = "! Odd price"
FAR = 10.0


def middle(values):
    """The middle value of a list (the median), or None for an empty one."""
    vals = sorted(v for v in values if v is not None)
    if not vals:
        return None
    n = len(vals)
    return vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2.0


def orb_names(shard):
    """The orb a shard belongs to, as the game may name it: "Regal Shard" -> "Regal Orb", "Orb of Regal"."""
    name = str(shard or "").strip()
    if not name.lower().endswith(" shard"):
        return []
    stem = name[:-len(" shard")].strip()
    return [f"{stem} Orb", f"Orb of {stem}"] if stem else []


def shard_over_orb(name, value, price_of):
    """True when a shard costs more than its whole orb. price_of(name) -> divines or None."""
    for orb in orb_names(name):
        whole = price_of(orb)
        if whole and value > whole:
            return True
    return False


def week_middle(value, points):
    """The middle of the week's prices in divines, from poe.ninja's 7 points (% against the first), or None."""
    pts = [p for p in (points or []) if p is not None]
    if len(pts) < 3 or pts[-1] <= -100:
        return None
    now = 1.0 + pts[-1] / 100.0
    return middle([value * (1.0 + p / 100.0) / now for p in pts if p > -100])


def check(name, value, price_of, points=None):
    """-> (odd, fair): is this price odd, and the price to count instead (None: leave it out of totals)."""
    if not value or value <= 0:
        return False, None
    mid = week_middle(value, points)
    far = bool(mid) and (value > mid * FAR or value < mid / FAR)
    if shard_over_orb(name, value, price_of):
        return True, (mid if mid and not shard_over_orb(name, mid, price_of) else None)
    return (True, mid) if far else (False, None)
