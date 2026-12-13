"""r188 owner, items 16 and 19: a copied item into The Forge. No tkinter.

read_copy(text) reads the item with the game-data reader every price check uses (gamedata.read_item). match_mods
finds each copied mod in Make an Item's mod list for that base (makeitem.options): its tier from the copy's own
header when it has one, else from where its numbers sit. A mod that list doesn't have is looked up over the whole
game data, makeitem.game_options and makeitem.crafted_any: r191 owner, a fractured mod from another pool or an
essence's mod is found too. Craft Cost Tracker uses the same list as its mod pool: pool_names, side_of,
filter_names and item_view. No entry ever shows a bare "#": a pool entry shows its range over every tier the base
rolls, "+(10–119) to maximum Life", as Make an Item does."""
import re

from .. import gamedata
from .. import makeitem as MI
from ..mods import strip_markup

NOT_ITEM = "Not an item"
NO_BASE = "Base not found"

MAX_SIDE = 3
_SKIP_KINDS = ("implicit", "rune", "enchant", "unique")
_RANGE = re.compile(r"\(\s*[-+−]?\d+(?:\.\d+)?\s*[-–—]+\s*[-+−]?\d+(?:\.\d+)?\s*\)")
_TAG = re.compile(r"\s*\((implicit|rune|enchant|crafted|desecrated|fractured|augmented)\)\s*$", re.I)
_NUM = re.compile(r"[-+−]?\d+(?:[.,]\d+)?")
_RANGE_ALONE = re.compile(r"(?<![\d.])\(\s*[-+−]?\d+(?:\.\d+)?\s*[-–—]+\s*[-+−]?\d+(?:\.\d+)?\s*\)")
_SWAP = re.compile(r"\s*(?:→|->)\s*")
ANNUL = "Annulment"                               # a step that used one takes its result off the item


def line_key(text):
    """A mod line's wording without its numbers: "+95(85-99) to maximum Life" -> "# to maximum life"."""
    t = _TAG.sub("", strip_markup(gamedata.plain_minus(text or "")))
    t = _RANGE_ALONE.sub("#", t)                  # "+(10–119) to ..." is one roll: "#"
    t = _RANGE.sub("", t)                         # "+95(85-99) to ...": the roll's number stays, its range goes
    t = _NUM.sub("#", t)
    return re.sub(r"\s+", " ", t).strip().lower().lstrip("+")


def tpl_key(tpl):
    """A mod list wording, one line of it: "+# to maximum Life" -> "# to maximum life"."""
    return re.sub(r"\s+", " ", (tpl or "").strip().lower()).lstrip("+")


def _parts(opt):
    return [tpl_key(p) for p in opt["tpl"].split(" / ")]


def read_copy(text, known=None):
    """A copied item -> {"base", "ilvl", "quality", "sockets", "rarity", "mods", "error"}. mods: its explicit mods
    from the reader, implicits and runes left out. error is NOT_ITEM, or NO_BASE when the base isn't one of known
    (Make an Item's bases), else None."""
    out = {"base": None, "name": "", "ilvl": None, "quality": 0, "sockets": 0, "rarity": "", "mods": [],
           "error": NOT_ITEM}
    try:
        it = gamedata.read_item(text or "")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        it = None
    if not it:
        return out
    out.update(base=it.get("base"), name=it.get("name") or "", ilvl=it.get("ilvl"), quality=it.get("quality") or 0,
               sockets=it.get("sockets") or 0, rarity=it.get("rarity") or "", error=None)
    if not it.get("base") or (known is not None and it["base"] not in known):
        out["error"] = NO_BASE
    out["mods"] = [m for m in it.get("mods") or [] if m.get("kind") not in _SKIP_KINDS]
    return out


def _groups(mods):
    """The copy's lines, one list per mod: the lines of one hybrid share one header in an advanced copy."""
    out, prev = [], None
    for m in mods:
        key = (m.get("kind"), m.get("affix"), m.get("tier"))
        if m.get("affix") is not None and key == prev and out:
            out[-1].append(m)
        else:
            out.append([m])
        prev = key
    return out


