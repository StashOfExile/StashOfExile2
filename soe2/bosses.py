"""3.3.0 owner: the boss list - which boss (or bosses) each map, citadel and pinnacle arena has, from bossdata.json
(shipped with the app; area ids from the game files, names checked by hand). One list in one place: Map Library,
the Atlas map check, Leaderboards and Farming Strategies read it here.
  info: per boss, what the over-the-game card shows - resistances, damage types and mechanics - where known."""
import difflib
import json
import os

from .config import APP_DIR, P, RESOURCE_DIR

FILE = "bossdata.json"
_D = {}


def data():
    if not _D:
        for path in (P(FILE), os.path.join(RESOURCE_DIR, FILE), os.path.join(APP_DIR, FILE)):
            try:
                with open(path, encoding="utf-8") as f:
                    d = json.load(f)
                if isinstance(d.get("maps"), dict):
                    _D.update(d)
                    break
            except Exception:
                continue
        _D.setdefault("maps", {})
        _D.setdefault("info", {})
    return _D


def maps():
    """{map name: {"bosses", "kind", "ids"}}"""
    return data()["maps"]


def bosses_for(map_name):
    e = maps().get(str(map_name or "").strip())
    return list(e["bosses"]) if e else []


def maps_for(boss):
    """Every area this boss is fought in, A to Z."""
    return sorted(m for m, e in maps().items() if boss in e["bosses"])


def all_bosses():
    return sorted({b for e in maps().values() for b in e["bosses"]}, key=str.lower)


def info(boss):
    """{"resist": {...}, "damage": [...], "mechanics": [...]} - empty where nothing is known yet."""
    return dict(data()["info"].get(boss) or {})


def match_map(text):
    """A map name read off the screen ("MAP: Sump", "Sump (Tier 15)", a misread letter or two) -> its name, or None."""
    t = " ".join(str(text or "").replace("\n", " ").split())
    if not t:
        return None
    names = list(maps())
    low = {n.lower(): n for n in names}
    for n in sorted(names, key=len, reverse=True):        # a whole name inside the line first ("Sinking Spire")
        if n.lower() in t.lower():
            return n
    hit = difflib.get_close_matches(t.lower(), list(low), n=1, cutoff=0.72)
    return low[hit[0]] if hit else None
