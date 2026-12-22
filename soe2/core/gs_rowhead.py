"""A Game Search result row's first line, r223: the kind pill beside the name, and for a passive its class ›
ascendancy in muted words. No tkinter; soe2/ui/card_sections.py draws it.

    pill, who, details = head(row, kind, props)
A passive's Kind, Class and Ascendancy move from its details to the first line; every other row keeps its kind as
the pill and its properties as they are."""
from . import gs_passives as GP

ON_THE_LINE = ("Kind", GP.CLASS, GP.ASC)
SEP = " › "


def head(row, kind, props):
    if not GP.is_passive_group(row.get("g")):
        return kind, "", props
    p = dict(props)
    cls = p.get(GP.CLASS) or ""
    asc = p.get(GP.ASC) or ""
    who = SEP.join(x for x in (cls, asc) if x)
    return p.get("Kind") or kind, who, [(a, b) for a, b in props if a not in ON_THE_LINE]
