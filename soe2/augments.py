"""3.3.0 owner: "Without augments" - a listing's defence or DPS worked out again as if its sockets were empty, so a rune that
pads the numbers (an Iron Rune's % increased Armour, Evasion and Energy Shield, a Desert Rune's added fire damage) doesn't
make a listing look better than it is.

The game's sums, from the listing's own numbers - no table of runes, so a new rune with the same wording just works:
  defence  total = (base + flat) * (1 + increased%) * (1 + quality%)
           -> without runes = (total / (1 + all increased%) - rune flat * (1 + quality%)) * (1 + increased% - rune's%)
  damage   per type the same, with added damage per hit; attack speed: aps / (1 + all%) * (1 + all% - rune's%)
Only local lines count (the ones on the item's own properties). A rune line the sums don't know is left in."""
import re

_N = r"(\d+(?:\.\d+)?)"
DEFENCE = {"Energy Shield": "es", "Armour": "ar", "Evasion Rating": "ev", "Evasion": "ev"}
INC = re.compile(r"^" + _N + r"% increased ((?:Armour|Evasion Rating|Evasion|Energy Shield)"
                 r"(?:(?:,| and) (?:Armour|Evasion Rating|Evasion|Energy Shield))*)$", re.I)
FLAT = re.compile(r"^\+" + _N + r" to (?:maximum )?(Energy Shield|Armour|Evasion Rating)$", re.I)
ADDS = re.compile(r"^Adds " + _N + r" to " + _N + r" (Physical|Fire|Cold|Lightning|Chaos) Damage$", re.I)
PHYS_INC = re.compile(r"^" + _N + r"% increased Physical Damage$", re.I)
APS_INC = re.compile(r"^" + _N + r"% increased Attack Speed$", re.I)


def _clean(text):
    """ "+73(70-80) to maximum Energy Shield" -> "+73 to maximum Energy Shield"; "Bonded: ..." stays as it is."""
    return re.sub(r"\(\d+(?:\.\d+)?-\d+(?:\.\d+)?\)", "", str(text or "")).strip()


def _defs_of(words):
    """ "Armour, Evasion and Energy Shield" -> {"ar", "ev", "es"}."""
    return {DEFENCE[w.strip()] for w in re.split(r",| and ", words) if w.strip() in DEFENCE}


def _sums(lines):
    """The local lines' totals: {"inc": {"es": 140}, "flat": {"es": 73}, "adds": {"fire": 185}, "phys": 0, "aps": 25}."""
    out = {"inc": {}, "flat": {}, "adds": {}, "phys": 0.0, "aps": 0.0}
    for t in lines:
        t = _clean(t)
        m = INC.match(t)
        if m:
            for d in _defs_of(m.group(2)):
                out["inc"][d] = out["inc"].get(d, 0.0) + float(m.group(1))
            continue
        m = FLAT.match(t)
        if m:
            d = DEFENCE[m.group(2).title() if m.group(2).lower() != "evasion rating" else "Evasion Rating"]
            out["flat"][d] = out["flat"].get(d, 0.0) + float(m.group(1))
            continue
        m = ADDS.match(t)
        if m:
            k = m.group(3).lower()
            out["adds"][k] = out["adds"].get(k, 0.0) + (float(m.group(1)) + float(m.group(2))) / 2
            continue
        m = PHYS_INC.match(t)
        if m:
            out["phys"] += float(m.group(1))
            continue
        m = APS_INC.match(t)
        if m:
            out["aps"] += float(m.group(1))
    return out


def _num(v):
    m = re.search(_N, str(v or ""))
    return float(m.group(1)) if m else 0.0


def defence_without(total, quality, all_lines, rune_lines, key):
    """One defence (key: es / ar / ev) without what the runes add."""
    a, r = _sums(all_lines), _sums(rune_lines)
    i_all, i_r = a["inc"].get(key, 0.0) / 100, r["inc"].get(key, 0.0) / 100
    f_r, q = r["flat"].get(key, 0.0), quality / 100
    if not i_r and not f_r:
        return total
    base_flat_q = total / (1 + i_all)                    # (base + flat) * (1 + quality)
    return max(0.0, (base_flat_q - f_r * (1 + q)) * (1 + i_all - i_r))


def has_runes(f):
    return any(k == "rune" for _t, _x, k in f.get("mods") or ())


def rail_without(f):
    """The listing's rail as if its runes weren't there -> (value, label, [(line, color)]) or None when the runes
    change nothing the rail shows (or the listing has none)."""
    from .listingcard import rail, DMG_COL
    from .style import C
    if not has_runes(f):
        return None
    lines = [t for _ti, t, k in f.get("mods") or () if k in ("explicit", "fractured", "desecrated", "crafted",
                                                            "implicit", "rune")]
    runes = [t for _ti, t, k in f.get("mods") or () if k == "rune"]
    parts = {n: v for n, v, _a in f.get("parts") or () if v}
    q = _num(parts.get("Quality"))
    now = rail(f)
    if not now:
        return None
    val, lab, _sub = now
    if lab == "DPS":
        aps = _num(parts.get("Attacks per Second"))
        a, r = _sums(lines), _sums(runes)
        aps2 = aps / (1 + a["aps"] / 100) * (1 + (a["aps"] - r["aps"]) / 100) if aps else 0.0
        from .listingcard import _avg_range
        phys = _avg_range(parts.get("Physical Damage"))
        ip_all, ip_r = a["phys"] / 100, r["phys"] / 100
        phys2 = phys / (1 + ip_all) * (1 + ip_all - ip_r) - r["adds"].get("physical", 0.0) * (1 + ip_all - ip_r)
        ele = _avg_range(parts.get("Elemental Damage")) - sum(r["adds"].get(k, 0.0) for k in ("fire", "cold",
                                                                                              "lightning"))
        chaos = _avg_range(parts.get("Chaos Damage")) - r["adds"].get("chaos", 0.0)
        pd, ed, cd = max(0, phys2) * aps2, max(0, ele) * aps2, max(0, chaos) * aps2
        new = pd + ed + cd
        if abs(new - float(val)) < 0.05:
            return None
        sub_ = [(f"{pd:.1f} Physical", DMG_COL["physical"])] if pd else []
        sub_ += [(f"{ed:.1f} Elemental", DMG_COL["fire"])] if ed else []
        sub_ += [(f"{cd:.1f} Chaos", DMG_COL["chaos"])] if cd else []
        sub_.append((f"{val} with augments", C["muted"]))
        return f"{new:.1f}", "DPS", sub_
    key = DEFENCE.get(lab if lab != "Evasion" else "Evasion Rating")
    if not key:
        return None
    new = defence_without(_num(val), q, lines, runes, key)
    if round(new) == round(_num(val)):
        return None
    return str(round(new)), lab, [(f"{val} with augments", C["muted"])]


def prop_without(f, name, value):
    """One property's value as if the listing's runes weren't there ("Energy Shield", "297" -> "212"); value itself
    when the runes don't change it or it isn't a defence."""
    key = DEFENCE.get(name)
    if not key or not has_runes(f):
        return value
    lines = [t for _ti, t, k in f.get("mods") or () if k in ("explicit", "fractured", "desecrated", "crafted",
                                                            "implicit", "rune")]
    runes = [t for _ti, t, k in f.get("mods") or () if k == "rune"]
    q = _num({n: v for n, v, _a in f.get("parts") or () if v}.get("Quality"))
    return str(round(defence_without(_num(value), q, lines, runes, key)))
