"""The gear price checker (1.41, Phase 3): turns any copied piece of gear (rings, amulets, belts, armor, weapons,
quivers, foci, charms, flasks ...) into a price-check record, and builds its trade-site searches.

How a piece of gear is searched (the rules agreed in the roadmap doc):
  - Armor pieces (gloves, boots, helmets, body armors, shields, bucklers, foci): searched by item category plus the
    item's TOTAL Armor / Evasion / Energy Shield, worked out as if at 20% quality (or at its own quality if that is
    higher, i.e. exceptional). The mods that feed those totals (+# to maximum Energy Shield, % increased ES ...)
    are left out: they are already counted in the total.
  - Attack weapons: category plus physical / elemental DPS (same idea; the local damage and attack-speed mods that
    feed the DPS are left out).
  - Rings, amulets, belts, quivers, charms, flasks, relics: searched by their exact base type (each base its own
    market: Breach Ring, Mnemonic Ring ...).
  - Several resistances / attributes / life lines add up into one trade-site "pseudo" total (total elemental
    resistance ...) when two or more mods feed it, so items with the same total but a different split also count.
  - Uniques: by name (their mods are fixed; tick one to search on its roll).
  - Uncorrupted items are compared with uncorrupted listings, corrupted with corrupted. Exceptional socket counts
    (2 on gloves / boots / helmets, 3 on body armors) are required in the search.

Priorities, per item (the side panel, same as tablets): ★ = must have (never dropped), ☑ = counts (may be dropped one
or two at a time when too few listings are found), unticked = ignored. Totals start as ★.

3.4.1 owner (compliance): one press, one search - what's ticked. Too few listings: Broaden Search, one search per
click."""
import json
import re
import time

from . import buglog, gamedata
from .config import BASE
from .mods import merge_dups, norm, option_for, read_numbers, search_sid, roll_pct, strip_markup
from .net import call
from .trade import ANY_FLAGS, apply_opts, _cached, flag_filters, _search_cache, listing_rules

ARMOUR_CLASSES = {"body_armour", "helmet", "gloves", "boots", "shield", "buckler", "focus"}
PER_BASE_CLASSES = {"ring", "amulet", "belt", "quiver", "charm", "flask", "relic",
                    "trap", "coin", "claw"}  # 12 Dec 2026: classes with no known trade category: searched by base
ATTACK_WEAPONS = {"bow", "crossbow", "quarterstaff", "spear", "flail", "dagger", "one_hand_axe", "one_hand_mace",
                  "one_hand_sword", "two_hand_axe", "two_hand_mace", "two_hand_sword", "talisman", "claw"}
EXCEPTIONAL_SOCKETS = {"gloves": 2, "boots": 2, "helmet": 2, "body_armour": 3,     # owner: this many sockets
                       "shield": 2, "focus": 2, "wand": 2, "spear": 2,             # (not from a corruption)
                       "staff": 3, "quarterstaff": 3, "crossbow": 3, "bow": 3, "talisman": 3,  # is exceptional
                       "sceptre": 2, "one_hand_mace": 2, "two_hand_mace": 2}
NO_ILVL_CLASSES = {"coin"}                             # A103, Worm 20 Dec: searched at any item level
IMPLICIT_OUT = {"ring", "amulet"}                       # Worm, 21 Dec: their implicit stays out of the first search
RARE_ANY_BASE = {"belt"}                                # Worm, 20 Dec: rare ones search any base of their class
NOT_GEAR = {"tablet", "waystone", "jewel"}             # priced by the tablet / jewel checker (or not at all)

DEFENCES = {        # trade-site filter -> (item property, name, the stat wordings that feed it)
    "ar": ("armour", "Armour", ("# to Armour", "#% increased Armour", "#% increased Armour and Energy Shield",
                                "#% increased Armour and Evasion", "#% increased Armour, Evasion and Energy Shield")),
    "ev": ("evasion", "Evasion Rating", ("# to Evasion Rating", "#% increased Evasion Rating", "#% increased Armour and Evasion",
                                         "#% increased Evasion and Energy Shield",
                                         "#% increased Armour, Evasion and Energy Shield")),
    "es": ("energy_shield", "Energy Shield", ("# to maximum Energy Shield", "#% increased Energy Shield",
                                              "#% increased Armour and Energy Shield", "#% increased Evasion and Energy Shield",
                                              "#% increased Armour, Evasion and Energy Shield")),
}
WEAPON_FEEDERS = ("Adds # to # Physical Damage", "#% increased Physical Damage", "Adds # to # Fire Damage",
                  "Adds # to # Cold Damage", "Adds # to # Lightning Damage", "#% increased Attack Speed")
KIND_NAMES = {"prefix": "Prefix", "suffix": "Suffix", "implicit": "Implicit", "rune": "Rune", "enchant": "Enchant",
              "explicit": "Explicit", "unique": "Explicit"}   # 2.74.1: "{ Unique Modifier }" - a unique's explicit mods
AFFIX_KINDS = ("Prefix", "Suffix", "Explicit")
SKILL = re.compile(r"^Grants Skill:\s*(?:Level\s+\d+\s+)?(.+?)\s*$", re.I)


_LOOSE = {"n": -1, "map": {}}


def _loosen(k):
    return re.sub(r"\s+", " ", re.sub(r"\+|\bto\b|\bincreased\b", " ", k)).strip()


def _loose_id(k):
    """A trade id whose wording matches once "+", "to" and "increased" are left out - only when exactly one does."""
    from .trade import TEXT2SID
    if _LOOSE["n"] != len(TEXT2SID):
        m = {}
        for key, sid in TEXT2SID.items():
            m.setdefault(_loosen(key), set()).add(sid)
        _LOOSE.update(n=len(TEXT2SID), map=m)
    hits = _LOOSE["map"].get(_loosen(k)) or set()
    return next(iter(hits)) if len(hits) == 1 else None


# Owner, 13 Dec 2026: the 1.0 trade site lists a mod by the item kind it's on, "Forgemark (Weapons)" for the copy's
# "Forgemark". Item kind from gamedata.classes() -> the word the trade site adds.
KIND_QUALIFIER = {"weapon": "Weapons", "jewellery": "Jewellery", "armour": "Armour"}   # game text


ANY_KIND = ("explicit", "fractured", "desecrated", "crafted")      # the kinds of id an item's prefix or suffix can have


def live_ids(text, kind=None):
    """2.79.0: a mod the game data doesn't know -> its id on the trade site's own stat list (the daily download),
    trying the wording as it is, then with the item kind the trade site adds, then a granted skill without its
    level. -> [id] or []."""
    from .trade import TEXT2SID
    from .mods import norm
    if not TEXT2SID:
        return []
    tries = [text]
    if kind in KIND_QUALIFIER:
        tries.append(text + " " + "()"[0] + KIND_QUALIFIER[kind] + "()"[1])   # the trade site's wording, not UI text
    sk = SKILL.match(strip_markup(text))
    names = []
    if sk:
        n = sk.group(1)
        names = [n] + ([n[7:]] if n.lower().startswith("summon ") else [])     # 2.79.1: trade says "Rhoa Mount"
        for n in names:
            tries += [f"Grants Skill: Level # {n}", f"Grants Skill: {n}"]
    for t in tries:
        k = norm(t)
        if k in TEXT2SID:
            return [TEXT2SID[k]]
    hit = _loose_id(norm(text))                       # 2.103.2 (feedback: "Monsters have +21% Critical Damage Bonus"
    if hit:                                          # wasn't found): the wording without "+" / "to" / "increased"
        return [hit]
    for n in names:                                  # 2.79.1: any granted-skill wording ending in the skill's name
        tail = norm(n)
        for k, v in TEXT2SID.items():
            if k.startswith("grants skill") and (k.endswith(" " + tail) or k.endswith(":" + tail)):
                return [v]
    return []


def site_id(text, kind):
    """The id the trade site's own list has for exactly this wording and this kind of mod, or None."""
    from .mods import norm
    from .trade import SITE_IDS
    k = norm(text)
    tries = [k, k.replace("+#", "#")] + (["-" + k] if text.lstrip().startswith("-") else [])
    return next((SITE_IDS[x][kind] for x in tries if kind in SITE_IDS.get(x, ())), None)


