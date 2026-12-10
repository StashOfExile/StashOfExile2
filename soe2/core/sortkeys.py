"""Sort keys for list columns, by the kind each column states (sorting plan, step 1). No tkinter.

A column says its kind by hand: word, number, time, date, rank or price. The kind is never guessed from the cell text, so
"10m" never sorts before "2m". Words read A to Z first; numbers, times and dates high to low first; ranks best first.
An empty cell ("", "-", "—", "?") always sorts last, whichever way the column is turned."""
import re

KINDS = ("word", "number", "time", "date", "rank", "price")
FIRST_DESC = {"word": False, "number": True, "time": True, "date": True, "rank": False, "price": True}
EMPTY = ("", "-", "—", "–", "?", "n/a", "none")
RANKS = ("S", "A", "B", "C", "D", "E", "F")             # tiers S to F; F means ignore (CLAUDE.md)

_NUM = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?|[-+]?\.\d+")
_SUFFIX = {"k": 1e3, "m": 1e6, "b": 1e9}
_UNITS = {"d": 86400, "day": 86400, "days": 86400, "h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600,
          "m": 60, "min": 60, "mins": 60, "minute": 60, "minutes": 60, "s": 1, "sec": 1, "secs": 1}
_UNIT = re.compile(r"(\d+(?:\.\d+)?)\s*(days?|d|hours?|hrs?|h|minutes?|mins?|m|secs?|s)\b")
_DATE = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?")
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_MON = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I)
_CLOCK = re.compile(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm)?", re.I)
_MINUS = "\u2212\u2013"                      # the minus sign and the en dash some pages write for negatives


def is_empty(text):
    return str(text if text is not None else "").strip().lower() in EMPTY


def number(text):
    """"1,234" -> 1234; "12.5k" -> 12500; "+3.5 div" -> 3.5; "75%" -> 75. None when there is no number."""
    s = str(text).strip().lower()
    for ch in _MINUS:
        s = s.replace(ch, "-")
    m = _NUM.search(s)
    if not m:
        return None
    v = float(m.group(0).replace(",", ""))
    tail, after = s[m.end():m.end() + 1], s[m.end() + 1:m.end() + 2]
    if tail in _SUFFIX and not after.isalpha():          # "12.5k" and "1.2m", never "5 maps"
        v *= _SUFFIX[tail]
    return v


def seconds(text):
    """"1:23:45" -> 5025; "3:12" -> 192; "2h 5m" -> 7500; "45s" -> 45; a bare number is seconds. None if none."""
    s = str(text).strip().lower()
    clock = re.search(r"\d+(?::\d{1,2})+", s)
    if clock:
        total = 0
        for p in clock.group(0).split(":"):
            total = total * 60 + int(p)
        return float(total)
    units = _UNIT.findall(s)
    if units:
        return float(sum(float(n) * _UNITS[u] for n, u in units))
    n = number(s)
    return None if n is None else float(n)


def date_key(text):
    """"2026-12-09 14:05" -> a number that grows with time. Other text: None."""
    m = _DATE.search(str(text))
    if m:
        y, mo, d, h, mi, se = (int(x) if x else 0 for x in m.groups())
    else:                                       # "Dec 09 14:05", "Fri 11 Dec, 18:00", "11 Dec 2026"
        s = str(text)
        mon = _MON.search(s)
        if not mon:
            return None
        mo = _MONTHS.index(mon.group(1).lower()) + 1
        rest = _CLOCK.sub(" ", s[:mon.start()] + " " + s[mon.end():])
        nums = [int(x) for x in re.findall(r"\d+", rest)]
        y = next((n for n in nums if n >= 1000), 0)
        d = next((n for n in nums if 1 <= n <= 31), 0)
        h = mi = se = 0
        c = _CLOCK.search(s)
        if c:
            h, mi, se = int(c.group(1)), int(c.group(2)), int(c.group(3) or 0)
            if c.group(4):
                h = h % 12 + (12 if c.group(4).lower() == "pm" else 0)
    return float(((((y * 12 + mo) * 31 + d) * 24 + h) * 60 + mi) * 60 + se)


def rank_key(text):
    """S best, then A to F; a number is a place, 1 best. None if neither."""
    s = str(text).strip()
    head = s[:1].upper()
    if head in RANKS and (len(s) == 1 or not s[1].isalpha()):
        return float(RANKS.index(head))
    n = number(s)
    return None if n is None else 100.0 + n


# A price cell names its currency: "3 div", "40 exalted", "-2 ex". It sorts by its worth in divines, from the rate
# the app has, so 40 exalted and 2 divine land in the right order. RATE[0](currency word) -> divines for one, or None.
RATE = [None]
_CUR = {"d": "divine", "div": "divine", "divs": "divine", "divine": "divine", "divines": "divine",
        "ex": "exalted", "exa": "exalted", "exalt": "exalted", "exalts": "exalted", "exalted": "exalted",
        "c": "chaos", "chaos": "chaos", "mirror": "mirror", "mirrors": "mirror"}
_PRICE = re.compile(r"([-+]?\d[\d,]*(?:\.\d+)?)\s*([a-z]+)?", re.I)


def price(text):
    """"40 exalted" -> its worth in divines; a bare number counts as divines; an unknown currency -> None."""
    s = str(text).strip().lower()
    for ch in _MINUS:
        s = s.replace(ch, "-")
    m = _PRICE.search(s)
    if not m:
        return None
    n = float(m.group(1).replace(",", ""))
    cur = _CUR.get(m.group(2) or "div", m.group(2))
    if cur == "divine":
        return n
    rate = RATE[0](cur) if RATE[0] else None
    return None if rate is None else n * rate


def key(kind, text):
    """A key that sorts the cell by its column's kind. Empty and unreadable cells are marked so a caller can keep them
    last: (0, value) for a real value, (1, text) for an empty or unreadable one."""
    if kind not in KINDS:
        raise ValueError(f"unknown column kind: {kind!r}")
    if is_empty(text):
        return (1, "")
    if kind == "word":                          # a leading mark, "◆ League", doesn't decide the order; "+#" does
        return (0, re.sub(r"^[^\w\x00-\x7f]+\s*", "", str(text).strip()).casefold() or str(text).strip())
    v = {"number": number, "time": seconds, "date": date_key, "rank": rank_key, "price": price}[kind](text)
    return (1, str(text).casefold()) if v is None else (0, v)


def order(rows, kind, desc):
    """rows: [(row id, cell text)] -> the row ids in order. Empty cells last both ways; ties keep their old order."""
    full = [(key(kind, t), i, rid) for i, (rid, t) in enumerate(rows)]
    real = [x for x in full if x[0][0] == 0]
    rest = [x for x in full if x[0][0] == 1]
    real.sort(key=lambda x: x[0][1], reverse=desc)       # (Python's sort is stable both ways: ties keep their order)
    return [x[2] for x in real] + [x[2] for x in rest]