def _fits(opt, lines):
    """True when every number of the copy sits in this tier's ranges."""
    vals = [abs(v) for ln in lines for v in ln.get("values") or []]
    rng = opt.get("r") or []
    if not vals or len(vals) != len(rng):
        return False
    return all(min(r) - 1e-6 <= v <= max(r) + 1e-6 for v, r in zip(vals, rng))


def _source_ok(opt, src):
    if src == "crafted":
        return bool(opt.get("crafted"))
    if opt.get("crafted"):
        return False
    return True


def _pick(cands, lines):
    """The one tier of this mod the copy shows: where its numbers sit, the header's tier breaking a tie, else the
    header's tier, else the best allowed. The numbers come first: the game's tier count and the data's can differ."""
    src = next((ln.get("source") for ln in lines if ln.get("source")), None)
    cands = [o for o in cands if _source_ok(o, src)]
    if not cands:
        return None
    des = [o for o in cands if o.get("desecrated")]
    plain = [o for o in cands if not o.get("desecrated")]
    cands = (des or plain) if src == "desecrated" else (plain or des)
    tier = next((ln.get("tier") for ln in lines if ln.get("tier")), None)
    pool = [o for o in cands if _fits(o, lines)] or cands
    hit = [o for o in pool if o["tier"] == tier]
    if hit:
        return hit[0]
    return min(pool, key=lambda o: o["tier"])


def _find(keys, opts, side=None):
    want = sorted(keys)
    return [o for o in opts if sorted(_parts(o)) == want and (side is None or o["side"] == side)]


def _side_word(lines):
    k = (lines[0].get("kind") or "").lower()
    return {"prefix": "Prefix", "suffix": "Suffix"}.get(k)


def match_mods(item_mods, opts):
    """The copy's mods -> (Make an Item mods, [lines not found]). Each mod is its option with "copied": the copy's own
    line or lines. Lines the list doesn't have, and mods past three a side, are returned as not found."""
    mods, missed, left = [], [], []
    for lines in _groups(item_mods):
        keys = [line_key(ln.get("text")) for ln in lines]
        got = _pick(_find(keys, opts, _side_word(lines)) or _find(keys, opts), lines)
        if got is None and len(lines) == 1 and lines[0].get("affix") is None:
            left.append(lines[0])
            continue
        _add(mods, missed, got or _outside(keys, lines), lines)
    while left:                                     # a plain copy writes a hybrid as two lines with no header
        first = left.pop(0)
        k1 = line_key(first.get("text"))
        pair = None
        for other in left:
            got = _pick(_find([k1, line_key(other.get("text"))], opts), [first, other])
            if got is not None:
                pair = (other, got)
                break
        if pair:
            left.remove(pair[0])
            _add(mods, missed, pair[1], [first, pair[0]])
        else:
            got = _outside([k1], [first])
            if got is None:
                missed.append(first.get("text") or "")
            else:
                _add(mods, missed, got, [first])
    return mods, missed


def _outside(keys, lines):
    """r191 owner: a mod the base's own pool doesn't roll, looked up over the whole game data and the trade site's
    crafted stats: a fractured mod from another pool, an essence's mod. None when the game data doesn't know it."""
    side = _side_word(lines)
    cands = MI.game_options(keys) + MI.crafted_any(keys, side)
    return _pick(_find(keys, cands, side) or _find(keys, cands), lines)


def _add(mods, missed, opt, lines):
    text = " / ".join(_clean(ln.get("text")) for ln in lines)
    if opt is None or any(m["group"] == opt["group"] for m in mods) or \
            sum(1 for m in mods if m["side"] == opt["side"]) >= MAX_SIDE:
        missed.append(text)
        return
    mods.append(dict(opt, copied=text))


def _clean(text):
    return re.sub(r"\s+", " ", _RANGE.sub("", _TAG.sub("", text or ""))).strip()


