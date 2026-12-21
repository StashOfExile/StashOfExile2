"""A weapon's numbers once its mods are on: physical and elemental damage, attacks per second, critical hit chance
and damage per second. The Forge shows them under the item it builds.

How the game works them out, checked on real copied items:
  physical = (base + added) x (1 + increased Physical Damage / 100) x (1 + quality / 100), each end rounded
  a base whose implicit makes a share of its damage an element: that share, rounded down, leaves its physical
  a base that adds an element's damage of its own, like a quarterstaff's lightning: that damage on the base
  elemental = that share plus the base's own plus the added damage of each element
  attacks per second = base, to two decimals, x (1 + increased Attack Speed / 100)
  critical hit chance = (base + added) x (1 + increased Critical Hit Chance / 100)
A mod line with a range, like "(170-179)% increased Physical Damage", is read at its low or its high end."""
import re

ELEMENTS = ("Fire", "Cold", "Lightning")
_RANGE = re.compile(r"\((\d+(?:\.\d+)?)[–-](\d+(?:\.\d+)?)\)")
_ROLLED = re.compile(r"(\d+(?:\.\d+)?)\(\d+(?:\.\d+)?[–-]\d+(?:\.\d+)?\)")
_INC_PHYS = re.compile(r"^(\d+(?:\.\d+)?)% increased Physical Damage$", re.I)
_ADDS = re.compile(r"^Adds (\d+(?:\.\d+)?) to (\d+(?:\.\d+)?) (Physical|Fire|Cold|Lightning|Chaos) Damage$", re.I)
_INC_SPEED = re.compile(r"^(\d+(?:\.\d+)?)% increased Attack Speed$", re.I)
_INC_CRIT = re.compile(r"^(\d+(?:\.\d+)?)% increased Critical Hit Chance$", re.I)
_ADD_CRIT = re.compile(r"^\+(\d+(?:\.\d+)?)% to Critical Hit Chance$", re.I)


def _rnd(v):
    return int(v + 0.5 + 1e-9)


def _rnd2(v):
    """Two decimals, half up, as the game shows attack speed and critical hit chance: 1.605 is 1.61."""
    return int(v * 100 + 0.5 + 1e-6) / 100.0


def at_end(line, high=False):
    """A mod line with its ranges read at one end, and a rolled value like 44(40-49) as rolled."""
    line = _ROLLED.sub(lambda m: m.group(1), str(line))
    return _RANGE.sub(lambda m: m.group(2 if high else 1), line).strip()


def stats(base, lines, quality=0, high=False):
    """base: {"phys": [min, max], "aps": 1.6, "crit": 15.0}, with "split" and "ele" on some bases. lines: the item's mod lines, a hybrid's lines apart or
    joined by a new line. -> {"phys": (min, max), "ele": {element: (min, max)}, "chaos": (min, max), "aps", "crit",
    "pdps", "edps", "dps"}, or None when the base has no weapon numbers."""
    if not base or not base.get("phys"):
        return None
    inc_phys = 0.0
    add = {"Physical": [0.0, 0.0], "Chaos": [0.0, 0.0], **{e: [0.0, 0.0] for e in ELEMENTS}}
    inc_speed = inc_crit = add_crit = 0.0
    for raw in lines or ():
        for line in str(raw).splitlines():
            t = at_end(line, high)
            m = _INC_PHYS.match(t)
            if m:
                inc_phys += float(m.group(1))
                continue
            m = _ADDS.match(t)
            if m:
                k = m.group(3).title()
                add[k][0] += float(m.group(1))
                add[k][1] += float(m.group(2))
                continue
            m = _INC_SPEED.match(t)
            if m:
                inc_speed += float(m.group(1))
                continue
            m = _INC_CRIT.match(t)
            if m:
                inc_crit += float(m.group(1))
                continue
            m = _ADD_CRIT.match(t)
            if m:
                add_crit += float(m.group(1))
    for el, pair in (base.get("ele") or {}).items():
        if el in add and pair:
            add[el][0] += float(pair[0])
            add[el][1] += float(pair[-1])
    lo, hi = base["phys"]
    split = base.get("split") or {}
    share = sum(split.values()) / 100.0
    for el, pct in split.items():
        add[el][0] += int(lo * pct / 100.0 + 1e-9)
        add[el][1] += int(hi * pct / 100.0 + 1e-9)
    if share:
        lo, hi = int(lo * (1 - share) + 1e-9), int(hi * (1 - share) + 1e-9)
    k = (1 + inc_phys / 100.0) * (1 + float(quality or 0) / 100.0)
    phys = (_rnd((lo + add["Physical"][0]) * k), _rnd((hi + add["Physical"][1]) * k))
    ele = {e: (_rnd(add[e][0]), _rnd(add[e][1])) for e in ELEMENTS if add[e][1]}
    chaos = (_rnd(add["Chaos"][0]), _rnd(add["Chaos"][1])) if add["Chaos"][1] else None
    aps = _rnd2(_rnd2(base["aps"]) * (1 + inc_speed / 100.0))     # the base as the game shows it, then the speed
    crit = _rnd2((base.get("crit", 0) + add_crit) * (1 + inc_crit / 100.0))
    avg = lambda pair: (pair[0] + pair[1]) / 2.0
    pdps = avg(phys) * aps
    edps = sum(avg(v) for v in ele.values()) * aps
    cdps = avg(chaos) * aps if chaos else 0.0
    return {"phys": phys, "ele": ele, "chaos": chaos, "aps": aps, "crit": crit, "pdps": round(pdps, 1),
            "edps": round(edps, 1), "dps": round(pdps + edps + cdps, 1)}