def own_first(m):
    """r238: the site's own wording for this kind of mod comes first, on m: "+#% of Armour also applies to Lightning
    Damage" had only a rune's id."""
    ids = m["ids"]
    flags = [f for f in ("crafted", "desecrated", "fractured") if f in (m.get("flags") or ())]
    for grp in (["explicit"] + flags if m["kind"] in AFFIX_KINDS else [m["group"]]):
        own = site_id(m["text"], grp)
        if own and own.split("|")[0] not in [i.split("|")[0] for i in ids]:
            ids = [own] + [i for i in ids if i.split(".")[0] in ANY_KIND] if grp == "explicit" or not ids else ids + [own]
            m.update(sid=ids[0], ids=ids)


# The site lists these as "reduced" or "less", so 20% reduced is 20 there, not -20: Exiled Exchange 2's stat list, the
# game data's own source, marks them inverted. Flask and Charm Charges used, Chill, Ignite and Shock on you, less Damage.
REDUCED = {"stat_644456512", "stat_1570770415", "stat_1478653032", "stat_1269971728", "stat_3801067695", "stat_1274947822"}


def site_choice(m, opt):
    """r238, on m: "+3 to Level of all Tornado Shot Skills" is one choice of a stat and has a number too, so the choice
    goes in the id. A wording the site lists with "-#" has no minus in its number there."""
    from .trade import SIDTEXT
    ids = list(m["ids"])
    for n, i in enumerate(ids):
        own = site_id(m["text"], i.split(".")[0])
        if own and "|" not in i and own.split("|")[0] == i and own != search_sid({"option": opt, "sid": i}):
            ids[n] = own
    if not ids:
        return
    m.update(sid=ids[0], ids=ids)
    v, lo, hi = m["value"], m["lo"], m["hi"]
    if m.get("as_site") or v is None:
        return
    if v < 0 and SIDTEXT.get(ids[0], "").startswith("-#") or ids[0].split(".")[-1] in REDUCED:
        m.update(as_site=True, value=-v, lo=None if hi is None else -hi, hi=None if lo is None else -lo)


def on_site(m):
    """Does the trade site's own list have this mod? True while the list isn't loaded."""
    from .trade import SIDTEXT
    ids = list(m.get("ids") or ([m["sid"]] if m.get("sid") else []))
    opt = m.get("option")
    return not SIDTEXT or any(i in SIDTEXT or (opt is not None and f"{i}|{opt}" in SIDTEXT) for i in ids)


def relink(item):
    """2.79.0: mods left without a trade id when the item was read (the trade list wasn't downloaded yet) -> try
    again. -> how many were found."""
    n = 0
    for m in item.get("mods") or []:                       # r238: read before the list was there: the site's own ids
        if m.get("kind") != "Total" and not m.get("skill") and not m.get("joined") and "group" in m:
            m["ids"] = m.get("ids") or []
            own_first(m)
            site_choice(m, m.get("option"))
        if m.get("sid") or m.get("kind") == "Total":
            continue
        ids = live_ids(m["text"])
        if ids:
            m.update(sid=ids[0], ids=ids, note=None if not m.get("covered") else m.get("note"))
            opt = option_for(ids[0], m["text"])
            if opt is not None:
                m.update(option=opt, novalue=True)
                if item.get("rarity") == "Unique" and (m.get("covered") or "").startswith("uniques are searched"):
                    m.update(covered=None, auto="high", note="which one it has decides the price - searched")
            n += 1
    join_lines(item.get("mods") or [])
    return n
_PAIR = re.compile(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)")
# 2.72.0: mods that buyers hardly pay for on a rare - searching on them only hides the comparable listings. Left out
# by default (✕ Ignore; tick one to search on it anyway). Our own list, from how the trade site's rare listings price.
FILLER = {"#% increased Light Radius", "# to # Physical Thorns damage", "# to # Fire Thorns damage",
          "# to # Cold Thorns damage", "#% increased Thorns damage", "# to Stun Threshold", "#% increased Stun Threshold",
          "#% increased Stun Recovery", "#% increased Stun Duration", "#% increased Attribute Requirements",
          "#% increased Knockback Distance", "Recover #% of maximum Life on Kill", "Recover #% of maximum Mana on Kill"}
LOW_TIER = 6                 # 2.72.0: an affix of tier 6 or lower (T6, T7 ...) rarely adds to a rare's price
GOOD_ROLL = 0.75             # 2.72.0: a unique's mod rolled in the top quarter of its range is searched on


USES = re.compile(r"^(\d+)\s+uses?\s+remaining$", re.I)
ADDS = re.compile(r"^Adds .+ to a Map$", re.I)


def _tablet_uses(mods):
    """3.0.4 (feedback: "Adds Ritual Altars to a Map" and "5 uses remaining" said "not on the trade site"): a tablet's
    two implicit lines are ONE stat on the trade site - "Adds Ritual Altars to a Map # use remaining", its value the
    uses left. The two lines become one mod with that id."""
    i = 0
    while i < len(mods) - 1:
        a, b = mods[i], mods[i + 1]
        ua = USES.match(strip_markup(b["text"]).strip())
        if a["kind"] == "Implicit" and b["kind"] == "Implicit" and ADDS.match(strip_markup(a["text"]).strip()) and ua:
            n = int(ua.group(1))
            ids = live_ids(f"{strip_markup(a['text']).strip()} {n} use remaining")
            a.update(text=f"{a['text']}\n{b['text']}", shown=f"{a['shown']}, {b['shown']}", value=float(n),
                     lo=None, hi=None, novalue=False, roll=None, at_least=True)
            if ids:
                a.update(sid=ids[0], ids=ids, note=a.get("covered"))
            del mods[i + 1]
        i += 1


# 3.0.4 (owner): uniques priced by the exact value of one mod - searched with Min and Max both at that value
# (10% -> 10 to 10). Unique name -> the mod's wording with # for the number (lower case).
EXACT_ROLLS = {
    "freedom of faith": ("favours at ritual altars in area costs #% increased tribute",),
}


def _exact_rolls(name, mods):
    keys = EXACT_ROLLS.get((name or "").lower())
    if not keys:
        return
    from .mods import norm
    for m in mods:
        if m.get("value") is not None and m.get("sid") and norm(m["text"]) in keys:
            v = m["value"]
            m.update(exact=True, auto="high", covered=None,
                     note=f"priced by its exact value: searched at {v:g} to {v:g}")


def is_gear(g):
    """A gamedata.read_item() result that the gear checker handles."""
    if not (g and g.get("class") and g.get("base")):
        return False
    if g["class"] in NOT_GEAR:                 # unique tablets / jewels / waystones: priced by name here (1.42)
        return g.get("rarity") == "Unique"
    return g.get("rarity") in ("Normal", "Magic", "Rare", "Unique")


def _q20(value, quality):
    """A defense / damage value as it would be at 20% quality (or at the item's own quality if that is higher)."""
    q = quality or 0
    return value / (1 + q / 100) * (1 + max(20, q) / 100)


def _weapon_props(text):
    """-> (physical average, elemental average, attacks per second) from a copied weapon."""
    phys = ele = aps = 0.0
    for l in (text or "").replace("\r", "").split("\n"):
        l = l.strip()
        if l.startswith("Physical Damage:"):
            phys = sum((float(a) + float(b)) / 2 for a, b in _PAIR.findall(l.split(":", 1)[1]))
        elif l.startswith(("Elemental Damage:", "Fire Damage:", "Cold Damage:", "Lightning Damage:")):
            ele += sum((float(a) + float(b)) / 2 for a, b in _PAIR.findall(l.split(":", 1)[1]))
        elif l.startswith("Attacks per Second:"):
            m = re.search(r"(\d+(?:\.\d+)?)", l.split(":", 1)[1])
            aps = float(m.group(1)) if m else 0.0
    return phys, ele, aps


