"""Sort keys for list columns, by the kind each column states (sorting plan, step 1). No tkinter.

A column says its kind by hand: word, number, time, date or rank. The kind is never guessed from the cell text, so
"10m" never sorts before "2m". Words read A to Z first; numbers, times and dates high to low first; ranks best first.
An empty cell ("", "-", "—", "?") always sorts last, whichever way the column is turned."""
import re

KINDS = ("word", "number", "time", "date", "rank")
FIRST_DESC = {"word": False, "number": True, "time": True, "date": True, "rank": False}
EMPTY = ("", "-", "—", "–", "?", "n/a", "none")
RANKS = ("S", "A", "B", "C", "D", "E", "F")             # tiers S to F; F means ignore (CLAUDE.md)

_NUM = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?|[-+]?\.\d+")
_SUFFIX = {"k": 1e3, "m": 1e6, "b": 1e9}
_UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}
_DATE = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?")


def is_empty(text):
    return str(text if text is not None else "").strip().lower() in EMPTY


def number(text):
    """"1,234" -> 1234; "12.5k" -> 12500; "+3.5 div" -> 3.5; "75%" -> 75. None when there is no number."""
    s = str(text).strip().lower()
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
    units = re.findall(r"(\d+(?:\.\d+)?)\s*([dhms])\b", s)
    if units:
        return float(sum(float(n) * _UNITS[u] for n, u in units))
    n = number(s)
    return None if n is None else float(n)


def date_key(text):
    """"2026-12-09 14:05" -> a number that grows with time. Other text: None."""
    m = _DATE.search(str(text))
    if not m:
        return None
    y, mo, d, h, mi, se = (int(x) if x else 0 for x in m.groups())
    return float(((((y * 12 + mo) * 31 + d) * 24 + h) * 60 + mi) * 60 + se)


def rank_key(text):
    """S best, then A to F; a number is a place, 1 best. None if neither."""
    s = str(text).strip()
    head = s[:1].upper()
    if head in RANKS and (len(s) == 1 or not s[1].isalpha()):
        return float(RANKS.index(head))
    n = number(s)
    return None if n is None else 100.0 + n


def key(kind, text):
    """A key that sorts the cell by its column's kind. Empty and unreadable cells are marked so a caller can keep them
    last: (0, value) for a real value, (1, text) for an empty or unreadable one."""
    if kind not in KINDS:
        raise ValueError(f"unknown column kind: {kind!r}")
    if is_empty(text):
        return (1, "")
    if kind == "word":
        return (0, str(text).strip().casefold())
    v = {"number": number, "time": seconds, "date": date_key, "rank": rank_key}[kind](text)
    return (1, str(text).casefold()) if v is None else (0, v)


def order(rows, kind, desc):
    """rows: [(row id, cell text)] -> the row ids in order. Empty cells last both ways; ties keep their old order."""
    full = [(key(kind, t), i, rid) for i, (rid, t) in enumerate(rows)]
    real = [x for x in full if x[0][0] == 0]
    rest = [x for x in full if x[0][0] == 1]
    real.sort(key=lambda x: x[0][1], reverse=desc)       # (Python's sort is stable both ways: ties keep their order)
    return [x[2] for x in real] + [x[2] for x in rest]
