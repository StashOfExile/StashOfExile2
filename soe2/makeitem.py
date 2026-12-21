"""3.3.0 owner: Make an Item - build an item before it exists: pick a base and item level, add mods, see each mod's
tier, item level and chance to roll, then price check it to see whether it already exists for sale.

Chance: a tier's weight out of every tier the base can roll at that item level, prefixes and suffixes together - one
roll on a blank base. Weights are Krakenbul's (weightdata.json, credit Krakenbul and the Prohibited Library Discord);
tiers, item levels and ranges are the game's own data (gearbook)."""
import re

from . import buglog

WFILE = "weightdata.json"

MAX_SIDE = 3
_CACHE = {}


def _ws():
    from . import wellsouls as W
    return W


def weights():
    if "w" not in _CACHE:
        from .core import datafiles                    # A54: one loader for every data file
        _CACHE["w"] = datafiles.load(WFILE, ok=lambda d: isinstance(d, dict) and isinstance(d.get("bases"), dict),
                                     default={"bases": {}})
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


def base_groups():
    """{base name: its base type's name, "Daggers"}: what a base dropdown groups and searches by."""
    return {b: i.get("cname") or "" for b, i in bases().items()}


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
    return out + rune_options(info, tagset, ilvl, {o["key"] for o in out})


def rune_options(info, tagset, ilvl, have=()):
    """n20261208d14: the tiers a rune lets this base roll, Kolr's Hunt's Marksman mods on gloves, each with "rune":
    the rune's name. No weight: the weight sheet has none, and they stay out of the blank base's pool."""
    from . import gearbook as G
    from .core.rune_mods import opens
    W, names = _ws(), G.rune_names()
    out, words_of = [], _CACHE.setdefault("names", {})
    for tag in sorted(G.rune_tags_for(info["cls"])):
        for tpl, entries in (W.data().get("mods") or {}).items():
            fit = [e for e in entries if opens(e["s"], tag) and not W.weight(e["s"], tagset) > 0]
            for g in sorted({e["g"] for e in fit}):
                tiers = sorted((e for e in fit if e["g"] == g), key=lambda e: -e["l"])
                for n, e in enumerate(tiers, 1):
                    key = e.get("id") or f"{tag}:{g}{n}"
                    if e["l"] > ilvl or key in have:
                        continue
                    words = words_of.get(tpl) or words_of.setdefault(tpl, nice(tpl))
                    out.append({"key": key, "tpl": words, "text": _range_text(words, e.get("r")),
                                "low": _low_text(words, e.get("r")), "side": "Prefix" if e.get("k") == "p" else "Suffix",
                                "tier": n, "ilvl": e["l"], "weight": None, "group": g, "desecrated": False,
                                "r": e.get("r"), "rune": names.get(tag) or tag.title()})
    return out


def crafted_options(opts):
    """r74 owner: the crafted versions of the mods this base rolls (the trade site's crafted stats with the same
    words) - tier "C", no item level or weight."""
    have, spans = {}, {}
    for o in opts:
        if not o["desecrated"]:
            have.setdefault(words_key(o), o["side"])
            spans.setdefault(words_key(o), []).append(o.get("r") or [])
    out = []
    try:
        from . import gamedata
        for st in gamedata.load().get("stats") or []:
            if not (st.get("trade") or {}).get("crafted"):
                continue
            ref = st.get("ref") or ""
            side = have.get(ref.lower().lstrip("+"))
            if side:
                text = _range_text(ref, _span(spans.get(ref.lower().lstrip("+")))) or ref
                out.append({"key": "c:" + ref, "tpl": ref, "text": text, "low": ref.replace("#", "1"), "side": side,
                            "tier": 0, "ilvl": 0, "weight": None, "group": "crafted:" + ref.lower(),
                            "desecrated": False, "crafted": True})
    except Exception:
        buglog.caught()
    return out


def words_key(opt):
    """A mod's words as one key: lower case, no plus. A crafted mod and a rolled mod with the same key are one stat."""
    return opt["tpl"].lower().lstrip("+")


def _span(ranges):
    """Every tier's number ranges -> one range per number, lowest low to highest high. The game data has no values
    for crafted mods: their row shows the span of the base's own tiers."""
    out = []
    for r in ranges or ():
        for i, pair in enumerate(r):
            if i == len(out):
                out.append([pair[0], pair[1]])
            else:
                out[i] = [min(out[i][0], pair[0]), max(out[i][1], pair[1])]
    return out


def _line_keys(tpl):
    """A wording's lines as one lookup key: lower case, no plus, A to Z: "a / b" and "b / a" are one mod."""
    return tuple(sorted(re.sub(r"\s+", " ", p.strip().lower()).lstrip("+") for p in tpl.split(" / ")))


def _by_lines():
    if "by_lines" not in _CACHE:
        idx = {}
        for tpl in (_ws().data().get("mods") or {}):
            idx.setdefault(_line_keys(tpl), tpl)
        _CACHE["by_lines"] = idx
    return _CACHE["by_lines"]


def game_options(keys):
    """r191 owner: every tier of the mod with these wordings in the whole game data, whatever base rolls it. A copied
    item can carry a mod its base's own pool doesn't: a fractured mod from another pool, a Genesis tree mod. Same
    shape as options, with "outside": True and no weight, so no chance to roll is claimed. keys: each line's key."""
    tpl = _by_lines().get(tuple(sorted(keys)))
    if not tpl:
        return []
    entries = (_ws().data().get("mods") or {}).get(tpl) or []
    words = _CACHE.setdefault("names", {}).get(tpl) or _CACHE["names"].setdefault(tpl, nice(tpl))
    out = []
    for g in sorted({e["g"] for e in entries}):
        tiers = sorted((e for e in entries if e["g"] == g), key=lambda e: -e["l"])
        for n, e in enumerate(tiers, 1):
            out.append({"key": "x:" + (e.get("id") or f"{g}{n}:{e['l']}"), "tpl": words,
                        "text": _range_text(words, e.get("r")), "low": _low_text(words, e.get("r")),
                        "side": "Prefix" if e.get("k") == "p" else "Suffix", "tier": n, "ilvl": e["l"],
                        "weight": None, "group": g, "desecrated": bool(e.get("a")), "r": e.get("r"),
                        "outside": True})
    return out


def crafted_any(keys, side):
    """r191 owner: an essence's or a crafted mod the base's pool doesn't roll, found on the trade site's crafted
    stats, on the side the copy's header names. [] when the trade site has no crafted stat with these words."""
    if side not in ("Prefix", "Suffix") or len(keys) != 1:
        return []
    try:
        from . import gamedata
        for st in gamedata.load().get("stats") or []:
            ref = st.get("ref") or ""
            if (st.get("trade") or {}).get("crafted") and _line_keys(ref) == tuple(keys):
                return [{"key": "c:" + ref, "tpl": ref, "text": ref, "low": ref.replace("#", "1"), "side": side,
                         "tier": 0, "ilvl": 0, "weight": None, "group": "crafted:" + ref.lower(),
                         "desecrated": False, "crafted": True, "outside": True}]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        buglog.caught()
    return []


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
    if any(bool(m.get("crafted")) != bool(opt.get("crafted")) and words_key(m) == words_key(opt) for m in mods):
        return "Already on the item"                 # r211 owner: a crafted mod never doubles a rolled one
    if sum(1 for m in mods if m["side"] == opt["side"]) >= MAX_SIDE:
        return "Prefixes full" if opt["side"] == "Prefix" else "Suffixes full"
    return None