def card_lines(base, lines, quality=0):
    """-> [(label, value)] for an item card: the game's own words, each value at the mods' low end and, when that
    differs, "to" their high end. [] when the base is not a weapon."""
    lo, hi = stats(base, lines, quality, False), stats(base, lines, quality, True)
    if not lo:
        return []
    pair = lambda p: f"{p[0]}-{p[1]}"
    both = lambda a, b: a if a == b else f"{a} to {b}"
    out = [("Physical Damage", both(pair(lo["phys"]), pair(hi["phys"])))] if hi["phys"][1] else []
    els = [el for el in ELEMENTS if el in hi["ele"]]
    if len(els) == 1:                                # the game: "Cold Damage: 1-3" for one element
        el = els[0]
        out.append((f"{el} Damage", both(pair(lo["ele"].get(el, (0, 0))), pair(hi["ele"][el]))))
    elif els:                                        # and one "Elemental Damage" line for two or three
        out.append(("Elemental Damage", ", ".join(
            f"{both(pair(lo['ele'].get(el, (0, 0))), pair(hi['ele'][el]))} {el.lower()}" for el in els)))
    if hi["chaos"]:
        out.append(("Chaos Damage", both(pair(lo["chaos"] or (0, 0)), pair(hi["chaos"]))))
    out.append(("Critical Hit Chance", both(f"{lo['crit']:.2f}%", f"{hi['crit']:.2f}%")))
    out.append(("Attacks per Second", both(f"{lo['aps']:.2f}", f"{hi['aps']:.2f}")))
    out.append(("Damage per Second", both(f"{lo['dps']:.1f}", f"{hi['dps']:.1f}")))
    return out


# ---------------------------------------------------------------- armour pieces
# Checked on 25 real copied armour pieces: (base + added) x (1 + increased / 100), each rounded; quality, as on
# weapons, a separate boost (not yet seen on an armour copy).
_DEF = (("ar", "Armour", "Armour"), ("ev", "Evasion Rating", "Evasion"), ("es", "Energy Shield", "Energy Shield"))
_DEF_FLAT = {"ar": re.compile(r"^\+(\d+(?:\.\d+)?) to Armour$", re.I),
             "ev": re.compile(r"^\+(\d+(?:\.\d+)?) to Evasion Rating$", re.I),
             "es": re.compile(r"^\+(\d+(?:\.\d+)?) to maximum Energy Shield$", re.I)}
_DEF_INC = re.compile(r"^(\d+(?:\.\d+)?)% increased (Armour|Evasion Rating|Evasion|Energy Shield)"
                      r"(?:,? (?:and )?(Armour|Evasion|Energy Shield))?(?:,? and (Armour|Evasion|Energy Shield))?$", re.I)
_DEF_KEY = {"armour": "ar", "evasion rating": "ev", "evasion": "ev", "energy shield": "es"}


def defences(base, lines, quality=0, high=False):
    """base: gamedata.json's {"ar": [min, max], ...}, or {"ar": 89}. -> {"ar": n, ...} for the defences the base
    has, or None. A range counts at its top: the base's own value."""
    base = {k: (v[-1] if isinstance(v, (list, tuple)) and v else v) for k, v in (base or {}).items()}
    if not base or not any(base.get(k) for k, _l, _w in _DEF):
        return None
    flat = {k: 0.0 for k, _l, _w in _DEF}
    inc = {k: 0.0 for k, _l, _w in _DEF}
    for raw in lines or ():
        for line in str(raw).splitlines():
            t = at_end(line, high)
            for k, rx in _DEF_FLAT.items():
                m = rx.match(t)
                if m:
                    flat[k] += float(m.group(1))
            m = _DEF_INC.match(t)
            if m:
                for word in m.groups()[1:]:
                    if word:
                        inc[_DEF_KEY[word.lower()]] += float(m.group(1))
    q = 1 + float(quality or 0) / 100.0
    return {k: _rnd((base.get(k, 0) + flat[k]) * (1 + inc[k] / 100.0) * q) for k, _l, _w in _DEF if base.get(k)}


def defence_lines(base, lines, quality=0):
    """-> [(label, value)] in the game's own words for an armour piece, low end "to" high end; [] for other items."""
    lo, hi = defences(base, lines, quality, False), defences(base, lines, quality, True)
    if not lo:
        return []
    return [(label, str(lo[k]) if lo[k] == hi[k] else f"{lo[k]} to {hi[k]}") for k, label, _w in _DEF if k in lo]
