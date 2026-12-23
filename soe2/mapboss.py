"""3.3.0 owner: Map Boss (BETA helper) - press the Read Key in a map: a card over the game names its boss, from the
boss list (bosses.py). Where you are comes from the game's log (the area you entered), so the card needs nothing
from the screen. Its one switch: Overlay › Helpers."""
from .config import SETTINGS

NAME = "Map Boss"
DEFAULTS = {"on": True}         # new installs only: config.keep_old_place keeps an older install's off


def cfg():
    c = SETTINGS.setdefault("map_boss", {})
    for k, v in DEFAULTS.items():
        c.setdefault(k, v)
    return c


def card_for(area_id):
    """The map you're in (its area id from the log) -> (map name, [bosses], info lines) or None (no boss known)."""
    if not area_id:
        return None
    from .tracker import pretty_area
    return card_for_name(pretty_area(area_id))


def rank_line(name):
    """r156 owner: the map's Map Library ranks on its card - yours and the community's - or ""."""
    try:
        from . import maplib as ML
        mine, com = ML.ranks().get(name), (ML.community().get(name) or {}).get("rank")
    except Exception:
        return ""
    bits = ([f"Your rank {mine}"] if mine else []) + ([f"Community {com}"] if com else [])
    return " · ".join(bits)


def card_for_name(name, any_map=False):
    """A map's name (the log's, or read off the Atlas) -> (map name, [bosses], info lines) or None.
    any_map (r156, the Atlas): a known map with no boss of ours still gets a card with its ranks."""
    if not name:
        return None
    from . import bosses as BS
    from .core.unique_map_tips import tip_for
    who = BS.bosses_for(name)
    rl = rank_line(name)
    tip = tip_for(name)                                  # n20261206h: a unique map's one-line tip, first
    if not who:
        if tip or any_map and name.lower() in _areas():
            return name, [], [x for x in (tip, rl) if x]
        return None
    lines = [(None, tip)] if tip else []
    for b in who:
        inf = BS.info(b)
        bits = []
        if inf.get("resist"):
            bits.append("Resistances: " + " · ".join(f"{k} {v}" for k, v in inf["resist"].items()))   # owner, 6 Dec
        if inf.get("immune"):
            bits.append(", ".join(inf["immune"]))
        if inf.get("damage"):
            bits.append("Deals " + ", ".join(inf["damage"]))
        bits += list(inf.get("mechanics") or [])
        if bits or len(who) > 1:                         # PR 339 review: a boss with no detail keeps its name line
            lines.append((b, "\n".join(bits)))
    if len(who) == 1:
        return name, who, [t for _b, t in lines] + ([rl] if rl else [])
    same = {}                                            # 6 Dec r151: bosses with the same stats share one block
    for b, t in lines[1 if tip else 0:]:
        same.setdefault(t, []).append(b)
    return name, who, ([tip] if tip else []) + [" · ".join(bs) + ("\n" + t if t else "") for t, bs in same.items()] \
        + ([rl] if rl else [])


ALIASES = {"estazunti's vault": "Sealed Vault"}   # owner, 6 Dec: the Atlas names Sealed Vault this way


def name_from_tooltip(lines):
    """An Atlas node's panel, read -> the map's name, or None. Only the title counts: the line right above
    "Biome:" (6 Dec r150: a mod line, "...Explosive Placement Range", read as Ravine; r152: "...a safe port to"
    read as Port). No Biome line, no guess. A known map with no boss of ours: its name, r156."""
    import difflib
    import re
    from . import bosses as BS
    lines = [t for t in (str(x).strip() for x in lines or []) if len(re.sub(r"[^A-Za-z]", "", t)) >= 3]
    biome = next((i for i, t in enumerate(lines) if re.search(r"B[I1LlJ!|]O?M[EF]", t.upper())), None)
    names = {n.lower(): n for n in BS.maps()}
    known = _areas()
    # r153: Windows' reader may not see "Biome" as such: then every line, but only whole-line matches
    near = lines[max(0, biome - 2):biome][::-1] if biome is not None else lines[:6]
    for t in near:
        clean = " ".join(re.sub(r"[^A-Za-z' -]", " ", t.replace("\u2019", "'")).split()).lower().strip(" -'")
        if not clean:
            continue
        for k, v in ALIASES.items():
            if difflib.SequenceMatcher(None, clean, k).ratio() >= 0.85:
                return v
        hit = names.get(clean) or next(iter(difflib.get_close_matches(clean, list(names), n=1, cutoff=0.85)), None)
        if hit:
            return names.get(hit, hit)
        if clean in known:
            return known[clean]                           # r156: no boss of ours, the card still names it
    return None


