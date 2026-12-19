"""A86, owner 16 Dec 2026: a unique's poe.ninja price, shown first in a price check; the trade site check follows.

No new request: it reads the unique lists Wealth already keeps, soe2/wealth.py WPRICES. No window code here.
A price is never shown as current when it isn't: every result carries its age, and a list older than STALE, or one
for another league, gives no price at all.
"""
STALE = 6 * 3600          # seconds: a list older than this gives no price. Wealth refreshes it every hour it is used.


def lookup(prices, name, base="", corrupted=False):
    """-> {"div": divines, "listings": count, "age": seconds} for one unique, or None.

    prices: a wealth.Prices-like object with uniques, age() and for_league(). None when the name is unknown, the
    list is for another league, or the list is older than STALE."""
    if not name or prices is None:
        return None
    try:
        if not prices.for_league():
            return None
        age = prices.age()
    except Exception:
        return None
    if age is None or age > STALE:
        return None
    cands = (getattr(prices, "uniques", None) or {}).get(str(name).lower()) or []
    if not cands:
        return None
    b = str(base or "").lower()
    pool = [c for c in cands if c[0] == b] or cands
    pool = [c for c in pool if bool(c[3]) == bool(corrupted)] or pool
    best = max(pool, key=lambda c: c[2])
    return {"div": float(best[1]), "listings": int(best[2]), "age": float(age)}


def age_words(sec):
    """Plain age: "2 min ago", "3 h ago". Under a minute: "just now"."""
    sec = max(0, int(sec))
    if sec < 60:
        return "just now"
    if sec < 3600:
        return f"{sec // 60} min ago"
    return f"{sec // 3600} h ago"


def line(res, fmt):
    """The one line a price check shows, or "" when there is no price. Draft words, waiting on the owner's OK.

    fmt: divines -> text, pricefmt.fmt_div."""
    if not res:
        return ""
    n = res["listings"]
    return (f"poe.ninja: {fmt(res['div'])} · {n:,} listing{'s' if n != 1 else ''} · "
            f"updated {age_words(res['age'])}")


def wanted(item):
    """Is this checked item a unique that poe.ninja prices? item: the price check's parsed item."""
    it = item or {}
    return str(it.get("rarity") or "").lower() == "unique" and bool(it.get("name"))


__all__ = ["STALE", "lookup", "age_words", "line", "wanted"]