def _total(text, shown, value, sid, why):
    return {"text": text, "shown": shown, "kind": "Total", "tier": None, "mid": f"total:{sid}", "flags": set(),
            "value": float(round(value)), "lo": None, "hi": None, "roll": None, "sid": sid, "ids": [sid],
            "group": "total", "guess": None, "note": why, "key": None, "novalue": False, "covered": None}


SOURCES_ONLY = ("fractured", "desecrated")
HYBRID_RES = re.compile(r"^#% to (Fire|Cold|Lightning|Chaos) and (Fire|Cold|Lightning|Chaos) Resistances$")


def only_source(rec, m):
    """2.93.0: "fractured" / "desecrated" when this mod is ticked to be searched only as that (the small box beside
    it on the card), else None."""
    src = next((s for s in SOURCES_ONLY if s in (m.get("flags") or ())), None)
    if src and (rec.get("only") or {}).get(norm(m.get("text") or "")):
        return src
    return None


def hybrid_split(mods, totals):
    """2.93.0 (feedback): a hybrid resistance ("+17% to Lightning and Chaos Resistances") -> a pseudo total per
    resistance it has (total Lightning, total Chaos), each adding up every mod that feeds it. Chaos isn't in the
    total Elemental Resistance, so its total is searched (☑); an elemental one is offered unticked (the elemental
    total already counts it). -> the new totals."""
    rules = {r["pseudo"]: r for r in gamedata.load().get("pseudo_rules", [])}
    have = {t["sid"] for t in totals}
    out = []
    for h in mods:
        mt = HYBRID_RES.match(h.get("ref") or "")
        if not mt or h["value"] is None or h["kind"] not in AFFIX_KINDS + ("Implicit",):
            continue
        for el in mt.groups():
            rule = rules.get(f"#% total to {el} Resistance")
            pid = _pseudo_id(rule["pseudo"]) if rule else None
            if not pid or pid in have:
                continue
            weights = {s["ref"]: s.get("x", 1) for s in rule["stats"]}
            feeding = [m for m in mods if m.get("ref") in weights and m["value"] is not None
                       and m["kind"] in AFFIX_KINDS + ("Implicit",)]
            tot = sum(m["value"] * weights[m["ref"]] for m in feeding)
            t = _total(rule["pseudo"], rule["pseudo"].replace("#", f"{tot:g}", 1), tot, pid,
                       f"{el} part of a hybrid resistance" + (f" + {len(feeding) - 1} more" if len(feeding) > 1 else ""))
            t["group"] = "pseudo"
            if el != "Chaos":
                t["auto"] = "ignore"
                t["note"] += " - counted in the total Elemental Resistance. Tick it to search on it too."
            else:
                t["auto"] = "normal"
            out.append(t)
            have.add(pid)
    return out


def _pseudo_id(ref):
    for st in gamedata.load()["stats"]:
        if st["ref"] == ref and st["trade"].get("pseudo"):
            return st["trade"]["pseudo"][0]
    return None


def join_lines(mods):
    """r237: a mod written over two or more lines, Redemption's Explosive Rhythm, is one entry on the trade site, and
    no line alone is on its list. The first line carries the id, the others are part of it."""
    from .trade import SIDTEXT
    if not SIDTEXT:
        return
    i = 0
    while i < len(mods):
        m, n = mods[i], 0
        if not any(search_sid(m, x) in SIDTEXT or x in SIDTEXT for x in m.get("ids") or ()) and not m.get("skill"):
            for n in range(min(5, len(mods) - i), 1, -1):
                run = mods[i:i + n]
                if len({x["kind"] for x in run}) > 1:
                    continue
                own = site_id(" ".join(x["text"] for x in run), m["group"])
                if own:
                    one = SIDTEXT.get(own, "").count("#") == 1        # several numbers: which one the site compares
                    m.update(sid=own, ids=[own], novalue=not one, value=m["value"] if one else None,   # isn't known
                             note=None, option=None)
                    for x in run[1:]:
                        x.update(joined=True, sid=own, ids=[own], value=None, novalue=True, option=None, auto=None,
                                 covered="part of the line above", note="part of the line above")
                    break
            else:
                n = 0
        i += n or 1


_ANY_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def name_twins(mods):
    """Two mods with the same words, a Rarity prefix and suffix: the second is numbered, so a tick or a Min on one
    never lands on the other (trade.ov_key)."""
    seen = {}
    for m in mods:
        if m["kind"] in AFFIX_KINDS:
            k = norm(m["text"])
            seen[k] = seen.get(k, 0) + 1
            if seen[k] > 1:
                m["twin"] = seen[k]


def _total_words(words, cols, value):
    """The words of two or more mods of one stat -> their total's: the rolls added up, "per 100 maximum Mana" kept, and
    a reduced one taken off an increased one."""
    base = words[0]
    if len({"reduced" in w for w in words}) > 1:
        base = next(w for w in words if ("reduced" in w) == (value < 0))
        sums = [abs(value)] + [c for c in cols[words.index(base)][1:]]
    else:
        sums = [sum(c) for c in zip(*cols)]
    left = iter(sums)

    def put(m):
        n = next(left)
        return m[0] if re.search(r"\b(?:per|every|last|for|within)\s+$", base[:m.start()]) else f"{round(n, 2):g}"
    out = _ANY_NUM.sub(put, base)
    if not re.match(r"[+-]?\d", out):
        return f"Total: {out}"
    return re.sub(r"(\d%?)\s+", r"\1 total ", out, count=1)


def same_stat_totals(mods):
    """r237 owner: every mod keeps its own row, and what two add up to stands only in the pseudo rows.
    The trade site adds up every mod of a stat, whatever its kind: on 24 Dec 2026 a search for Rarity 28 or more
    found rings with a normal 18 and a crafted 16. So the total is what's searched, on the stat's normal id."""
    groups, out = {}, []
    for m in mods:
        ids = [i for i in m.get("ids") or () if str(i).startswith("explicit.")]
        if (ids and m["kind"] in AFFIX_KINDS and m["value"] is not None and m.get("option") is None
                and not m.get("skill") and not m["covered"]):
            groups.setdefault(ids[0], []).append(m)
    for sid, ms in groups.items():
        if len({m["mid"] for m in ms}) < 2:
            continue                                       # (one mod, or the two lines of a hybrid)
        words = [str(m["shown"]) for m in ms]
        cols = [[float(x) for x in _ANY_NUM.findall(w)] for w in words]
        if len({len(c) for c in cols}) > 1 or not cols[0]:
            continue
        nums = " + ".join(f"{m['value']:g}" for m in ms).replace("+ -", "- ")
        shown = _total_words(words, cols, sum(m["value"] for m in ms))
        text = re.sub(r"\s+", " ", _ANY_NUM.sub("#", shown))
        t = _total(text, f"{shown}  ({nums})", 0, sid,
                   f"{nums}: the trade site counts these {len(ms)} mods as one")
        t.update(value=round(sum(m["value"] for m in ms), 2), group="pseudo", same_stat=True,
                 ids=[i for i in ms[0]["ids"] if str(i).startswith("explicit.")])
        if all(m["lo"] is not None and m["hi"] is not None for m in ms):
            t.update(lo=sum(m["lo"] for m in ms), hi=sum(m["hi"] for m in ms))
            t["roll"] = roll_pct(t)
        if all(m.get("auto") == "ignore" for m in ms):     # both low tier: neither is worth searching
            t["auto"] = "ignore"
        for m in ms:
            m["covered"] = f"counted in the total, {nums}"
        out.append(t)
    return out


# 2.114.0 (feedback: the 5 types of wombgifts do exist on the trade site): currency-like items that the
# bulk exchange doesn't trade but the trade site lists as items - searched by their type alone, like the site's own
# search for one ({"type": "Ornate Wombgift"}).
TYPE_ONLY_CLASSES = ("Wombgifts",)


