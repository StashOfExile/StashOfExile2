"""A Game Search result row's first line, r223 and r225: its kind tags beside the name, and in muted words who it is
for. No tkinter; soe2/ui/card_sections.py draws it.

    pills, who, details = head(row, kind, props)
pills: the kind tags, boxed, in order. A passive's Kind is its tag and its Class › Ascendancy the words; an Atlas
passive is [Atlas Tree] with its Kind beside it; an item's kind is the tag and its attribute the words. A row's Kind
leaves its details: it is on the first line.
    pill_word(kind) -> the word a Kind shows as: the game's "Passive" is a Small Passive, as the category tree says"""
from . import gs_passives as GP

ON_THE_LINE = ("Kind", GP.CLASS, GP.ASC)
SEP = " › "
WORDS = {"Passive": "Small Passive"}
_AFTER = " · "


def pill_word(kind):
    return WORDS.get(kind, kind)


def _split(kind):
    """'Body Armour · Strength' -> ('Body Armour', 'Strength')"""
    pill, _s, rest = (kind or "").partition(_AFTER)
    return pill.strip(), rest.strip()


def head(row, kind, props):
    p = dict(props)
    if GP.is_passive_group(row.get("g")):
        cls = p.get(GP.CLASS) or ""
        asc = p.get(GP.ASC) or ""
        who = SEP.join(x for x in (cls, asc) if x)
        pill = pill_word(p.get("Kind") or kind)
        return (pill,) if pill else (), who, [(a, b) for a, b in props if a not in ON_THE_LINE]
    pill, who = _split(kind)
    pills = [pill] if pill else []
    own = pill_word(p.get("Kind") or "")
    if own and own.lower() not in (x.lower() for x in pills):
        pills.append(own)
    return tuple(pills), who, [(a, b) for a, b in props if a != "Kind"]
