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
    from .tracker import pretty_area
    return card_for_name(pretty_area(area_id))


def card_for_name(name):
    """A map's name (the log's, or read off the Atlas) -> (map name, [bosses], info lines) or None."""
    if not name:
        return None
    from . import bosses as BS
    who = BS.bosses_for(name)
    if not who:
        return None
    lines = []
    for b in who:
        inf = BS.info(b)
        bits = []
        if inf.get("resist"):
            bits.append("Resistances: " + " · ".join(f"{k} {v}" for k, v in inf["resist"].items()))   # owner, 6 Dec
        if inf.get("immune"):
            bits.append(", ".join(inf["immune"]))
        if inf.get("damage"):
            bits.append("Deals " + ", ".join(inf["damage"]))
        bits += list(inf.get("mechanics") or [])
        if bits:
            lines.append((b, "\n".join(bits)))
    if len(who) == 1:
        return name, who, [t for _b, t in lines]
    same = {}                                            # 6 Dec r151: bosses with the same stats share one block
    for b, t in lines:
        same.setdefault(t, []).append(b)
    return name, who, [" · ".join(bs) + "\n" + t for t, bs in same.items()]


def name_from_tooltip(lines):
    """An Atlas node's panel, read -> the map's name, or None. Only the title counts (6 Dec r150: a mod line,
    "...Explosive Placement Range", read as Ravine). A map the game knows with no boss of ours: None, no card."""
    import re
    from . import bosses as BS
    title = [t for t in (str(x).strip() for x in lines or []) if len(re.sub(r"[^A-Za-z]", "", t)) >= 3][:2]
    known = _areas()
    for t in title:
        clean = " ".join(re.sub(r"[^A-Za-z' -]", " ", t).split()).lower()
        if clean in known and not BS.bosses_for(known[clean]):
            return None                                   # (an Expedition map and the like: no boss)
        hit = BS.match_map(t)
        if hit:
            return hit
    return None


_AREAS = {}


def _areas():
    """{lower-case area name: name} from mapdata.json - every Atlas area, boss or not."""
    if not _AREAS:
        import json
        import os
        from .config import APP_DIR, P, RESOURCE_DIR
        for path in (P("mapdata.json"), os.path.join(RESOURCE_DIR, "mapdata.json"), os.path.join(APP_DIR, "mapdata.json")):
            try:
                with open(path, encoding="utf-8") as f:
                    d = json.load(f)
                for v in (d.get("areas") or {}).values():
                    if isinstance(v, dict) and v.get("name"):
                        _AREAS[str(v["name"]).lower()] = str(v["name"])
                if _AREAS:
                    break
            except Exception:
                continue
    return _AREAS


# ---------------------------------------------------------------- the Atlas is open (6 Dec r151)
def acts_rect(game):
    """The strip under the Atlas's WORLD title with its ACT 1 ... ENDGAME tabs: (left, top, right, bottom)."""
    gx, gy, gw, gh = game
    return (gx + int(gw * 0.36), gy + int(gh * 0.05), gx + int(gw * 0.64), gy + int(gh * 0.085))


def atlas_tabs(lines):
    """The text read in acts_rect -> True when it is the Atlas's act tabs. Only the Atlas shows these there."""
    import re
    t = " ".join(str(x) for x in lines or []).upper()
    return bool(re.search(r"\bACT\s*[1-4]\b|ENDGAME|INTERLUDE", t))
