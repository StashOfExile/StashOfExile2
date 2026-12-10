"""3.3.0 owner: Make an Item - build an item before it exists: pick a base and item level, add mods, see each mod's
tier, item level and chance to roll, then price check it to see whether it already exists for sale.

Chance: a tier's weight out of every tier the base can roll at that item level, prefixes and suffixes together - one
roll on a blank base. Weights are Krakenbul's (weightdata.json, credit Krakenbul and the Prohibited Library Discord);
tiers, item levels and ranges are the game's own data (gearbook)."""
import re

from . import buglog
from .config import APP_DIR, P, RESOURCE_DIR

WFILE = "weightdata.json"

MAX_SIDE = 3
_CACHE = {}


def _ws():
    from . import wellsouls as W
    return W


def weights():
    if "w" not in _CACHE:
        import json
        import os
        _CACHE["w"] = {"bases": {}}
        for path in (P(WFILE), os.path.join(RESOURCE_DIR, WFILE), os.path.join(APP_DIR, WFILE)):
            try:
                with open(path, encoding="utf-8") as f:
                    d = json.load(f)
            except Exception:
                continue
            if isinstance(d.get("bases"), dict):
                _CACHE["w"] = d
                break
    return _CACHE["w"]


def bases():
    """{base name: {"cls": class key, "cname": "Rings", "ee2": "Ring", "tags": [...]}} - gear the game data rolls."""
    if "bases" in _CACHE:
        return _CACHE["bases"]
    from . import gearbook as G
    by_ee2 = {}
    from . import gamedata
    for k, v in (gamedata.load().get("classes") or {}).items():
        if v.get("ee2") and k in dict(G.classes()):
            by_ee2[v["ee2"]] = (k, v.get("name") or k)
    out = {}
    for b in _ws().data().get("bases") or []:
        got = by_ee2.get(b["c"])
        if got and "not_for_sale" not in b["t"]:
            out[b["n"]] = {"cls": got[0], "cname": got[1], "ee2": b["c"], "tags": list(b["t"])}
    _CACHE["bases"] = out
    return out


def weight_base(base):
    """The weight sheet's name for a base: "RING", "BOOTS (STR/DEX)" - None when the sheet has no such base."""
    info = bases().get(base)
    if not info:
        return None
    name = info["ee2"].upper()
    if info["ee2"] == "Quarterstaff":
        name = "WARSTAFF"
    have = weights().get("bases") or {}
    for t in info["tags"]:
        m = re.fullmatch(r"((?:str|dex|int)(?:_(?:str|dex|int))?)_armour", t)
        if m and f"{name} ({m.group(1).upper().replace('_', '/')})" in have:
            return f"{name} ({m.group(1).upper().replace('_', '/')})"
    for t in info["tags"]:
        m = re.fullmatch(r"((?:str|dex|int)(?:_(?:str|dex))?)_shield", t)
        if m and f"{name} ({m.group(1).upper().replace('_', '/')})" in have:
            return f"{name} ({m.group(1).upper().replace('_', '/')})"
    return name if name in have else None


def _wkey(tpl):
    """A mod's key in the weight sheet: lower case, no plus, a hybrid's lines in A-Z order (the sheet and the game
    data list them in different orders)."""
    parts = re.split(r" / |, (?=#|\+#)", tpl.strip().lower())
    return " | ".join(sorted(p.strip().lstrip("+") for p in parts))


def nice(tpl):
    """The game's own words and capitals: "# to maximum life" -> "+# to maximum Life". A hybrid's lines one by one
    ("a / b")."""
    if " / " in tpl:
        return " / ".join(nice(p) for p in tpl.split(" / "))
    text = tpl[:1].upper() + tpl[1:]
    try:
        from . import gamedata
        entry, _neg = gamedata.stat_for(tpl.replace("#", "1"), learn=False)
        if entry and entry.get("ref") and entry["ref"].lower() == tpl.lower():
            text = entry["ref"]
    except Exception:
        buglog.caught()
    if re.match(r"#%? to ", text):              # the game writes a plus on "to" lines: "+43% to Fire Resistance"
        text = "+" + text
    return text


def _range_text(tpl, rng):
    """"+# to maximum Life" with [[100, 119]] -> "+(100–119) to maximum Life"."""
    parts = iter(rng or [])

    def one(_m):
        r = next(parts, None)
        if not r:
            return "#"
        lo, hi = (int(x) if float(x).is_integer() else x for x in r)
        return str(lo) if lo == hi else f"({lo}–{hi})"
    return re.sub(r"#", one, tpl)


def _low_text(tpl, rng):
    """Each number at the low end of its tier's range: the price check asks "does this tier exist for sale"."""
    parts = iter(rng or [])

    def one(_m):
        r = next(parts, None)
        if not r:
            return "1"
        v = float(r[0])
        return str(int(v)) if v.is_integer() else f"{v:g}"
    return re.sub(r"#", one, tpl)