def type_only_item(g):
    """A read_item() result of a TYPE_ONLY_CLASSES item -> a price-check item searched by its type, or None.
    2.121.0 (items pass): also any kind of item the app doesn't know at all (a new item class) whose name is on the
    trade site's own item list - searched by its type rather than "can't be price checked"."""
    if not g or not g.get("name"):
        return None
    known_type = (not g.get("class") and g.get("rarity") in ("Currency", "Normal")
                  and g["name"] in gamedata.TRADE_ITEMS["bases"])
    if not known_type and (g.get("rarity") != "Currency" or g.get("class_text") not in TYPE_ONLY_CLASSES):
        return None
    search = {"category": None, "type": g["name"], "name": None, "rarity": None, "corrupted": False,
              "sockets_min": None}
    return {"class": g["class_text"], "gear": True, "gclass": None, "rarity": "Currency", "name": g["name"],
            "base": g["name"], "mods": [], "uses": None, "corrupted": False, "quality": 0, "sockets": 0,
            "ilvl": g.get("ilvl"), "group_id": None, "search": search,
            "notes": ["searched by its type on the trade site" + (" (a kind of item the app doesn't know yet)"
                                                                  if known_type else "")]}


GEM_CLASSES = ("Skill Gems", "Support Gems", "Spirit Gems", "Meta Gems")


def gem_type(name):
    """A gem's name as the trade site spells it ("Fragments Of The Past" read off a book -> "Fragments of the Past"),
    from its own item list when it's loaded; else as given."""
    n = (name or "").strip()
    bases = gamedata.TRADE_ITEMS.get("bases") or set()
    if n in bases or not bases:
        return n
    low = n.casefold()
    return next((b for b in bases if b.casefold() == low), n)


def gem_search(name, level=None, sockets=None, quality=0, corrupted=False):
    """2.130.0: the trade search plan for a gem - its name, at least its level, its sockets (the 2 a gem comes with:
    exactly 2; more: at least that many), its quality (none: no quality; some: at least that much)."""
    return {"category": None, "type": gem_type(name), "name": None, "rarity": None, "corrupted": bool(corrupted),
            "sockets_min": None, "gem": {"level": level, "sockets": sockets, "quality": quality or 0}}


def gem_item(g, text):
    """2.130.0 (feedback: the price checker could not price skill or spirit gems): a copied skill,
    support or spirit gem -> a price-check item searched as the trade site's gem filters do (level, sockets,
    quality, corrupted), or None."""
    if not g or g.get("rarity") != "Gem" or g.get("class_text") not in GEM_CLASSES or not g.get("name"):
        return None
    from .wealth import parse_currency_item
    if parse_currency_item(text):                            # (a lineage gem: poe.ninja's exchange prices it)
        return None
    lv = re.search(r"^Level:\s*(\d+)", text or "", re.M)
    sk = re.search(r"^Sockets:\s*(.+)$", text or "", re.M)
    level = int(lv.group(1)) if lv else None
    sockets = len(sk.group(1).split()) if sk else 0
    q = int(g.get("quality") or 0)
    s = gem_search(g["name"], level, sockets, q, g.get("corrupted"))
    bits = [f"level {level}+" if level else None,
            f"{sockets} socket{'s' if sockets != 1 else ''}" if sockets <= 2 else f"{sockets}+ sockets",
            f"{q}%+ quality" if q else "no quality", "corrupted" if g.get("corrupted") else "not corrupted"]
    return {"class": g["class_text"], "gear": True, "gclass": None, "rarity": "Gem", "name": g["name"],
            "base": g["name"], "mods": [], "uses": None, "corrupted": bool(g.get("corrupted")), "quality": q,
            "sockets": sockets, "ilvl": None, "group_id": None, "search": s,
            "notes": ["searched as a gem: " + ", ".join(b for b in bits if b)]}


def parse_gear(text):
    """A copied piece of gear -> a price-check item (same shape as a tablet / jewel item, plus "gear": True and the
    search plan), or None if it isn't gear. Its flags (owner decision A: searched with the same flags) ride along."""
    it = _parse_gear(text)
    if it is not None:
        it["flags"] = sorted(gamedata.copy_flags(text))
    return it


_NUM = r"(-?\d+(?:\.\d+)?)"
_RANGE_TXT = re.compile(r"\(-?\d+(?:\.\d+)?-+-?\d+(?:\.\d+)?\)")


def template_value(ref, text):
    """The mod's own number(s) by its wording: only where the stat's wording has a #. None when the wording has a
    number of its own fewer times than the text (nothing to tell apart) or doesn't fit. "Non-Channelling Spells deal
    6% increased Damage per 100 maximum Mana" with "... #% ... per 100 ..." -> 6, not the average of 6 and 100."""
    ref = str(ref or "")
    if "#" not in ref:
        return None
    t = _RANGE_TXT.sub("", text or "").replace("+", "").strip()
    if len(re.findall(r"\d+(?:\.\d+)?", t)) <= ref.count("#"):
        return None
    pat = re.escape(ref.replace("+", "").strip()).replace(r"\#", _NUM)
    m = re.fullmatch(pat, t, flags=re.I)
    if not m:
        return None
    vals = [float(x) for x in m.groups()]
    return sum(vals) / len(vals)


