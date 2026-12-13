"""3.3.0 owner: + Add mod on a price check. Search the mods that can roll on the item's class and add one to the
search, with empty Min and Max boxes. Only mods the item's bases can roll are offered, never one it already has."""
import re

from . import buglog

AUGMENT_HEAD = "AUGMENT"               # Add mod's heading over the mods a socketed augment lets the item roll


def _shape(text):
    """"+20(16-20)% to Cold Resistance" and "+#% to Cold Resistance" have one shape."""
    s = re.sub(r"\(?\d+(?:\.\d+)?(?:[-–]\d+(?:\.\d+)?)?\)?", "#", str(text))
    return re.sub(r"#+", "#", s.replace("+", "")).strip().lower()


def candidates(rec):
    """[{"text", "kind"}] for a gear item: every line its class rolls, minus what it has. [] when not gear."""
    it = (rec or {}).get("item") or {}
    cls = it.get("gclass")
    if not it.get("gear") or not cls or str(it.get("rarity") or "").lower() == "unique":
        return []                                    # (r74: a unique - Megalomaniac - rolls no class mods)
    try:
        from .core.rune_mods import tags_in
        from .gearbook import class_mods
        # n20261208d14: a rune's "Can roll Marksman modifiers" line opens Kolr's Hunt's prefixes and suffixes
        lines = [m.get("text") for m in it.get("mods") or []]
        rows = class_mods(cls, it.get("base"), tags_in(lines))
    except Exception:
        buglog.caught()
        return []
    from collections import Counter
    n = Counter(m.get("mid") for m in it.get("mods") or [] if m.get("mid"))
    # 3.3.0 owner: a hybrid line (+# to maximum Mana with % Energy Shield) doesn't stand for the mod of its own -
    # only single mods the item has are left out
    have = {_shape(m.get("text")) for m in it.get("mods") or [] if not m.get("mid") or n[m["mid"]] < 2}
    out = [dict({"text": r["text"], "kind": r["kind"], "desecrated": r.get("desecrated", False)},
                **({"rune": r["rune"]} if r.get("rune") else {}))
           for r in rows if _shape(r["text"]) not in have]
    return out + crafted_rows([r for r in rows if not r.get("rune")], have)


def crafted_rows(rows, have=()):
    """3.3.0 owner r73: the crafted mods this class can have - the trade site's crafted stats with the same words
    as one of its lines (that line's side), plus the ones of their own, like "# Prefix Modifier allowed"."""
    side = {r["text"].lower().lstrip("+"): r["kind"] for r in rows if not r.get("desecrated")}
    out = []
    try:
        from . import gamedata
        for st in gamedata.load().get("stats") or []:
            if not (st.get("trade") or {}).get("crafted"):
                continue
            ref = st.get("ref") or ""
            k = side.get(ref.lower().lstrip("+"))
            if k is None and "modifier allowed" not in ref.lower():
                continue
            if _shape(ref) in have:
                continue
            out.append({"text": ref, "kind": k or "Either", "desecrated": False, "crafted": True})
    except Exception:
        buglog.caught()
    return out


def matches(rows, query, kind="All"):
    """Rows whose words hold every word of the query, of the kind picked."""
    words = [w for w in str(query or "").lower().split() if w]
    out = []
    for r in rows:
        if kind == "Desecrated":
            if not r.get("desecrated"):
                continue
        elif kind == "Crafted":
            if not r.get("crafted"):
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
    cat = "crafted" if row.get("crafted") else "desecrated" if row.get("desecrated") else "explicit"
    if not sid or cat != "explicit":                 # the game data knows its trade-site id too (3.3.0 r73: a
        try:                                         # crafted or desecrated mod searches as one)
            from . import gamedata
            entry, _neg = gamedata.stat_for(row["text"].replace("#", "1"), learn=False)
            ids = ((entry or {}).get("trade") or {}).get(cat) or []
            if ids:
                sid, group = ids[0], cat
            elif not sid:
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
         "key": f"{it.get('base')}|{sid}", "crafted": bool(row.get("crafted")),
         "desecrated": bool(row.get("desecrated"))}
    it.setdefault("mods", []).append(m)
    return m
