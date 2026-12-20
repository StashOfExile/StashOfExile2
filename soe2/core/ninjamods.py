"""A95, Worm, 19 Dec 2026: each unique's mods in the league being played, read from the poe.ninja unique lists the app
already keeps for Wealth. No request of its own, and no window code here.

Path of Building writes its uniques by hand and can be a patch behind: at 1.0 it still had Radiant Grief's 0.5 mods.
poe.ninja's lists carry the mods the items have in this league, so the newest patch uses them where they are there.

  from_overview(body)        -> {unique name: {"base", "implicit", "explicit"}} from one item overview
  overlay(uniques, mods, game_mods) -> how many uniques took their current mods from the lists, in place

poe.ninja's numbers are the rolls it saw, so "(50-98)%" can stand for a mod of 50 to 100. A line keeps the range
of a mod that holds every roll it saw: the unique's own line when it has one, else the game's unique mod of that
wording with the tightest such range, else poe.ninja's line as it is.
"""
import re

_TAG = re.compile(r"\[([^\]|]*)\|([^\]]*)\]|\[([^\]|]*)\]")


def clean(text):
    """poe.ninja's "[LightRadius|Light Radius]" -> "Light Radius", spaces tidied."""
    s = _TAG.sub(lambda m: m.group(2) if m.group(2) is not None else m.group(3), str(text or ""))
    return " ".join(s.split())


def lines_of(text):
    """One mod's text -> its lines: the game breaks a long mod over lines, and Path of Building keeps those breaks."""
    return [t for t in (clean(x) for x in str(text or "").split("\n")) if t]


def _texts(mods):
    out = []
    for m in mods or []:
        out += lines_of(m.get("text")) if isinstance(m, dict) else []
    return out


def from_overview(body):
    """One poe.ninja item overview -> each unique's mods, from its plain line: not corrupted, the most listed, its
    base without a Runemastered or other prefix when there is one."""
    best = {}
    for ln in (body or {}).get("lines") or []:
        if not isinstance(ln, dict) or not ln.get("name") or not isinstance(ln.get("explicitModifiers"), list):
            continue
        name, base = str(ln["name"]), str(ln.get("baseType") or "")
        rank = (not ln.get("corrupted"), not base.startswith("Runemastered "), int(ln.get("listingCount") or 0))
        if name in best and best[name][0] >= rank:
            continue
        granted = ["Grants Skill: " + t for t in _texts(ln.get("grantedSkillModifiers"))]
        best[name] = (rank, {"base": base, "implicit": _texts(ln.get("implicitModifiers")),
                             "explicit": granted + _texts(ln.get("explicitModifiers"))})
    return {n: v for n, (_r, v) in best.items()}


def _shape(line):
    from ..gamesnap import _shape as shape
    return shape(line)


def _spans(line):
    """"+(30-39)% to Cold Resistance" -> [(30, 39)]; each number or (low-high) in order."""
    out = []
    for m in re.finditer(r"\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\)|(\d+(?:\.\d+)?)", str(line)):
        lo = float(m.group(1) or m.group(3))
        hi = float(m.group(2) or m.group(3))
        out.append((min(lo, hi), max(lo, hi)))
    return out


def _signs(line):
    """The sign before each number, "-(40-20)%" is not "+(20-40)%"."""
    return [m.group(1) for m in re.finditer(r"([+-]?)(?:\(\d+(?:\.\d+)?-\d+(?:\.\d+)?\)|\d+(?:\.\d+)?)", str(line))]


def holds(mod_line, seen_line):
    """Does mod_line, worded the same, have a range for every number that holds what seen_line shows?"""
    if _shape(mod_line) != _shape(seen_line) or _signs(mod_line) != _signs(seen_line):
        return False
    a, b = _spans(mod_line), _spans(seen_line)
    return len(a) == len(b) and all(lo <= s_lo and s_hi <= hi for (lo, hi), (s_lo, s_hi) in zip(a, b))


def _width(line):
    return sum(hi - lo for lo, hi in _spans(line))


def true_line(seen, own, game_lines):
    """The line to show for one mod poe.ninja saw: see the module's note."""
    hit = next((x for x in own if holds(x, seen)), None)
    if hit is not None:
        return hit
    cands = [x for x in game_lines.get(_shape(seen), ()) if holds(x, seen)]
    return min(cands, key=_width) if cands else seen


def game_index(game_mods):
    """The game's unique mods by wording: {shape: [line, ...]}, from a snapshot's "mods"."""
    out = {}
    for k, m in (game_mods or {}).items():
        if str(k).startswith("Unique") and isinstance(m, dict) and m.get("text"):
            for line in lines_of(m["text"]):
                out.setdefault(_shape(line), []).append(line)
    return out


def overlay(uniques, mods, game_mods=None):
    """Today's lines of each unique the lists name become the lists' mods; its "Pre <patch>" history stays."""
    index = game_index(game_mods)
    n = 0
    for name, m in (mods or {}).items():
        u = (uniques or {}).get(name)
        if not isinstance(u, dict) or not m.get("explicit"):
            continue
        own = [clean(x) for x in (u.get("explicit") or [])]
        bases = {str(v.get("base") or "") for v in uniques.values() if isinstance(v, dict)}
        keep = [x for x in own if x.startswith("Requires ") or x in bases]    # not mods: lines it had about itself
        lines = keep + [true_line(x, own, index) for x in m["explicit"]]
        u["explicit"] = lines
        if m.get("implicit"):
            mine = [clean(x) for x in (u.get("implicit") or [])]
            u["implicit"] = [true_line(x, mine, index) for x in m["implicit"]]
        vers = u.get("versions")
        if isinstance(vers, dict) and "Current" in vers:
            vers["Current"] = list(lines)
        u["src"] = "poe.ninja"
        n += 1
    return n
