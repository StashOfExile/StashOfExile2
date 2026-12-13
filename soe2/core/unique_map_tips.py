"""One-line tips for unique maps, from data/unique_map_tips.json: words the owner approved on d62, game facts from
poe2db.tw, credited on About and in CREDITS.md. No UI code here; the Map Boss card shows the tip.

A missing or broken file reads as no tips; the bug log gets the code place once."""
import json
import os

FILE = os.path.join("data", "unique_map_tips.json")
_CACHE = {}


def load(dirs=None):
    """{map name: tip}. Read once."""
    default = dirs is None
    if default and "tips" in _CACHE:
        return _CACHE["tips"]
    if default:
        from ..config import APP_DIR, RESOURCE_DIR
        dirs = (RESOURCE_DIR, APP_DIR)
    out = {}
    path = next((p for p in (os.path.join(d, FILE) for d in dirs) if os.path.isfile(p)), None)
    try:
        if path:
            with open(path, encoding="utf-8-sig") as f:
                doc = json.load(f)
            out = {str(k): str(v["tip"]) for k, v in (doc.get("tips") or {}).items() if v.get("tip")}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        from .. import buglog
        buglog.record("caught", "unique_map_tips.py:load", detail=type(e).__name__)
    if default:
        _CACHE["tips"] = out
    return out


def tip_for(name):
    """The map's tip, or "". Names match mapdata.json's, case aside."""
    if not name:
        return ""
    tips = load()
    low = str(name).lower()
    t = next((t for n, t in tips.items() if n.lower() == low), "")
    return t[:1].upper() + t[1:]                         # the card's line starts a sentence
