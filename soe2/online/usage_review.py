"""Usage Statistics, owner 14 Dec 2026: the admins' totals, read from the board. Counts only: the board keeps no ID.

  fetch(call)  -> (True, the board's answer) or (False, why)
  rows(data)   -> [(row id, week, kind, name, uses, installs)], newest week first, least used first in each week
  status(data) -> the line under the list
"""
PATH = "/admin/usage"
EMPTY = "No reports yet."
NO_ROUTE = "The board has no Usage Statistics yet."
KIND = {"pages": "Page", "tools": "Tool"}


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


def _n(v):
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return None


def _weeks(data):
    weeks = (data or {}).get("weeks") if isinstance(data, dict) else None
    return [w for w in weeks if isinstance(w, dict) and isinstance(w.get("week"), str)] if isinstance(weeks, list) else []


def rows(data):
    out = []
    for w in sorted(_weeks(data), key=lambda w: w["week"], reverse=True):
        got = []
        for kind, word in KIND.items():
            for r in w.get(kind) or ():
                if not isinstance(r, dict) or not str(r.get("name") or "").strip():
                    continue
                uses, installs = _n(r.get("total")), _n(r.get("installs"))
                if uses is None or installs is None:
                    continue
                got.append((uses, word, str(r["name"]).strip(), installs))
        got.sort(key=lambda x: (x[0], x[1], x[2]))
        out += [(w["week"], word, name, uses, installs) for uses, word, name, installs in got]
    return [(f"s{i}",) + r for i, r in enumerate(out)]


def status(data):
    weeks = sorted(_weeks(data), key=lambda w: w["week"], reverse=True)
    if not weeks or not rows(data):
        return EMPTY
    top = weeks[0]
    n = _n(top.get("reports")) or 0
    return f"Newest week {top['week']}: {n} report{'' if n == 1 else 's'}."