def _parse_gear(text):
    g = gamedata.read_item(text)
    gi = gem_item(g, text)                                   # 2.130.0: skill / support / spirit gems
    if gi:
        return gi
    t = type_only_item(g)
    if t:
        return t
    if not is_gear(g):
        return None
    cls = g["class"]
    cinfo = gamedata.classes().get(cls, {})
    unique = g["rarity"] == "Unique"
    mods, refs_of = [], []
    prev_key, mid = None, -1
    for gm in g["mods"]:
        kind = KIND_NAMES.get(gm["kind"], gm["kind"].title())
        key = (gm["kind"], gm.get("affix"), gm.get("tier"))
        if gm.get("affix") is None or key != prev_key:      # lines of one hybrid mod share one header
            mid += 1
        prev_key = key
        clean = re.sub(r"\s*\((implicit|rune|enchant|crafted|desecrated|fractured)\)\s*$", "", gm["text"], flags=re.I)
        clean = re.sub(r"\s+[—-]\s+Unscalable Value.*$", "", clean)
        clean = gamedata._WRANGE.sub("", clean)            # 2.74.1: "Legacy of Gold (Amethyst-Topaz)"
        v, lo, hi = read_numbers(strip_markup(clean))
        stat, neg = gamedata.stat_for(gm["text"])
        if stat and v is not None:                           # r139 owner (Rathpith Globe): "per 100 maximum Mana" -
            tv = template_value(stat.get("ref"), strip_markup(clean))   # the 100 is wording, not the roll
            if tv is not None:
                v = tv
        if neg and v is not None:
            v = -v
            if lo is not None and hi is not None:
                lo, hi = -hi, -lo
        ids = []
        if stat:
            tr = stat["trade"]
            grp = "explicit" if kind in AFFIX_KINDS else gm["kind"]
            ids = list(tr.get(grp) or tr.get("explicit") or next(iter(tr.values()), []))
            if kind == "Enchant" and not tr.get("enchant"):  # 2.98.2: a corruption enchantment - the trade site's
                ids = ["enchant." + i.split(".", 1)[1] for i in ids if "." in i] or ids  # own id (same number)
            if gm.get("source") and kind in AFFIX_KINDS:     # a fractured / desecrated / crafted mod: listed either way
                ids += [i for i in tr.get(gm["source"], []) if i not in ids]
        m = {"text": clean, "shown": re.sub(r"\(-?\d+(?:\.\d+)?-+\d+(?:\.\d+)?\)", "", strip_markup(clean)),
             "kind": kind, "tier": str(gm["tier"]) if gm.get("tier") else None, "mid": mid,
             "flags": {gm["source"]} if gm.get("source") else set(), "value": v, "lo": lo, "hi": hi,
             "sid": ids[0] if ids else None, "ids": ids, "group": "explicit" if kind in AFFIX_KINDS else gm["kind"],
             "guess": None, "note": None, "key": None, "novalue": v is None, "covered": None,
             "ref": stat["ref"] if stat else None}
        if gm.get("header"):                                 # "{ Mutated Prefix Modifier }": the extra word, kept
            m["header"] = list(gm["header"])
        m["roll"] = roll_pct(m)
        if v is not None and neg and m["roll"] is not None:
            m["roll"] = 1 - m["roll"]
        own_first(m)
        ids = m["ids"]
        if not ids:                                          # 2.79.0: the game data doesn't know it - the trade site's
            ids = live_ids(clean, cinfo.get("kind"))          # own list (downloaded daily) might (Mageblood, new skills)
            if ids:
                m.update(sid=ids[0], ids=ids)
        skill = SKILL.match(strip_markup(clean))
        if skill:                                            # 2.79.0: "Grants Skill: Level 20 Summon Rhoa Mount" - which
            m.update(auto="high", novalue=True, skill=skill.group(1).strip())   # skill decides the price; no level filter
            if not m["sid"]:
                m["note"] = "its skill isn't on the trade site's list yet"
        opt = option_for(ids[0], clean) if ids else None     # 2.74.1: a stat with a choice (Legacy of Gold ...)
        site_choice(m, opt)
        if opt is not None:
            m.update(option=opt, novalue=True)
        if not stat and not m["sid"]:
            m["note"] = m["note"] or "not found in the library or on the trade site's stat list"
        if kind == "Enchant" and unique and m.get("option") is not None:
            # 2.138.4 (feedback: Megalomaniac jewels can carry any of the game's nodes in any combination, so they
            # must be searchable): which passive it allocates sets the price - each one searched
            m["auto"] = "high"
            m["note"] = "which passive it allocates decides the price - searched"
        elif kind == "Enchant" and g.get("corrupted") and m["sid"]:    # 2.98.2 (feedback): a corrupted item's
            m["auto"] = "high"                                       # enchantment is what the corruption gave it -
            m["note"] = "corruption enchantment - searched"          # listings must have it too
        elif kind not in AFFIX_KINDS:
            m["covered"] = {"Implicit": "implicit: comes with the base", "Rune": "socketed rune: can be swapped",
                            "Enchant": "enchant"}.get(kind, kind.lower())
        if kind == "Enchant" and m.get("auto") == "high":
            pass                                             # (2.98.2: the corruption enchantment, searched above)
        elif unique and not m["covered"] and m.get("option") is not None:    # 2.74.1: which one it has sets the price
            m["auto"] = "high"
            m["note"] = "which one it has decides the price - searched"
        elif unique and not m["covered"]:                    # 2.72.0: uniques by roll
            r = m["roll"]
            both = m["lo"] is not None and m["hi"] is not None and m["lo"] < 0 < m["hi"]
            # A109: a range from minus to plus, -13 to 13% Skill Effect Duration, has no better end, so it isn't
            # searched as well rolled; it only hid every Palm of the Dreamer listing
            if r is not None and r >= GOOD_ROLL and m["sid"] and kind in AFFIX_KINDS and not both:
                m["note"] = f"well rolled ({r:.0%} of its range): searched at least this high"
            else:
                m["covered"] = ("uniques are searched by name" + (f" - this roll is {r:.0%} of its range" if r is not None
                                                                   else "") + " - tick it to search on its roll too")
        elif kind in AFFIX_KINDS and stat and g["rarity"] in ("Magic", "Rare"):     # 2.72.0: what buyers pay for
            if "modifier magnitudes" in stat["ref"].lower():
                # 2.120.1 (feedback): "#% increased Explicit Resistance Modifier magnitudes" (a crafted line) - what
                # it adds is already in the mods' own numbers, which are searched; asking for it too only hid listings
                m["auto"] = "ignore"
                m["note"] = "its effect is already in the other mods' numbers - not searched - tick it to search on it"
            elif stat["ref"] in FILLER:
                m["auto"] = "ignore"
                m["note"] = "rarely adds to a rare's price - not searched - tick it to search on it"
            else:
                if str(gm.get("tier") or "").isdigit() and int(gm["tier"]) >= LOW_TIER:
                    m["auto"] = "ignore"
                    m["note"] = (f"low tier (T{gm['tier']}) - rarely adds to the price, not searched - tick it to "
                                 "search on it")
                    m["low_tier"] = True
                from .gearbook import gear_key            # owner (Rate Mods, By roll): the letter of its roll's
                m["roll_key"] = gear_key(cls, clean)        # group (weighed once the totals are known)
        mods.append(m)
        refs_of.append(stat["ref"] if stat else None)
    join_lines(mods)
    name_twins(mods)
    _tablet_uses(mods)
    if unique:
        _exact_rolls(g["name"], mods)

    # 2.98.4 (feedback: a Mageblood could not be price checked accurately): what a Mageblood's price hangs on -
    # its Legacies (which ones, how many of each: searched as Min N), its charm slots, and - with a duplicate - the
    # "increased effect per duplicate" roll (at least its value)
    notes = []
    picks = [m for m in mods if m.get("option") is not None]
    if unique and picks:
        from collections import Counter
        n = Counter((m["sid"], m["option"]) for m in picks)
        dup = any(v > 1 for v in n.values())
        for m in mods:
            low = m["text"].lower()
            if "per duplicate" in low and m["sid"]:
                if dup:
                    m.update(auto="high", covered=None, novalue=False,
                             note="your Legacies have a duplicate: this roll counts - searched at least this high")
                else:
                    m["note"] = "no duplicate Legacy: this roll doesn't count - tick it to search on it anyway"
            elif m["kind"] == "Implicit" and "charm slot" in low and m["sid"] and m.get("value"):
                m.update(auto="high", covered=None,
                         note=f"{int(m['value'])} charm slots - searched at least that")
        name = {(x["sid"], x["option"]): x["shown"] for x in picks}
        legs = ", ".join(name[k] + (f" ×{v}" if v > 1 else "") for k, v in n.items())
        if legs and all(str(x["shown"]).startswith("Allocates ") for x in picks):
            notes.append("Allocates: " + legs.replace("Allocates ", ""))     # 2.138.4: a Megalomaniac's passives
        elif legs:
            notes.append("Legacies: " + legs)

    totals = []
    q = g.get("quality") or 0
    if cls in ARMOUR_CLASSES:                          # 3.4.1 owner: unique armour gets its defence totals too
        for key, (prop, name, feeders) in DEFENCES.items():
            val = g["props"].get(prop)
            if not val:
                continue
            at = _q20(val, q)
            qtxt = f"at {max(20, q)}% quality" + ("" if q == max(20, q) else f" (yours is {q}%)")
            totals.append(_total(f"Total {name}", f"{name}: {round(at)}  ({qtxt})", at, f"equip:{key}",
                                 f"total {name} {qtxt}: the mods that add {name} are counted in it"))
            if unique:                                 # (a unique: its box starts unticked - searched by its name)
                totals[-1]["auto"] = "ignore"
                continue
            for m in mods:
                if m.get("ref") in feeders and m["kind"] in AFFIX_KINDS:
                    m["covered"] = f"counted in the total {name}"
    if cls in ATTACK_WEAPONS and not unique:
        phys, ele, aps = _weapon_props(text)
        if aps:
            if phys:
                p = _q20(phys, q) * aps
                totals.append(_total("Physical DPS", f"Physical DPS: {p:.0f}  (at {max(20, q)}% quality)", p, "equip:pdps",
                                     "physical damage per second at 20% quality: the local damage and attack speed mods are counted in it"))
            if ele:
                e = ele * aps
                totals.append(_total("Elemental DPS", f"Elemental DPS: {e:.0f}", e, "equip:edps",
                                     "elemental damage per second: the local added elemental damage mods are counted in it"))
            if phys or ele:
                # 3.3.0 owner: every weapon line is searchable - total DPS, crit, attacks per second (unticked:
                # Physical / Elemental DPS stay what's searched first)
                d = _q20(phys, q) * aps + ele * aps
                extra = [_total("DPS", f"DPS: {d:.1f}  (at {max(20, q)}% quality)", d, "equip:dps",
                                "damage per second, physical and elemental together")]
                cm = re.search(r"^Critical Hit Chance:\s*(\d+(?:\.\d+)?)%", text or "", re.M)
                if cm:
                    extra.append(_total("Critical Hit Chance", f"Critical Hit Chance: {cm.group(1)}%", 0, "equip:crit",
                                        "the weapon's critical hit chance"))
                    extra[-1]["value"] = float(cm.group(1))
                extra.append(_total("Attacks per Second", f"Attacks per Second: {aps:g}", 0, "equip:aps",
                                    "the weapon's attacks per second"))
                extra[-1]["value"] = float(aps)
                extra[0]["value"] = round(d, 1)
                for t in extra:
                    t["auto"] = "ignore"
                totals += extra
                for m in mods:
                    if m.get("ref") in WEAPON_FEEDERS and m["kind"] in AFFIX_KINDS:
                        m["covered"] = "counted in the weapon's DPS"
    if not unique:                                         # pseudo totals: two or more mods feeding one total
        for rule in gamedata.load().get("pseudo_rules", []):
            if not rule.get("on"):
                continue
            weights = {s["ref"]: s.get("x", 1) for s in rule["stats"]}
            feeding = [m for m in mods if m.get("ref") in weights and m["value"] is not None and not m["covered"]
                       and m["kind"] in AFFIX_KINDS + (() if cls in IMPLICIT_OUT else ("Implicit",))]
            pid = _pseudo_id(rule["pseudo"])
            # 3.3.0 owner: resistances sell by their total, not their element - one elemental resistance mod is
            # searched as the total too (other totals still need two mods)
            least = 1 if "total Elemental Resistance" in rule["pseudo"] else 2
            if len(feeding) < least or not pid or not any(m["kind"] in AFFIX_KINDS for m in feeding):
                continue                                   # (an implicit alone comes with the base: no total)
            tot = sum(m["value"] * weights[m["ref"]] for m in feeding)
            name = re.sub(r"\s+", " ", re.sub(r"\+?#%?", "", rule["pseudo"])).strip()      # "total Elemental Resistance"
            t = _total(rule["pseudo"].replace("+#", "#"), rule["pseudo"].replace("#", f"{tot:g}", 1), tot, pid,
                       f"{len(feeding)} mods add up to this {name}" if len(feeding) > 1 else
                       f"searched as the {name}: the element doesn't set the price")
            t["group"] = "pseudo"
            totals.append(t)
            for m in feeding:
                m["covered"] = f"counted in the {name}"
        totals += hybrid_split(mods, totals)
        totals += same_stat_totals(mods)
    from .ratemods import apply_roll
    for m in mods:
        apply_roll(m)                                        # owner: By roll in Rate Mods - an F group is left out
        if m["covered"] and not m.get("note"):               # the low-tier way; another letter orders it
            m["note"] = m["covered"]
        if m.get("header"):                                  # a header word the app doesn't know yet: read as usual
            words = " ".join(w.title() for w in m["header"])
            m["note"] = (m["note"] + "; " if m.get("note") else "") + f"{words} in its header: read as a normal {m['kind'].lower()} mod"

    search = {"category": cinfo.get("trade"), "type": None, "name": None, "rarity": "nonunique",
              "corrupted": bool(g.get("corrupted")), "sockets_min": None}
    if unique:
        search.update(name=g["name"], type=g["base"], rarity="unique", category=None)
        known = gamedata.trade_knows_unique(g["name"])
        if known is False and g["name"] and g["name"] != g["base"] and "unidentified" not in g.get("flags", []):
            # 2.121.0 (items pass): a unique the trade site doesn't list (yet) - its name would be refused
            # ("unknown item name"); any unique on its base instead
            search["name"] = None
            notes.append(f"{g['name']} isn't on the trade site's list yet: any unique on this base")
        elif "unidentified" in g.get("flags", []) or not g["name"] or g["name"] == g["base"]:
            # 2.120.0 (feedback: an unknown item name): unidentified, a unique shows only its base - that's not a
            # unique's name. The one unique on that base by name; with several (or none known), any unique on it.
            on = gamedata.uniques_on(g["base"])
            search["name"] = on[0] if len(on) == 1 else None
            notes.append("unidentified: " + (f"searched as {on[0]} - the only unique on this base" if len(on) == 1
                                             else "any unique on this base" + (f" ({', '.join(on)})" if on else "")))
        rolls = [m["roll"] for m in mods if m["roll"] is not None and m["kind"] in AFFIX_KINDS]
        if rolls:                                           # 2.72.0: how well its rolls came out, on the whole
            avg = sum(rolls) / len(rolls)
            notes.append(f"rolls: {avg:.0%} of their ranges" + (" - well rolled" if avg >= GOOD_ROLL else
                                                                 " - low, most listings roll better" if avg < 0.3 else ""))
    elif cls in RARE_ANY_BASE and g["rarity"] == "Rare" and cinfo.get("trade"):
        pass                                                 # Worm, 20 Dec: a rare belt searches every belt base
    elif cls in PER_BASE_CLASSES or not totals:
        search.update(type=g["base"], category=None)        # its own market (and anything without totals to compare on)
    if g["rarity"] in ("Normal", "Magic"):              # 2.79.0 (feedback): white and blue bases - the exact item
        white = g["rarity"] == "Normal"                 # level, Normal / Magic, not corrupted, fractured or
        lv = g.get("ilvl")                              # sanctified; its quality and sockets (at least) when it has
        if cls in NO_ILVL_CLASSES:                      # A103, Worm 20 Dec: a coin's item level skewed its price
            lv = None
        top = bool(lv and lv >= ILVL_TOP)               # them. 2.131.4: 82 and up all roll the same - 82+
        socks = g.get("sockets") or None
        need_s = EXCEPTIONAL_SOCKETS.get(cls)                  # owner: a base's sockets are searched only when
        usual = bool(socks) and not g.get("corrupted") and not (need_s and socks >= need_s)   # they are exceptional
        if usual:                                              # for its class - otherwise not on the first check
            socks = None
        search.update(type=g["base"], category=None, rarity="normal" if white else "magic", corrupted=False,
                      fractured=False, sanctified=False, ilvl_min=ILVL_TOP if top else lv,
                      ilvl_max=None if top else lv, base_exact=True,
                      quality_min=q or None, sockets_min=socks)
        own = gamedata.copy_flags(text) & {"corrupted", "fractured", "sanctified"}     # owner decision A: a
        notes.append(("white" if white else "magic") + " base: " + ", ".join(        # flagged base: the same flags
            x for x in (f"item level {ILVL_TOP}+ (82 and up roll the same)" if top else
                        f"item level {lv}" if lv else "", f"{q}%+ quality" if q else "",
                        f"{socks}+ sockets" if socks else
                        f"sockets not searched ({g['sockets']} is not exceptional)" if usual else "",
                        "not corrupted, fractured or sanctified" if not own else
                        " and ".join(f for f in ("corrupted", "fractured", "sanctified") if f in own) + " only") if x))
    need = EXCEPTIONAL_SOCKETS.get(cls)
    if need and g.get("sockets", 0) >= need and not g.get("corrupted"):
        search["sockets_min"] = g["sockets"]
        notes.append(f"exceptional: {g['sockets']} sockets")
    elif g.get("corrupted") and g.get("sockets"):           # 2.98.2 (feedback): a corrupted item can't get more
        search["sockets_min"] = g["sockets"]                 # sockets - the ones it has are part of what it is
        notes.append(f"corrupted with {g['sockets']} socket{'s' if g['sockets'] != 1 else ''}: searched at least that")
    if g.get("corrupted"):
        ench = [m for m in mods if m["kind"] == "Enchant" and m.get("auto") == "high"]
        notes.append("corrupted" + (": " + ", ".join(m["shown"] for m in ench) if ench else ""))
    if q > 20:
        notes.append(f"exceptional: {q}% quality")
    return {"class": cinfo.get("name") or g.get("class_text") or "Gear", "gear": True, "gclass": cls,
            "rarity": g["rarity"], "name": g["name"] or g["base"], "base": g["base"], "mods": totals + mods,
            "uses": None, "corrupted": bool(g.get("corrupted")), "quality": q, "sockets": g.get("sockets", 0),
            "socket_types": g.get("socket_types") or "",              # 2.125.5: S augment, J jewel (the card says)
            "ilvl": g.get("ilvl"), "group_id": g.get("group"), "search": search, "notes": notes}


