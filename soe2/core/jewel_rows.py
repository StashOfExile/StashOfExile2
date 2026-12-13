"""Mod Lab's Jewels list, mockup B on d59: the jewel types and the unique jewels in one list, sorted by a heading.

No tkinter here: the page draws what this returns."""

SORTS = ("name", "unique")


def jewel_rows(bases, uniques, by="name", desc=False):
    """-> [(kind, key, label)] in the order the list shows them.

    bases: jewel type names, the Jewels set's mod groups. uniques: [(set, label)] of the unique jewels.
    kind is "base" or "unique"; key is the base name or the unique's set.
    by "name": A to Z, desc Z to A. by "unique": the uniques together first, desc last; names A to Z inside each."""
    rows = [("base", b, b) for b in bases] + [("unique", s, lab) for s, lab in uniques]
    if by == "unique":
        return sorted(rows, key=lambda r: ((r[0] == "unique") == desc, r[2].lower()))
    return sorted(rows, key=lambda r: r[2].lower(), reverse=bool(desc))


def next_sort(cur, by):
    """A heading click: the same heading turns the order around; another heading starts at its first order."""
    cur_by, cur_desc = cur
    return (by, not cur_desc) if by == cur_by else (by, False)
