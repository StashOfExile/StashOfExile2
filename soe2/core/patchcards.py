"""Game Search Compare's Changes view, owner's mockup D with C's chips, 13 Dec 2026: what changed between the two
patches picked, as cards and chips. No tkinter: soe2/ui/patchcards_view.py draws it.

A card is an entry whose numbers changed: its first such line, the new number and the old one, and which way it went.
Lines that changed only in their wording, such as capital letters, make no card. New and removed entries are chips."""
import re

_NUM = re.compile(r"[+-]?\(?\d+(?:\.\d+)?(?:[-–]\d+(?:\.\d+)?)?\)?%?")
_ONE = re.compile(r"\d+(?:\.\d+)?")


def numbers(line):
    """The number parts of a line, in order: "+(10-20)% to all" -> ["+(10-20)%"]."""
    return _NUM.findall(str(line or ""))


def size(part):
    """One number for a number part: a range is its middle. None when there's no number."""
    vals = [float(x) for x in _ONE.findall(str(part or ""))]
    if not vals:
        return None
    v = sum(vals) / len(vals)
    return -v if str(part).lstrip().startswith("-") else v


def number_change(now, was):
    """-> (the new number part, the old one, "higher" | "lower" | "") for the first number that differs, or None when
    the two lines hold the same numbers."""
    a, b = numbers(now), numbers(was)
    for x, y in zip(a, b):
        if x != y:
            sx, sy = size(x), size(y)
            way = "" if sx is None or sy is None or sx == sy else ("higher" if sx > sy else "lower")
            return x, y, way
    return None


def card(row):
    """A Changed row of Game Search, gamesnap.change_rows -> its card, or None when no number changed."""
    if row.get("chg_status") != "Changed":
        return None
    hits = []
    for kind, now, was in row.get("chg") or ():
        if kind != "changed":
            continue
        ch = number_change(now, was)
        if ch:
            hits.append((now, was) + ch)
    if not hits:
        return None
    now, was, new_n, old_n, way = hits[0]
    return {"n": row.get("n") or "", "c": row.get("c") or "", "line": now, "now": new_n, "was": old_n, "way": way,
            "lines": len(hits), "row": row}


def cards(rows, terms=()):
    """Every card, by name. terms: search words, all of which must be in the name, kind or line."""
    out = []
    for r in rows:
        c = card(r)
        if c and all(t in f"{c['n']} {c['c']} {c['line']}".lower() for t in terms):
            out.append(c)
    return sorted(out, key=lambda c: c["n"].lower())


def _passives(pair, path):
    """-> (new passive names, removed passive names) for the patches picked, from the passive history."""
    from .. import gamesnap
    from . import passhist
    vs = gamesnap.versions(path)
    if not vs:
        return [], []
    hist = gamesnap.passive_history(path)
    return ([c["name"] for c in passhist.changes(hist, pair[0], pair[1], vs[-1]) if c["status"] == "New"],
            [c["name"] for c in passhist.gone(hist, pair[0], pair[1], vs[-1])])


def chips(pair=None, terms=(), path=None):
    """-> (new entry names, removed entry names) for the patches picked: uniques, gems and passives, by name, without
    the game's developer-only entries. pair: the two versions, older first; the two newest when None."""
    from .. import gamesnap
    from ..gamesearch_clean import is_dev_name
    two = pair or gamesnap.pick_pair(gamesnap.versions(path))
    if not two:
        return [], []
    cmp = gamesnap.compare(gamesnap.load(two[0], path), gamesnap.load(two[1], path))
    pn, pg = _passives(two, path)

    def keep(names):
        return sorted({n for n in names if n and not is_dev_name(n) and all(t in n.lower() for t in terms)},
                      key=str.lower)
    return keep(cmp["new_uniques"] + cmp["new_gems"] + pn), keep(cmp["gone_uniques"] + cmp["gone_gems"] + pg)


def chip_kinds(pair, path=None):
    """{name: "unique" | "gem" | "passive"} for the new and removed entries of the patches picked: a chip names its
    entry only."""
    from .. import gamesnap
    cmp = gamesnap.compare(gamesnap.load(pair[0], path), gamesnap.load(pair[1], path))
    pn, pg = _passives(pair, path)
    out = {n: "passive" for n in pn + pg}
    out.update({n: "gem" for n in cmp["new_gems"] + cmp["gone_gems"]})
    out.update({n: "unique" for n in cmp["new_uniques"] + cmp["gone_uniques"]})
    return out


def split_line(line, part):
    """The line around its new number: (before, number, after), so the number can be lit."""
    i = str(line).find(part)
    if i < 0:
        return str(line), "", ""
    return line[:i], part, line[i + len(part):]
