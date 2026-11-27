"""3.3.0 owner: Map Boss (BETA helper) - press the Read Key in a map: a card over the game names its boss, from the
boss list (bosses.py). Where you are comes from the game's log (the area you entered), so the card needs nothing
from the screen. Its one switch: Overlay › Helpers."""
from .config import SETTINGS

NAME = "Map Boss"
DEFAULTS = {"on": False}


def cfg():
    c = SETTINGS.setdefault("map_boss", {})
    for k, v in DEFAULTS.items():
        c.setdefault(k, v)
    return c


def card_for(area_id):
    """The map you're in (its area id from the log) -> (map name, [bosses], info lines) or None (no boss known)."""
    if not area_id:
        return None
    from . import bosses as BS
    from .tracker import pretty_area
    name = pretty_area(area_id)
    who = BS.bosses_for(name)
    if not who:
        return None
    lines = []
    for b in who:
        inf = BS.info(b)
        bits = []
        if inf.get("resist"):
            bits.append(" · ".join(f"{k} {v}" for k, v in inf["resist"].items()))
        if inf.get("damage"):
            bits.append(", ".join(inf["damage"]))
        bits += list(inf.get("mechanics") or [])
        if bits:
            lines.append((b if len(who) > 1 else "") + ("\n" if len(who) > 1 else "") + "\n".join(bits))
    return name, who, lines