ILVL_TOP = 82            # 2.131.4 (feedback: item level above 82 does not matter - always search at 82 min)

def is_exceptional(cls, quality, sockets, name=None):
    """An exceptional base (the app's one meaning): over 20% quality, more sockets than its class usually rolls
    (EXCEPTIONAL_SOCKETS) or the game's own "Exceptional" name."""
    need = EXCEPTIONAL_SOCKETS.get(cls)
    return bool((quality or 0) > 20 or (need and (sockets or 0) >= need)
                or str(name or "").startswith("Exceptional "))


def base_ladder(item):
    """2.99.0: a white / blue base's first search: [(label, item)], or [] for anything else - exactly what the card
    shows (item level, quality, sockets as its Min / Max boxes). Only that one search: ↔ Broaden Search then widens
    either, one step a click (base_widen / widen_state)."""
    s = item.get("search") or {}
    if item.get("rarity") not in ("Normal", "Magic") or not (s.get("ilvl_max") or s.get("base_exact")):
        return []
    lv, q = s.get("ilvl_min"), s.get("quality_min")
    if s.get("ilvl_max"):
        return [(f"item level {lv}" + (f", {q}%+ quality" if q else ""), item)]
    return [((f"item level {lv}+" if lv else "the base") + (f", {q}%+ quality" if q else ""), item)]