# ---- Craft Cost Tracker: the base type's mod pool

def _num(x):
    return str(int(x)) if float(x).is_integer() else f"{float(x):g}"


def range_text(tpl, opts):
    """A pool entry's words with each "#" as its range over every tier listed: "+(10–119) to maximum Life"."""
    rngs = [o.get("r") or [] for o in opts if o["tpl"] == tpl and not o.get("crafted")]
    parts = iter(range(tpl.count("#")))

    def one(_m):
        i = next(parts)
        vals = [v for r in rngs if i < len(r) for v in r[i]]
        if not vals:
            return "#"
        lo, hi = min(vals), max(vals)
        return _num(lo) if lo == hi else f"({_num(lo)}–{_num(hi)})"
    return re.sub(r"#", one, tpl)


def pool_names(opts):
    """Every mod this base can roll, one entry for all its tiers, with its range, A to Z. Crafted mods left out."""
    seen = {}
    for o in opts:
        if not o.get("crafted"):
            seen.setdefault(o["tpl"].lower(), o["tpl"])
    return sorted((range_text(t, opts) for t in seen.values()), key=lambda n: _sort_key(n))


def _sort_key(name):
    return re.sub(r"[^a-z ]", "", name.lower()).strip()


def _entry(name, opts):
    """The pool option a pool entry or a rolled line stands for, or None for free text."""
    n = (name or "").strip()
    if not n:
        return None
    key = sorted(line_key(p) for p in n.split(" / "))
    for o in opts:
        if not o.get("crafted") and (o["tpl"].lower() == n.lower() or sorted(_parts(o)) == key):
            return o
    return None


def side_of(name, opts):
    """"Prefix" or "Suffix" for a pool entry or a rolled line of one; None for free text."""
    o = _entry(name, opts)
    return o["side"] if o else None


def shown_text(name, opts):
    """What the item view shows for a result: the rolled line as typed, else the pool's range for each "#"."""
    n = (name or "").strip()
    o = _entry(n, opts)
    if o is not None and "#" in n:
        return range_text(o["tpl"], opts)
    return n


def filter_names(names, typed):
    """The entries holding every typed word: "fire res" finds "+(10–45)% to Fire Resistance"."""
    words = [w for w in (typed or "").lower().split() if w]
    if not words:
        return list(names)
    return [n for n in names if all(w in n.lower() for w in words)]


def step_change(step):
    """A logged step -> (the mod it took off or "", the mod it added or ""). "A → B" takes A off and adds B, as a
    Chaos Orb does; a step that used an Annulment takes its result off."""
    res = (step.get("result") or "").strip()
    bits = _SWAP.split(res, maxsplit=1)
    if len(bits) == 2:
        return bits[0].strip(), bits[1].strip()
    if any(ANNUL.lower() in (u.get("name") or "").lower() for u in step.get("used") or []):
        return res, ""
    return "", res


def _take_off(side_list, name):
    key = sorted(line_key(p) for p in name.split(" / "))
    for i in range(len(side_list) - 1, -1, -1):
        if sorted(line_key(p) for p in side_list[i].split(" / ")) == key:
            del side_list[i]
            return True
    return False


def item_view(start_mods, steps, opts):
    """The item so far: the mods it was copied in with, then each step's change, in order. A side keeps its last
    MAX_SIDE mods. -> {"Prefix": [text], "Suffix": [text]}."""
    out = {"Prefix": [], "Suffix": []}
    for m in start_mods or []:
        if m.get("side") in out and m.get("text"):
            out[m["side"]].append(m["text"])
    for st in steps or []:
        if not isinstance(st, dict):
            st = {"result": str(st or "")}
        old, new = step_change(st)
        if old:
            for side in out.values():
                if _take_off(side, old):
                    break
        side = side_of(new, opts) if new else None
        if side in out:
            out[side].append(shown_text(new, opts))
    return {k: v[-MAX_SIDE:] for k, v in out.items()}
