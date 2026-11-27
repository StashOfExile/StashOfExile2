"""3.3.0 owner: + Add mod on a price check. Search the mods that can roll on the item's class and add one to the
search, with empty Min and Max boxes. Only mods the item's bases can roll are offered, never one it already has."""
import re

from . import buglog


def _shape(text):
    """"+20(16-20)% to Cold Resistance" and "+#% to Cold Resistance" have one shape."""
    s = re.sub(r"\(?\d+(?:\.\d+)?(?:[-–]\d+(?:\.\d+)?)?\)?", "#", str(text))
    return re.sub(r"#+", "#", s.replace("+", "")).strip().lower()


def candidates(rec):
    """[{"text", "kind"}] for a gear item: every line its class rolls, minus what it has. [] when not gear."""
    it = (rec or {}).get("item") or {}
    cls = it.get("gclass")
    if not it.get("gear") or not cls:
        return []
    try:
        from .gearbook import class_mods
        rows = class_mods(cls, it.get("base"))
    except Exception:
        buglog.caught()
        return []
    from collections import Counter
    n = Counter(m.get("mid") for m in it.get("mods") or [] if m.get("mid"))
    # 3.3.0 owner: a hybrid line (+# to maximum Mana with % Energy Shield) doesn't stand for the mod of its own -
    # only single mods the item has are left out
    have = {_shape(m.get("text")) for m in it.get("mods") or [] if not m.get("mid") or n[m["mid"]] < 2}
    return [{"text": r["text"], "kind": r["kind"], "desecrated": r.get("desecrated", False)}
            for r in rows if _shape(r["text"]) not in have]


def matches(rows, query, kind="All"):
    """Rows whose words hold every word of the query, of the kind picked."""
    words = [w for w in str(query or "").lower().split() if w]
    out = []
    for r in rows:
        if kind == "Desecrated":
            if not r.get("desecrated"):
                continue
        elif kind != "All" and r["kind"] not in (kind, "Either"):
            continue
        t = r["text"].lower()
        if all(w in t for w in words):
            out.append(r)
    return out


def add(rec, row, engine):
    """Add a picked mod to the record's item, matched to its trade-site stat. -> the new mod, or None when the trade
    site has no stat for it."""
    it = rec["item"]
    from .mods import find_stat
    table = getattr(engine, "table", None) or {}
    try:
        sid, group, _flip, _info = find_stat(row["text"], (), table, ranged=False)
    except Exception:
        buglog.caught()
        sid, group = None, None
    if not sid:                                      # the game data knows its trade-site id too
        try:
            from . import gamedata
            entry, _neg = gamedata.stat_for(row["text"].replace("#", "1"), learn=False)
            ids = ((entry or {}).get("trade") or {}).get("explicit") or []
            sid = ids[0] if ids else None
            group = "explicit" if sid else None
        except Exception:
            buglog.caught()
    if not sid:
        return None
    text = row["text"]
    try:                                             # the game's own capitals: "#% increased Rarity of Items found"
        from . import gamedata
        entry, _neg = gamedata.stat_for(text.replace("#", "1"), learn=False)
        if entry and entry.get("ref") and entry["ref"].lower() == text.lower():
            text = entry["ref"]
    except Exception:
        buglog.caught()
    m = {"text": text, "flags": (), "value": 0, "lo": None, "hi": None, "sid": sid, "group": group,
         "kind": "" if row["kind"] == "Either" else row["kind"], "added": True, "uval": {"min": None, "max": None},
         "key": f"{it.get('base')}|{sid}"}
    it.setdefault("mods", []).append(m)
    return m
