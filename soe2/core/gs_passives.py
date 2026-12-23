"""Game Search's passive categories, A125: which class and ascendancy a passive row is for. No tkinter.

A passive row says its class and ascendancy in its props, from tools/gamedb_passives.py: Class "Druid",
Ascendancy "Oracle", or "Lich, Abyssal Lich" for a node two ascendancies share; Hidden "Yes" for a node The Unseen
Path reveals. The category tree, soe2/core/gs_tree.py, lists them by class and ascendancy.

  is_passive_group(g)              -> True for the five passive categories
  who(row)                         -> (class, [ascendancies], hidden)
  matches(row, pick, hidden=False) -> True when the row is for the pick, "" for any; hidden: only hidden rows"""
from ..names import PASSIVE_GROUPS

SEP = " | "
CLASS, ASC, HIDDEN, YES = "Class", "Ascendancy", "Hidden", "Yes"     # the prop labels gamedb_passives writes


def is_passive_group(group):
    return group in PASSIVE_GROUPS


def who(row):
    p = {k: v for k, v in (row.get("props") or ()) if k in (CLASS, ASC, HIDDEN)}
    ascs = [a.strip() for a in str(p.get(ASC) or "").split(",") if a.strip()]
    return p.get(CLASS) or "", ascs, p.get(HIDDEN) == YES


def matches(row, pick, hidden=False):
    cls, ascs, is_hidden = who(row)
    if hidden and not is_hidden:
        return False
    if not pick:
        return True
    want, _s, asc = pick.partition(SEP)
    return cls == want and (not asc or asc in ascs)