_AREAS = {}


def _areas():
    """{lower-case area name: name} from mapdata.json - every Atlas area, boss or not."""
    if not _AREAS:
        from .core import datafiles                    # A54: one loader for every data file
        d = datafiles.load("mapdata.json", ok=lambda d: isinstance(d, dict) and isinstance(d.get("areas"), dict))
        for v in ((d or {}).get("areas") or {}).values():
            if isinstance(v, dict) and v.get("name"):
                _AREAS[str(v["name"]).lower()] = str(v["name"])
    return _AREAS


# ---------------------------------------------------------------- the Atlas is open (6 Dec r151)
def acts_rect(game):
    """The strip under the Atlas's WORLD title with its ACT 1 ... ENDGAME tabs: (left, top, right, bottom)."""
    gx, gy, gw, gh = game
    return (gx + int(gw * 0.36), gy + int(gh * 0.05), gx + int(gw * 0.64), gy + int(gh * 0.085))


def title_box(tip, game_h):
    """r152: the found tooltip box, grown up by a tenth of the game's height - the red or unique title band
    above a corrupted or unique map's panel isn't part of the frame found."""
    x0, y0, x1, y1 = tip
    return x0, max(0, y0 - int(game_h * 0.10)), x1, y1


def name_from_flavour(lines):
    """r155: an Atlas node's panel, read -> the map whose flavor line it shows, or None. Windows' reader can't read
    a corrupted or unique map's gold-on-red title, but reads the orange flavor line ("Even the sparse vegetation
    does not linger here long.") - each map has its own. Lines cut at the panel's edge still match: the longest run
    of the same letters must cover most of the flavor line, and clearly beat the next map."""
    import difflib
    import re
    from . import bosses as BS
    text = re.sub(r"[^A-Z ]", "", " ".join(str(x) for x in lines or []).upper())
    text = " ".join(text.split())
    if len(text) < 15:
        return None
    best = []
    for name, e in BS.maps().items():
        fls = e.get("flavour") or []
        for f in (fls if isinstance(fls, list) else [fls]):
            fl = " ".join(re.sub(r"[^A-Z ]", "", str(f).upper()).split())
            if len(fl) < 15:
                continue
            sm = difflib.SequenceMatcher(None, text, fl, autojunk=False)
            m = sm.find_longest_match(0, len(text), 0, len(fl))
            same = sum(b.size for b in sm.get_matching_blocks() if b.size >= 4)   # runs of 4+, never stray letters
            best.append((round(same / len(fl), 2), same, m.size, name))
    best.sort(reverse=True)
    if not best or best[0][2] < 12 or best[0][0] < 0.6:
        return None
    rivals = [b for b in best[1:] if b[3] != best[0][3] and b[0] > best[0][0] - 0.2]
    if rivals and rivals[0][1] >= best[0][1]:
        return None                                       # (two maps match about as well: no guess)
    return best[0][3]


def miss_line(read, band=None):
    """r153: what the reader saw on a panel that named no map - game text only, for the app's log. r154: and what
    the gold-only pass over the title read, when it ran."""
    txt = " | ".join(str(t)[:40] for t, _b in (read or [])[:6])
    out = "Map Boss on the Atlas: no map name in: " + (txt or "nothing read")
    if band is not None:
        out += " // title band: " + (" | ".join(str(t)[:40] for t in band[:3]) or "nothing read")
    return out


def gold_band(img, read):
    """r152: a corrupted map's title is gold on a red band and doesn't read as it is. read = [(text, box)] from
    the panel -> a black-on-white picture of the band above the "Biome:" line, gold pixels only, or None."""
    import numpy as np
    from PIL import Image
    import re
    box = next((b for t, b in read or [] if re.search(r"B[I1LlJ!|]O?M[EF]", str(t).upper())), None)
    if not box:
        return None
    x0, y0, x1, y1 = box
    h = max(8, y1 - y0)
    band = img.crop((0, max(0, y0 - int(h * 5)), img.width, y0))   # r154: room for a tall title
    a = np.asarray(band.convert("RGB")).astype(int)
    if a.size == 0:
        return None
    gold = (a[..., 1] > 120) & (a[..., 0] > 150)
    pic = Image.fromarray(np.where(gold, 0, 255).astype("uint8"))
    return pic.resize((pic.width * 2, pic.height * 2))


def atlas_tabs(lines):
    """The text read in acts_rect -> True when it is the Atlas's act tabs. Only the Atlas shows these there."""
    import re
    t = " ".join(str(x) for x in lines or []).upper()
    return bool(re.search(r"\bACT\s*[1-6]\b|ENDGAME|INTERLUDE", t))
