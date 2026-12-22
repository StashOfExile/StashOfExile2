"""What changed, marked one way everywhere: + added in green, − removed in red, ~ changed in the theme's accent.
Worm, r229, 22 Dec 2026: "following the same ~changed standard we use elsewhere ... it needs set to a standard the way
things are built and displayed so we have consistency on UI everywhere." This file is that standard; no tkinter.

A state is never shown by color alone: the symbol and the word are always there. Nothing else defines these symbols
or colors, tests/test_changemark.py.

    MARK[kind]       (symbol, style.C color key)
    BAND[kind]       the color key of the fill behind it: soe2/cardlist.py mixes it from the same color
    say(kind, words) "~ Renamed from Pin I"
    of(line)         the kind of a line such as "Changed in 1.0", or None
    legible(color, ground, text)  the color, moved toward the text color until it reads on the ground, 4.5 to 1"""
MARK = {"added": ("+", "green"), "removed": ("−", "red"), "changed": ("~", "accent")}
BAND = {"added": "green_band", "removed": "red_band", "changed": "accent_band"}
MIX = {"added": 0.20, "removed": 0.20, "changed": 0.18}      # how much of the color is in its band
STATUS = {"New": "added", "Changed": "changed", "Removed": "removed"}      # a compared row's status -> its kind
LEGEND = tuple((f"{sym} {kind}", colour) for kind, (sym, colour) in MARK.items())
STARTS = (("New in ", "added"), ("Changed in ", "changed"), ("Removed in ", "removed"), ("Renamed from ", "changed"))
READS = 4.5                                                  # WCAG 2.2 AA for text


def say(kind, words):
    return f"{MARK[kind][0]} {words}"


def of(line):
    return next((kind for start, kind in STARTS if line.startswith(start)), None)


def legible(colour, ground, text, least=READS):
    from ..style import contrast, mix
    for i in range(11):
        c = mix(colour, text, i / 10)
        if contrast(c, ground) >= least:
            return c
    return text