def options(base, ilvl):
    """Every tier this base can roll at this item level: [{"key", "tpl", "text", "side", "tier", "ilvl", "weight",
    "group", "desecrated", "r"}], tier 1 the best; r is the tier's number ranges. weight is None when the sheet has
    none for it."""
    info = bases().get(base)
    if not info:
        return []
    W = _ws()
    tagset = set(info["tags"])
    raw = ((weights().get("bases") or {}).get(weight_base(base) or "") or {})
    sheet = {k: {_wkey(t): v for t, v in (raw.get(k) or {}).items()} for k in ("p", "s")}
    out, names = [], _CACHE.setdefault("names", {})
    for tpl, entries in (W.data().get("mods") or {}).items():
        fit = [e for e in entries if W.weight(e["s"], tagset) > 0]
        for g in sorted({e["g"] for e in fit}):
            tiers = sorted((e for e in fit if e["g"] == g), key=lambda e: -e["l"])
            for n, e in enumerate(tiers, 1):
                if e["l"] > ilvl:
                    continue
                side = "Prefix" if e.get("k") == "p" else "Suffix"
                sw = sheet.get(e.get("k", "s"), {}).get(_wkey(tpl)) or []
                w = next((x[1] for x in sw if x[0] == e["l"]), None)
                if w is None and n <= len(sw):           # (the sheet's patch moved an item level: tier by tier)
                    w = sw[n - 1][1]
                words = names.get(tpl) or names.setdefault(tpl, nice(tpl))
                out.append({"key": e.get("id") or f"{g}{n}", "tpl": words,
                            "text": _range_text(words, e.get("r")), "low": _low_text(words, e.get("r")), "side": side, "tier": n,
                            "ilvl": e["l"], "weight": w, "group": g, "desecrated": bool(e.get("a")),
                            "r": e.get("r")})
    return out


def crafted_options(opts):
    """r74 owner: the crafted versions of the mods this base rolls (the trade site's crafted stats with the same
    words) - tier "C", no item level or weight."""
    have = {}
    for o in opts:
        if not o["desecrated"]:
            have.setdefault(o["tpl"].lower().lstrip("+"), o["side"])
    out = []
    try:
        from . import gamedata
        for st in gamedata.load().get("stats") or []:
            if not (st.get("trade") or {}).get("crafted"):
                continue
            ref = st.get("ref") or ""
            side = have.get(ref.lower().lstrip("+"))
            if side:
                out.append({"key": "c:" + ref, "tpl": ref, "text": ref, "low": ref.replace("#", "1"), "side": side,
                            "tier": 0, "ilvl": 0, "weight": None, "group": "crafted:" + ref.lower(),
                            "desecrated": False, "crafted": True})
    except Exception:
        buglog.caught()
    return out


def total_weight(opts):
    """The weight of every normal (not desecrated) tier in the list: the pool one roll draws from."""
    return sum(o["weight"] or 0 for o in opts if not o["desecrated"])


def chance(opt, total):
    """-> a 0..1 chance, or None when the mod has no weight."""
    if not opt.get("weight") or not total or opt.get("desecrated") or opt.get("crafted"):
        return None
    return opt["weight"] / total


def pct(c):
    if c is None:
        return "no weight data"
    return f"{c * 100:.2f}%" if c < 0.01 else f"{c * 100:.1f}%"


def item_text(base, ilvl, mods, quality=0, sockets=0):
    """The item as the game copies it, each mod at the low end of its tier - what Price Checks reads. A hybrid mod
    is two lines, as in the game."""
    info = bases().get(base) or {}
    lines = [f"Item Class: {info.get('cname', '')}", "Rarity: Rare", "Made Item", base, "--------"]
    if quality:
        lines += [f"Quality: +{int(quality)}%", "--------"]
    if sockets:
        lines += ["Sockets: " + " ".join("S" for _ in range(int(sockets))), "--------"]
    lines += [f"Item Level: {int(ilvl)}", "--------"]
    for m in mods:
        lines += m["low"].split(" / ")
    return "\n".join(lines) + "\n"


def best_allowed(mod, opts):
    """After the item level changed: the same mod's best tier still allowed, or None when none is."""
    same = [o for o in opts if o["group"] == mod["group"] and o["side"] == mod["side"]]
    return min(same, key=lambda o: o["tier"]) if same else None


def tiers_of(mod, opts):
    """Every tier of this mod the item can roll now, best first."""
    return sorted((o for o in opts if o["group"] == mod["group"] and o["side"] == mod["side"]),
                  key=lambda o: o["tier"])


def can_add(mods, opt):
    """None when the mod fits, else why not: "Prefixes full" / "Suffixes full" / "Already on the item"."""
    if any(m["group"] == opt["group"] for m in mods):
        return "Already on the item"
    if sum(1 for m in mods if m["side"] == opt["side"]) >= MAX_SIDE:
        return "Prefixes full" if opt["side"] == "Prefix" else "Suffixes full"
    return None