WIDEN_QUALITY = (25, 22)       # owner (base widening): quality Min steps down to these, then 0-20% (exceptional only)
WIDEN_AGE = "1 week"           # ... then item level +/-1, then listings up to a week old
WIDEN_KEYS = ("quality", "ilvl", "age")      # the boxes a widening step changes


def _box(v):
    """A card box's value -> {"min": .., "max": ..} (or {})."""
    if isinstance(v, dict):
        return {k: x for k, x in v.items() if k in ("min", "max") and x not in (None, "")}
    return {"min": v} if v not in (None, "", 0) else {}


def base_widen(item, cur, age_hours):
    """Owner (base widening): a white / blue base's ladder from the boxes searched - each step a little wider and
    keeping the one before: [(opts it adds, the widened words)]. The first is what Broaden Search runs next (one
    search a click, never on its own). cur: the card's boxes as searched ({**default_opts, **opts});
    age_hours: the listed-within window searched (None: any age). [] for anything but a white / blue base.
      quality: its Min down to 25%, then 22% (never above the item's own quality, never above the Min searched),
               then 0-20% - only for an exceptional base searched at over 20%
      sockets: never changed (an exceptional base keeps them; a usual one isn't searched on them at all)
      item level: its own Min - 1, Max + 1
      listed within: 1 week (when the window searched is shorter)"""
    if not widens(item):
        return []
    out, add = [], {}
    qb = _box(cur.get("quality"))
    q0, own = qb.get("min") or 0, item.get("quality") or 0
    if q0 and "max" not in qb:
        for t in WIDEN_QUALITY:
            if t < q0 and t <= own:
                add = dict(add, quality={"min": t})
                out.append(dict(add))
        exc = is_exceptional(item.get("gclass"), own, item.get("sockets"), item.get("name"))
        if exc and q0 > 20:
            add = dict(add, quality={"max": 20})
            out.append(dict(add))
    s = item.get("search") or {}
    exact = {k: v for k, v in (("min", s.get("ilvl_min")), ("max", s.get("ilvl_max"))) if v}
    lv, ib = {k: v + (1 if k == "max" else -1) for k, v in exact.items()}, _box(cur.get("ilvl"))
    if lv and ib and lv != ib and all(k in ib and (v <= ib[k] if k == "min" else v >= ib[k]) for k, v in lv.items()):
        add = dict(add, ilvl=lv)                       # (its own item level +/-1 - only when that's wider than
        out.append(dict(add))                          # the boxes searched: never +/-2 after a Search again)
    if age_hours is not None and age_hours < 168:
        add = dict(add, age=WIDEN_AGE)
        out.append(dict(add))
    return [(o, widen_words(o)) for o in out]


def widen_state(item, opts, default, age_hours, too_few):
    """Owner (Broaden Search): after a white / blue base's search -> (the card's Widened words or "", the offer or
    None). opts: the item's own boxes as searched (rec["opts"]); default: default_opts(item). The offer,
    {"add": opts the next step adds, "next": its words, "set": the widened boxes after it, "widened": the Widened
    words after it}, is there only when too few were found, a next step exists and no Quality / Item Level /
    Listed within box was changed by hand."""
    if not widens(item):
        return "", None
    o = opts or {}
    done = {k: o[k] for k in WIDEN_KEYS if o.get(k) not in (None, "")}
    if o.get("widened"):                         # broadened before: still those boxes (Search again repeats it)
        widened = o["widened"] if widen_words(done) == o["widened"] else ""
        hand = not widened
    else:
        widened, done = "", {}
        hand = any(k in o and _box(o[k]) != _box(default.get(k)) for k in WIDEN_KEYS)
    if hand or not too_few:
        return widened, None
    nxt = base_widen(item, {**default, **o}, age_hours)
    if not nxt:
        return widened, None
    add, words = nxt[0]
    return widened, {"add": add, "next": words, "set": {**done, **add}, "widened": widen_words({**done, **add})}


def broadened_opts(opts, offer):
    """Broaden Search: the item's boxes after the offered step (widen_state) - its Quality / Item Level / Listed
    within as widened (the others as they were), marked "widened" for the card's line."""
    keep = {k: v for k, v in (opts or {}).items() if k not in WIDEN_KEYS and k != "widened"}
    return {**keep, **offer["set"], "widened": offer["widened"]}


def widens(item):
    """Can this item's price check widen (Broaden Search: a white or blue base on the base route)? Owner: all of
    the white base rules apply to magic bases also - a blue base's own mods are searched as before, every step."""
    return item.get("rarity") in ("Normal", "Magic") and bool((item.get("search") or {}).get("base_exact"))


def widen_words(o):
    """What a widened search changed, in the card's words: "quality 22%+, ilvl 79–81, listed within 1 week"."""
    bits = []
    q = _box(o.get("quality"))
    if q:
        bits.append(f"quality {q.get('min', 0)}–{q['max']}%" if "max" in q else f"quality {q['min']}%+")
    lv = _box(o.get("ilvl"))
    if lv:
        bits.append(f"ilvl {lv['min']}–{lv['max']}" if len(lv) == 2 else
                    f"ilvl {lv['min']}+" if "min" in lv else f"ilvl up to {lv['max']}")
    if o.get("age"):
        bits.append(f"listed within {o['age']}")
    return ", ".join(bits)


# ---------------------------------------------------------------- searching
def _stat_filter(m, value):
    f = {"id": search_sid(m)}
    if value:
        f["value"] = value
    return f


def _dup_ids(ids):
    """r211 owner, a Charged Dirk's crit: the trade site lists "#% increased Critical Hit Chance" twice, the local
    and the global stat, under one wording. Each id's twins from stats_dups.json join it, so the mod is searched as
    a count of 1 over both, as the owner's own search on the site does."""
    from .mods import DUPS
    out = []
    for i in ids:
        for j in [i] + [d for d in DUPS.get(i, ()) if d.split(".")[0] == i.split(".")[0]]:
            if j not in out:
                out.append(j)
    return out


SKILL_LEVEL = "stat_448592698"             # "+# to Level of all <skill> Skills": one stat, each skill its own choice


def _own_count(ids):
    """Owner, 24 Dec 2026: a skill's level is searched as a count of 1, as a mod the site lists twice is."""
    return len(ids) > 1 or ids[0].partition(".")[2].partition("|")[0] == SKILL_LEVEL


