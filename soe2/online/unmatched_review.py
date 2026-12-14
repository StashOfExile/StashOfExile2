"""n20261130zi, d63 owner 9 Dec: the admins' Review list of unmatched mods, read from the board.

Once a day the board groups the mod lines that 3 or more installs could not match, numbers and roll ranges set
aside. This module reads that list for an admin, and marks lines resolved: a resolved line leaves the list. It holds
counts only, never an install id.

  fetch(call)   -> (True, the board's answer) or (False, why)
  resolve(texts, undo, call) -> (True, "") or (False, why)
  rows(data)    -> [(row id, mod, installs, wordings, last seen day, bases)]
  status(data)  -> the line under the list
"""
import time

PATH = "/admin/unmatched"
RESOLVE = "/admin/unmatched/resolve"
EMPTY = "No mods to review."
NOT_BUILT = "Not built yet."
NO_ROUTE = "The board has no Review list yet."


def fetch(call=None):
    if call is None:
        from .. import board as B
        call = B.call
    ok, got = call("GET", PATH)
    if not ok:
        return False, NO_ROUTE if str(got).strip().lower() == "not found" else str(got)
    if not isinstance(got, dict):
        return False, NO_ROUTE
    return True, got


def resolve(texts, undo=False, call=None):
    """n20261130zj, d66 A: mark each line resolved, or put it back with undo. One request per line; stops at the
    first the board refuses."""
    if call is None:
        from .. import board as B
        call = B.call
    for text in texts or ():
        body = {"text": str(text)}
        if undo:
            body["undo"] = True
        ok, got = call("POST", RESOLVE, body=body)
        if not ok:
            return False, NO_ROUTE if str(got).strip().lower() == "not found" else str(got)
    return True, ""


def _day(t):
    try:
        t = int(t or 0)
    except (TypeError, ValueError):
        return ""
    return time.strftime("%Y-%m-%d", time.gmtime(t)) if t > 0 else ""


def _count(v, default=None):
    try:
        return int(v) if v is not None else default
    except (TypeError, ValueError):
        return None


def bases(got):
    """The board's bases for one line, most installs first -> "Gold Ring 4, Ruby Ring 2". Bad entries are skipped."""
    out = []
    for b in got if isinstance(got, list) else ():
        name = str(b.get("base") or "").strip() if isinstance(b, dict) else ""
        n = _count(b.get("installs")) if name else None
        if name and n is not None:
            out.append(f"{name} {n}")
    return ", ".join(out)


def rows(data):
    groups = (data or {}).get("groups") if isinstance(data, dict) else None
    if not isinstance(groups, list):
        return []
    out = []
    for g in groups:
        if not isinstance(g, dict):
            continue
        text = str(g.get("text") or "").strip()
        installs = _count(g.get("installs"))
        if not text or installs is None:
            continue
        last = _count(g.get("last"), 0) or 0
        out.append((-installs, -last, text, _count(g.get("variants"), 1) or 1, bases(g.get("bases"))))
    out.sort()
    return [(f"u{i}", text, -n, variants, _day(-last), b) for i, (n, last, text, variants, b) in enumerate(out)]


def status(data):
    n = len(rows(data))
    if n:
        word = "mod" if n == 1 else "mods"
        least = _count(data.get("min"), 3) or 3
        return f"{n} {word} from {least} or more installs. Built {_day(data.get('at'))} UTC."
    return EMPTY if _day((data or {}).get("at") if isinstance(data, dict) else 0) else NOT_BUILT
