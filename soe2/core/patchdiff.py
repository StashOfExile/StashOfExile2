"""Game Search's patch picker and Compare, with no tkinter: the patches there is data for, a unique's lines at one
patch, and two patches' lines placed in line with a word per line that differs.

  patches(snapshot_versions, newest_snapshot, league_versions) -> ["0.5.5.10", "0.2.0", ...] newest first
  unique_lines_at(unique, patch, newest)  -> the lines it had at that patch, or None: no history to tell
  align(old_lines, new_lines)             -> [("same" | "changed" | "added" | "removed", old_line, new_line)]
  view_rows(a_lines, b_lines, a_newer)    -> the same, with the two columns in the order they are shown
  moved_numbers(old_line, new_line)       -> which numbers of each line differ, counted in order

A unique's history is the one Path of Building keeps in the snapshot: "Pre 0.2.0" holds its lines before 0.2.0."""
import difflib
import re

_PRE = re.compile(r"^Pre (\d+(?:\.\d+)*[a-z]?)(?!\w)", re.I)


def _vkey(v):
    from ..gamesnap import _vkey as key
    return key(v)


def _shape(line):
    from ..gamesnap import _shape as shape
    return shape(line)


def pre_patch(key):
    """"Pre 0.2.0" -> "0.2.0"; a key that is not a plain "Pre <patch>" -> None. r223: a hotfix keeps its letter,
    "Pre 0.2.0F" -> "0.2.0f", so it never stands in for "Pre 0.2.0"."""
    m = _PRE.match(str(key or ""))
    return m.group(1).rstrip(".").lower() if m else None


def _history(u):
    vers = (u or {}).get("versions") or {}
    if not isinstance(vers, dict) or "Current" not in vers:
        return None
    pres = {p: lines for p, lines in ((pre_patch(k), v) for k, v in vers.items()) if p}
    return (vers["Current"], pres) if pres else None


def patches(snapshot_versions, newest, league_versions=()):
    """Every patch there is data for, newest first: each snapshot, each patch a unique's history names, and each
    league's patch. None newer than the newest snapshot; a league's "0.5.5" goes when a "0.5.5.10" build is there."""
    snaps = list(snapshot_versions or [])
    if not snaps:
        return []
    top = max(snaps, key=_vkey)
    found = set(snaps) | set(league_versions or ())
    for u in ((newest or {}).get("uniques") or {}).values():
        h = _history(u)
        if h:
            found |= set(h[1])
    out = [v for v in found if _vkey(v) <= _vkey(top)
           and (v in snaps or not any(s.startswith(v + ".") for s in snaps))]
    return sorted(out, key=_vkey, reverse=True)


def unique_lines_at(u, patch, newest):
    """The unique's lines at that patch: the first "Pre" list after it, else today's. None without a history.
    Today's lines are its implicit and explicit lines, the ones the snapshot's Changed in rows compare."""
    h = _history(u)
    if not h:
        return None
    cur, pres = h
    cur = list(u.get("implicit") or []) + list(u.get("explicit") or []) or cur
    if _vkey(patch) >= _vkey(newest):
        return list(cur)
    later = [p for p in pres if _vkey(p) > _vkey(patch)]
    return list(pres[min(later, key=_vkey)]) if later else list(cur)


def changed_between(u, after, upto):
    """Does the unique's history name a change after the patch "after" and up to "upto"?"""
    h = _history(u)
    return bool(h) and any(_vkey(after) < _vkey(p) <= _vkey(upto) for p in h[1])


def _block(old, new):
    """Lines that differ, in one stretch: a pair whose words match and only numbers differ is one changed line."""
    used, pair = set(), {}
    for j, b in enumerate(new):
        i = next((i for i, a in enumerate(old) if i not in used and _shape(a) == _shape(b)), None)
        if i is not None:
            used.add(i)
            pair[j] = i
    out, next_old = [], 0
    for j, b in enumerate(new):
        i = pair.get(j)
        if i is None:
            out.append(("added", "", b))
            continue
        for k in range(next_old, i):
            if k not in used:
                out.append(("removed", old[k], ""))
        next_old = max(next_old, i + 1)
        out.append(("changed", old[i], b))
    out += [("removed", old[k], "") for k in range(next_old, len(old)) if k not in used]
    return out


def align(old, new):
    old, new = [str(x) for x in old or []], [str(x) for x in new or []]
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            out += [("same", a, a) for a in old[i1:i2]]
        else:
            out += _block(old[i1:i2], new[j1:j2])
    return _moved(out)


def _moved(rows):
    """r223: a line that only moved is not a removed and an added line. The same line, or the same words with other
    numbers, removed in one place and added in another stays, at its new place, as same or changed."""
    for same_words in (False, True):
        for k, row in enumerate(rows):
            if row is None or row[0] != "added":
                continue
            new = row[2]
            hit = next((i for i, r in enumerate(rows) if r is not None and r[0] == "removed" and
                        (_shape(r[1]) == _shape(new) if same_words else r[1] == new)), None)
            if hit is not None:
                rows[k] = ("changed" if rows[hit][1] != new else "same", rows[hit][1], new)
                rows[hit] = None
        rows = [r for r in rows if r is not None]
    return rows


def view_rows(a_lines, b_lines, a_newer):
    """Rows for the columns as shown, A then B. The word says what the newer patch did to the line."""
    if not a_newer:
        return align(a_lines, b_lines)
    return [(kind, new, old) for kind, old, new in align(b_lines, a_lines)]


def moved_numbers(old, new):
    """The numbers of a changed line that moved: ({index in old}, {index in new}), counting only number pieces."""
    from ..gamecards import segments
    a = [p for p, isnum in segments(str(old or "")) if isnum]
    b = [p for p, isnum in segments(str(new or "")) if isnum]
    diff = {i for i in range(min(len(a), len(b))) if a[i] != b[i]}
    return diff | set(range(len(b), len(a))), diff | set(range(len(a), len(b)))