def _ids(m, plain):
    ids = m.get("search_ids") or m.get("ids") or [m["sid"]]
    if plain:                                   # r131 owner: the plain explicit id only, the form that priced a
        # 5-mod rare before 3.4.1; a second id per mod made the trade site refuse it as too complex.
        # r138 owner: but a wording the trade site lists twice ("# to Spirit": two explicit ids) keeps both, as a
        # count of 1 - an item may carry either, and one id alone found nothing
        plain_ = [i for i in ids if not i.split(".")[0] in ("fractured", "desecrated", "crafted")] or ids[:1]
        ids = [i for i in plain_ if i.split(".")[0] == plain_[0].split(".")[0]]
    return [search_sid(m, i) for i in ids]


def build_query(item, must, optional, count_min, values, plain=False):
    """The trade-site query for one step of the ladder.
    must / optional: lists of mods; values: mod -> value filter ({"min": ..} or None).
    plain=True (after the trade site refused a search): one id per mod and no socket filter."""
    s = item["search"]
    status, api_age, _hours = listing_rules()
    query = {"status": {"option": status}, "stats": []}
    if s.get("type"):
        query["type"] = s["type"]
    if s.get("name"):
        query["name"] = s["name"]
    filters = {}
    tf = {}
    if s.get("category"):
        tf["category"] = {"option": s["category"]}
    if s.get("rarity"):
        tf["rarity"] = {"option": s["rarity"]}
    if tf:
        filters["type_filters"] = {"filters": tf}
    eq, mp = {}, {}
    if item.get("waystone") and item.get("tier") is not None:
        mp["map_tier"] = {"min": item["tier"], "max": item["tier"]}     # 2.10.0: same tier only
    if optional and count_min >= len(optional):         # 2.105.0 (feedback: an amulet's exact search found listings
        must, optional = list(must) + list(optional), []   # without its +186 Mana): every mod must match, like ★ mods -
    plain_ids = {i for m in must if "crafted" not in (m.get("flags") or ()) and not str(m["sid"]).startswith(
        ("equip:", "map:")) for i in _ids(m, True)}
    and_f = []                                          # a count over each mod's several ids (fractured, desecrated
    for m in must:                                      # ...) let one mod count two or three times
        v = values.get(id(m))
        if m["sid"].startswith("equip:"):
            if v:
                eq[m["sid"][6:]] = v
            continue
        if m["sid"].startswith("map:"):                      # 2.0 beta 18: waystones' Endgame Filters
            if v:
                mp[m["sid"][4:]] = v
            continue
        ids = _dup_ids(_ids(m, True))                        # r128 owner, option A: each mod by its main id only - a
        if "crafted" in (m.get("flags") or ()) and set(ids) & plain_ids:
            continue                                         # B-2: a crafted mod on an id another mod searches is left
            # out - added into that mod's Min it asked for more than any listing has; r131: still one id per mod
        if _own_count(ids):                                  # 5-mod rare with every id was "Query is too complex" and
            # nothing retries it now.
            query["stats"].append({"type": "count", "value": {"min": 1}, "filters": [_stat_filter({"sid": i}, v) for i in ids]})
        else:                                                # (2.105.0: its own id - "fractured only" too)
            and_f.append(dict(_stat_filter(m, v), id=ids[0]))
    and_f = merge_dups(and_f)                                # 2.79.1: two Legacy of Quicksilver -> one, Min 2
    if and_f or not query["stats"]:
        query["stats"].insert(0, {"type": "and", "filters": and_f})
    if optional:                                      # "all but N": one id per mod, so each counts once
        # r212 owner: every wording the trade site lists twice is searched under each id. An item carries only
        # one of the twins, so the count still counts each mod once.
        opt = merge_dups([_stat_filter({"sid": i}, values.get(id(m))) for m in optional
                          for i in _dup_ids(_ids(m, plain)[:1])])
        query["stats"].append({"type": "count", "value": {"min": count_min}, "filters": opt})
    if s.get("sockets_min") and not plain:
        eq["rune_sockets"] = {"min": s["sockets_min"]}
    if eq:
        filters["equipment_filters"] = {"filters": eq}
    if mp:
        filters["map_filters"] = {"filters": mp}
    keep_flags = bool(s.get("base_exact") or s.get("gem") or item.get("waystone"))
    if item.get("rarity") != "Currency" and keep_flags:       # (2.114.0: a Wombgift: its type only;
        filters["misc_filters"] = {"filters": {"corrupted": {"option": "true" if s.get("corrupted") else "false"}}}
    else:                                                     # 3.3.0 owner: Any, but for a base, gem, waystone)
        filters["misc_filters"] = {"filters": {}}
    for k, name in (("fractured", "fractured_item"), ("sanctified", "sanctified")):     # 2.79.0: white / blue bases
        if s.get(k) is False:
            filters["misc_filters"]["filters"][name] = {"option": "false"}
    # owner decision A: the item's own flags (corrupted, mirrored, fractured ...) - only listings with the same flags
    filters["misc_filters"]["filters"].update(flag_filters(item.get("flags"), keep_all=keep_flags))
    if s.get("ilvl_min"):                                     # 2.72.0: crafting bases (item level: a type filter)
        filters.setdefault("type_filters", {"filters": {}})["filters"]["ilvl"] = {
            k: v for k, v in (("min", s["ilvl_min"]), ("max", s.get("ilvl_max"))) if v}
    if s.get("quality_min"):                                  # 2.79.0: white bases
        filters.setdefault("type_filters", {"filters": {}})["filters"]["quality"] = {"min": s["quality_min"]}
    gem = s.get("gem")
    if gem:                                                   # 2.130.0: a gem (as the trade site's own gem filters)
        mf = filters.setdefault("misc_filters", {"filters": {}})["filters"]
        if gem.get("level"):
            mf["gem_level"] = {"min": gem["level"]}
        n = gem.get("sockets")
        if n:
            mf["gem_sockets"] = {"min": n, "max": n} if n <= 2 else {"min": n}
        q = gem.get("quality") or 0
        filters.setdefault("type_filters", {"filters": {}})["filters"]["quality"] = {"min": q} if q else {"max": 0}
    from .trade import trade_filters
    tf = trade_filters(api_age)
    if tf:
        filters["trade_filters"] = tf
    query["filters"] = filters
    return apply_opts(query, item)                            # 2.4.1: this item's own search filters


def run_search(league, query):
    """One trade search -> (total, first 10 ids, query id). The same search within 10 minutes is free."""
    from .trade import building
    building(query)
    key = "gear" + league + json.dumps(query, sort_keys=True)
    hit = _cached(_search_cache, key)
    if hit is None:
        res = call("POST", f"{BASE}/search/poe2/{league}", json={"query": query, "sort": {"price": "asc"}})
        hit = (res.get("total", 0), res.get("result", [])[:10], res.get("id"))
        from .trade import MORE_IDS                   # 2.113.0: listings 11-20, for more sellers (collapse)
        MORE_IDS[res.get("id")] = list(res.get("result", [])[10:100])
        _search_cache[key] = (time.time(), hit)
    return hit


def summary(item):
    """One line for the side panel: how this item is searched."""
    s = item["search"]
    if s.get("name"):
        how = f"by name ({s['name']})"
        picks = [m["text"] for m in item.get("mods") or [] if m.get("option") is not None]
        if picks:                                            # 2.74.1: Mageblood's Legacies ...
            how += " with " + ", ".join(picks)
    elif s.get("type"):
        how = f"by base type ({s['type']})"
    else:
        how = f"by category ({item['class']}) and its totals"
    keep = bool(s.get("base_exact") or s.get("gem") or item.get("waystone"))   # 3.3.0 owner: Any, but for these
    bits = [how] + ([("corrupted only" if s.get("corrupted") or "corrupted" in (item.get("flags") or ()) else
                      "uncorrupted only")] if keep else []) + \
        gamedata.flag_words({"flags": [f for f in item.get("flags") or () if keep or f not in ANY_FLAGS]})
    if s.get("sockets_min"):
        bits.append(f"{s['sockets_min']}+ sockets")
    return "Searched " + ", ".join(bits)
