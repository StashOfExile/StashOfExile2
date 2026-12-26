"""Reading copied items, matching mods to trade-site stats, mod impact rules, modlists.json.

Part of StashOfExile2. Split out of the single-file app in 1.37 (see the launcher's VERSION HISTORY)."""

import difflib
import json
import math
import re
from . import buglog
from .config import load_json, P, save_json, SETTINGS


# ------------------------------------------------------------------ stat matching / parsing
VAL = re.compile(r"(-?\d+(?:\.\d+)?)(?:\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\))?")


JEWEL_BASE = re.compile(r"(Time-Lost )?(Ruby|Emerald|Sapphire|Diamond)")


TABLET_BASE = re.compile(r"([A-Z][a-z]+ Tablet)")


FLAG_WORDS = ("desecrated", "fractured", "essence", "crafted")


def strip_markup(text):
    return re.sub(r"\[([^\]|]*\|)?([^\]]*)\]", r"\2", text)


def norm(text):
    text = VAL.sub("#", strip_markup(text))
    return re.sub(r"\s+", " ", text).strip().lower()


def pretty(text):
    return re.sub(r"\s+", " ", VAL.sub("#", strip_markup(text))).strip()


# The game words a negative roll as "reduced", but the trade site only lists the "increased" stat (with a negative value).
FLIP_PAIRS = (("reduced", "increased"), ("decreased", "increased"), ("less", "more"), ("slower", "faster"))


_alias_cache = {}


def _alias_for(table):
    """Trade stats carry qualifiers the game text doesn't have, e.g. '#% increased Gold found in Map (Gold Piles)'.
    This maps the text without the trailing '(...)' to those stats."""
    key = id(table)
    if key not in _alias_cache:
        alias = {}
        for k, v in table.items():
            stripped = re.sub(r"\s*\([^()#]*\)\s*$", "", k)
            if stripped != k:
                alias.setdefault(stripped, []).append((k, v))
        _alias_cache.clear()
        _alias_cache[key] = alias
    return _alias_cache[key]


_STOP = {"in", "from", "around", "are", "when", "for", "on", "at", "per", "that", "which", "within"}


def _singular(word):
    if word.endswith("sses"):
        return word[:-2]                                  # abysses -> abyss
    if word.endswith(("xes", "ches", "shes")):
        return word[:-2]                                  # strongboxes -> strongbox
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]                                  # chests -> chest, essences -> essence
    return word


def singular_wording(key):
    """'map contains # additional rare chests' -> 'map contains an additional rare chest'.
    The trade site lists some count mods only in this singular form, with no number to filter on."""
    toks = key.split()
    if "#" not in toks or "additional" not in toks:
        return None
    i = toks.index("additional")
    if i == 0 or toks[i - 1] != "#":
        return None
    j = i + 1
    while j < len(toks) and toks[j] not in _STOP:
        j += 1
    if j == i + 1:
        return None
    toks[j - 1] = _singular(toks[j - 1])
    toks[i - 1] = "an"
    return " ".join(toks)


def _plural(word):
    if word.endswith(("x", "ch", "sh", "ss", "s")):
        return word + "es"
    return word + "s"


def plural_wordings(key):
    """The reverse of singular_wording (1.43): 'ritual altars ... allow rerolling favours an additional time' ->
    {'... # additional times', '... # additional time'}. Listings with 2+ of it are written that way."""
    toks = key.split()
    if "an" not in toks or "additional" not in toks:
        return set()
    i = toks.index("additional")
    if i == 0 or toks[i - 1] != "an":
        return set()
    j = i + 1
    while j < len(toks) and toks[j] not in _STOP:
        j += 1
    if j == i + 1:
        return set()
    toks[i - 1] = "#"
    one = " ".join(toks)
    toks[j - 1] = _plural(toks[j - 1])
    return {one, " ".join(toks)}


_LINE_CACHE = {"n": -1, "map": {}}


def sid_for_line(key):
    """A listing's mod line (normalized) -> trade stat id (2.0). Exact wording first; then the other ways the game and
    the trade site write the same stat: 'reduced' for a negative 'increased', '3 additional times' for
    'an additional time', '# additional rare chest' for '# additional rare chests'."""
    sid = TEXT2SID.get(key)
    if sid:
        return sid
    if _LINE_CACHE["n"] != len(TEXT2SID):                  # rebuilt when the trade site's list changes
        m = {}
        for text, s_ in TEXT2SID.items():
            for alt in plural_wordings(text):
                m.setdefault(alt, s_)
            hs = hash_singular(text)
            if hs:
                m.setdefault(hs, s_)
        _LINE_CACHE.update(n=len(TEXT2SID), map=m)
    alias = _LINE_CACHE["map"]
    for k in [key] + [re.sub(rf"\b{a}\b", b, key, count=1) for a, b in FLIP_PAIRS if re.search(rf"\b{a}\b", key)]:
        hit = TEXT2SID.get(k) or alias.get(k)
        if hit:
            return hit
        sing = singular_wording(k)
        if sing and sing in TEXT2SID:
            return TEXT2SID[sing]
    # 2.0 beta 7: last try, the item library's own matchers (Exiled Exchange 2's wordings, plus what was learned)
    try:
        from . import gamedata
        e, _neg = gamedata.stat_for(key.replace("+#", "#"), learn=False)
        if e and e.get("trade"):
            tr = e["trade"]
            for g in ("explicit", "fractured", "desecrated", "crafted", "implicit", "enchant", "rune"):
                if tr.get(g):
                    return tr[g][0]
            ids = next((v for v in tr.values() if v), None)
            if ids:
                return ids[0]
    except Exception:
        buglog.caught()
    return None


def hash_singular(key):
    """'map contains # additional azmeri spirits' -> 'map contains # additional azmeri spirit' (keeps the #)."""
    toks = key.split()
    if "#" not in toks or "additional" not in toks:
        return None
    i = toks.index("additional")
    if i == 0 or toks[i - 1] != "#":
        return None
    j = i + 1
    while j < len(toks) and toks[j] not in _STOP:
        j += 1
    if j == i + 1:
        return None
    toks[j - 1] = _singular(toks[j - 1])
    return " ".join(toks)


# 3.4.0 (unmatched_mods.txt: "9(5-10)% chance to Daze on Hit" beside "9% chance to Daze on Hit", and "{ Enhancement }"
# listed as a mod): one wording per mod line, and a line that is not a mod is never kept, listed or shared.
_ROLL_RANGE = re.compile(r"(\d)\(\s*-?\d+(?:\.\d+)?\s*[-\u2013]+\s*-?\d+(?:\.\d+)?\s*\)")
_NOT_A_MOD = re.compile(r"^(?:[\{\uff5b].*[\}\uff5d]|[-\u2013\u2014=_~*.\s]*)$")

# r238: what the board had on its list that no trade search could ever use
_NO_STAT = re.compile(r"^(?:desecrated (?:prefix|suffix)$|unidentified\b)", re.I)


def unmatched_text(line):
    """A mod line as unmatched_mods.txt keeps it, or None for a header, a separator or an empty line.
    The roll range after a number is dropped, so a copy with and without ranges gives the same line."""
    t = re.sub(r"\s+", " ", _ROLL_RANGE.sub(r"\1", strip_markup(line or ""))).strip()
    if _NOT_A_MOD.match(t) or t.startswith("--") or _NO_STAT.match(t):
        return None
    return t


# 3.4.0 (the nearest wording for "9% chance to Daze on Hit" was "maim on hit"): words weigh by how rare they are on
# the trade site's stat list, so "daze" counts for more than "chance", "to", "on", "hit", "#" and "%".
_WORD = re.compile(r"[a-z]+|#|%")
NEAREST_FLOOR = 0.4                                      # below this, no nearest wording is offered
_IDF = {"sig": None, "idf": {}, "top": 1.0, "words": {}}


def _words(text):
    return {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in _WORD.findall(norm(text))}


def _idf(corpus):
    sig = (id(corpus), len(corpus))
    if _IDF["sig"] != sig:
        df, words = {}, {}
        for k in corpus:
            words[k] = _words(k)
            for w in words[k]:
                df[w] = df.get(w, 0) + 1
        n = max(1, len(corpus))
        _IDF.update(sig=sig, idf={w: math.log(1 + n / c) for w, c in df.items()}, top=math.log(1 + n), words=words)
    return _IDF


def nearest_stat(text, candidates, corpus=None):
    """-> (the candidate wording closest to text, score 0-1), or (None, 0.0) when none reaches NEAREST_FLOOR.
    Score: the rarity-weighted share of words the two have in common. corpus: the list the rarity is counted on
    (default: candidates)."""
    f = _idf(corpus if corpus is not None else candidates)
    idf, top, cached = f["idf"], f["top"], f["words"]
    q = _words(text)
    if not q:
        return None, 0.0
    best, best_sc = None, 0.0
    for k in candidates:
        w = cached.get(k) or _words(k)
        both = q & w
        if not both:
            continue
        sc = sum(idf.get(t, top) for t in both) / sum(idf.get(t, top) for t in q | w)
        if sc > best_sc or sc == best_sc and best is not None and len(k) < len(best):
            best, best_sc = k, sc
    return (best, round(best_sc, 3)) if best_sc >= NEAREST_FLOOR else (None, 0.0)


def find_stat(text, flags, table, ranged=None):
    """-> (stat id, group, flipped, info).
    flipped: the game said 'reduced' but the trade stat is the 'increased' one (so the value is negative).
    info: closest guess when nothing matched, or a note describing how a non-exact match was made."""
    key = norm(text)
    variants = [(key, False)]
    for a, b in FLIP_PAIRS:
        if re.search(rf"\b{a}\b", key):
            variants.append((re.sub(rf"\b{a}\b", b, key, count=1), True))
    entry, flipped, note = None, False, None
    if ranged is False:                                      # fixed number, no (a-b) range: the trade site's "an additional X" stat
        fixed = singular_wording(key)
        if fixed and fixed in table:
            entry, note = table[fixed], f"singular wording on the trade site ({fixed}) - fixed count, no roll to filter"
    elif ranged is True and not entry:                       # has a roll: the "# additional X" stat, singular spelling too
        hs = hash_singular(key)
        if key not in table and hs and hs in table:
            entry, note = table[hs], None
    for k, fl in ([] if entry else variants):                # exact text, then reduced->increased etc.
        if k in table:
            entry, flipped = table[k], fl
            note = "matched with reduced/increased swapped" if fl else None
            break
    if not entry:
        alias = _alias_for(table)
        for k, fl in variants:                               # same, ignoring a trailing "(Gold Piles)" style qualifier
            if k in alias:
                full, entry = alias[k][0]
                flipped = fl
                note = f"matched to: {full}" + (f"  (1 of {len(alias[k])} similar)" if len(alias[k]) > 1 else "")
                break
    if not entry:
        sing = singular_wording(key)
        if sing and sing in table:
            entry, note = table[sing], f"singular wording on the trade site ({sing}) - roll not filtered"
    if not entry:
        close = difflib.get_close_matches(key, table.keys(), n=1, cutoff=0.95)
        if close:
            entry, note = table[close[0]], f"matched to: {close[0]}"
    if not entry:
        return None, None, False, nearest_stat(key, table)[0]
    order = [g for g in ("crafted", "desecrated", "fractured") if g in flags] + ["explicit"]
    for g in order:
        if g in entry:
            return entry[g], g, flipped, note
    g, sid = next(iter(entry.items()))
    return sid, g, flipped, note


def read_numbers(text):
    vals, los, his = [], [], []
    for m in VAL.finditer(text):
        vals.append(float(m.group(1)))
        if m.group(2) is not None:
            los.append(float(m.group(2)))
            his.append(float(m.group(3)))
    if not vals:
        return None, None, None
    v = sum(vals) / len(vals)
    if los and len(los) == len(vals):
        return v, sum(los) / len(los), sum(his) / len(his)
    return v, None, None


def parse_item(text):
    text = (text or "").replace("\u2212", "-")         # a Unicode minus reads as "-"
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if not lines or not lines[0].startswith("Item Class:"):
        return None
    cls = lines[0].split(":", 1)[1].strip().lower()
    if "tablet" in cls:                     # 1.42: any wording of the class ("Tablets", "Precursor Tablets" ...)
        kind_re, kind = TABLET_BASE, "Tablet"
    elif cls.startswith("jewel"):
        kind_re, kind = JEWEL_BASE, "Jewel"
    else:
        return None
    rarity = next((l.split(":", 1)[1].strip() for l in lines if l.startswith("Rarity:")), "")
    # 3.0.6 (tablets must be priceable): white tablets too - priced by their base
    if rarity not in ("Magic", "Rare") and not (rarity == "Normal" and kind == "Tablet"):
        return None
    start = next(i for i, l in enumerate(lines) if l.startswith("Rarity:")) + 1
    name_block = []
    for l in lines[start:]:
        if l.startswith("--"):
            break
        name_block.append(l)
    base = None
    for l in reversed(name_block):
        m = kind_re.search(l)
        if m:
            base = m.group(0)
            break
    if not base:
        return None
    name = name_block[0] if rarity == "Rare" and len(name_block) > 1 else " ".join(name_block)

    from .gamedata import KNOWN_HEADER_WORDS, copy_flags, log_header
    mods, cur, mid = [], None, -1
    for l in lines:
        braced = l.startswith("{") and l.rstrip().endswith("}")
        if l.startswith("{") and ("Modifier" in l or braced):
            mid += 1
            low = l.lower()
            mkind = ("Implicit" if "implicit" in low else "Prefix" if "prefix" in low
                     else "Suffix" if "suffix" in low else "Other")
            words = re.findall(r"[a-z]+", re.split(r'\s[—–-]\s|"', low)[0])
            tags = [w for w in words if w not in KNOWN_HEADER_WORDS]
            if mkind == "Other" and "Modifier" in l and not set(words) & {"unique", "enchant", "rune", "corruption",
                                                                       "enhancement"}:
                mkind = "Explicit"          # "{ Shimmering Modifier }": a header word we don't know - the mod still counts
            log_header(l, tags)
            tier = re.search(r"Tier:\s*(\d+)", l)
            cur = {"kind": mkind, "flags": {w for w in FLAG_WORDS if w in low},
                   "tier": tier.group(1) if tier else None, "mid": mid, "header": tags}
            continue
        if l.startswith("--"):
            cur = None
            continue
        if cur and cur["kind"] in ("Prefix", "Suffix", "Explicit"):
            flags = set(cur["flags"])
            for t in re.findall(r"\((desecrated|fractured|crafted)\)", l, flags=re.I):
                flags.add(t.lower())
            clean = re.sub(r"\s*\((desecrated|fractured|crafted)\)", "", l, flags=re.I)
            clean = re.sub(r"\s+[—-]\s+Unscalable Value.*$", "", clean)
            v, lo, hi = read_numbers(clean)
            mod = {"text": clean, "kind": cur["kind"], "tier": cur["tier"], "mid": cur["mid"],
                   "flags": flags, "value": v, "lo": lo, "hi": hi,
                   "shown": re.sub(r"\(-?\d+(?:\.\d+)?-+\d+(?:\.\d+)?\)", "", strip_markup(clean))}
            if cur.get("header"):
                mod["header"] = list(cur["header"])
            mod["roll"] = roll_pct(mod)       # quality as the game shows it, before any sign flip
            mods.append(mod)
    uses = next((int(m.group(1)) for l in lines for m in [re.search(r"(\d+)\s+uses?\s+remaining", l, re.I)] if m), None)
    ilvl = next((int(m.group(1)) for l in lines for m in [re.match(r"Item Level:\s*(\d+)", l)] if m), None)   # 2.73.2
    return {"class": kind, "rarity": rarity, "name": name, "base": base, "mods": mods, "uses": uses,
            "corrupted": any(l == "Corrupted" for l in lines), "ilvl": ilvl,
            "flags": sorted(copy_flags(text))}                # owner decision A: searched with the same flags


def min_for(mod):
    v = mod["value"]
    if v is None:
        return None
    if abs(v) <= 3:
        return v
    if v < 0:
        return math.ceil(v * SETTINGS["range_factor"])
    t = math.floor(v * SETTINGS["range_factor"])
    lo = mod.get("lo")                              # 2.113.0: never under the item's own tier (its roll range from
    if isinstance(lo, (int, float)) and lo <= v:    # Ctrl+Alt+C) - 90% of a low roll searched the tier below too,
        t = max(t, math.floor(lo))                  # so the item was priced against weaker ones
    return t


def vfilter(mod):
    """Value filter for the trade search: 'at least this strong'. Negative stats: at most -N.
    Values you typed in the side panel (mod["uval"], 1.35) win: {"min": .., "max": ..}, either may be None.
    2.79.1: a stat with a choice carries its option in the id (search_sid), no value."""
    if mod.get("option") is not None:
        return None
    uv = mod.get("uval")
    if uv is not None and (mod.get("typed_only") or not mod.get("novalue")):     # 2.103.1: a range you typed
        out = {k: v for k, v in uv.items() if k in ("min", "max") and v is not None}
        return out or None
    if mod.get("novalue"):
        return None
    if mod.get("exact") and mod.get("value") is not None:      # 3.0.4: priced by its exact value (gear.EXACT_ROLLS)
        return {"min": mod["value"], "max": mod["value"]}
    if mod.get("at_least") and mod.get("value") is not None:   # 3.0.4: a tablet's uses: at least as many as yours
        return {"min": mod["value"]}
    t = min_for(mod)
    if t is None:
        return None
    return {"max": t} if mod["value"] < 0 else {"min": t}


def roll_pct(mod):
    if mod["lo"] is not None and mod["hi"] is not None and mod["hi"] > mod["lo"] and mod["value"] is not None:
        return max(0.0, min(1.0, (mod["value"] - mod["lo"]) / (mod["hi"] - mod["lo"])))
    return None


# ------------------------------------------------------------------ mod impact (what is worth searching for)
IMPACTS = ("normal", "high", "ignore")          # the order the button on a mod clicks through them


IMPACT_LABEL = {"high": "▲ High", "normal": "● Normal", "ignore": "✕ Ignore (F)"}


# Starting point only - every mod can be changed on the Mod rules tab or with the button on the mod itself.
# Matched against the mod text with numbers turned into '#', lower-case.
DEFAULT_IMPACT = [(re.compile(rx), imp) for rx, imp in (
    (r"^monsters have #% increased effectiveness$", "high"),
    (r"increased rarity of items found in map$", "high"),
    (r"monster rarity", "high"),
    (r"number of rare monsters", "high"),
    (r"increased tribute", "high"),
    (r"increased chance to be rare", "high"),
    (r"additional rare monsters", "high"),
    (r"additional crystal", "high"),
    (r"desecrated currency", "high"),
    (r"^#% (?:increased|reduced) pack size in map$", "ignore"),
    (r"experience gain in map", "ignore"),
    (r"^#% (?:increased|reduced) gold found in map$", "ignore"),
)]


RULES = load_json("mod_rules.json", {})        # your own changes: normalized mod text -> impact

# 2.6.0: waystone and relic rules have their own names ("relic:#% increased movement speed"), so a relic mod never
# picks up a jewel rule that happens to use the same words. Tablet and jewel rules keep the plain wording.
SCOPED_CATS = ("waystone", "relic", "gear")          # 2.96.0: gear rules are "gear:<class>:<text>"


def rule_key(cat, k):
    """The name a rule is saved under: the mod text for tablets and jewels, "<cat>:<text>" for waystones and relics."""
    return f"{cat}:{k}" if cat in SCOPED_CATS else k


def scoped(k):
    """-> the category of a "<cat>:<text>" rule name, or None."""
    head = k.split(":", 1)[0]
    return head if head in SCOPED_CATS and ":" in k else None


# ---- 2.20.0: tiers - how much a mod matters, S (most) to D (least). When no listing has all of an item's mods, the
# lowest tier is left out first. A mod you haven't given a tier: High = A, Normal = C (Ignore isn't searched at all).
TIER_ORDER = ("S", "A", "B", "C", "D")
# 2.97.0: F is the ignore tier - shown as "F" wherever tiers show; saved as an Ignore rule (not a tier), so nothing
# that reads rules changes. F_TIP says what it means wherever F appears.
TIER_F = "F"
SHOWN_TIERS = TIER_ORDER + (TIER_F,)
F_TIP = "F means ignore: buyers don't pay for it, so it's left out of searches."
TIERS = load_json("mod_tiers.json", {})        # your tiers: rule key -> "S".."D"


def default_tier(k):
    if k in DEFAULT_TIERS:
        return DEFAULT_TIERS[k]
    imp = impact_key(k)
    return {"high": "A", "normal": "C"}.get(imp)


def tier_key(k):
    """The tier of a mod (rule key), or None when it's ignored."""
    if impact_key(k) == "ignore":
        return None
    t = TIERS.get(k)
    return t if t in TIER_ORDER else default_tier(k)


def migrate_tier_only():
    """2.114.0 (P8: "make Tier the only rating"): before, a mod had a tier AND High / Normal / Ignore, and they could
    disagree (High with tier C). Now the tier decides: S / A = High, B / C / D = Normal. An Ignore (F) stays and its
    old tier goes. -> True when anything changed."""
    changed = False
    for k, t in list(TIERS.items()):
        if t not in TIER_ORDER:
            continue
        if RULES.get(k) == "ignore":
            TIERS.pop(k)
            changed = True
            continue
        want = "high" if t in ("S", "A") else "normal"
        if impact_key(k) != want:
            RULES[k] = want
            changed = True
    return changed


def tier_rank(t):
    """S = 0 ... D = 4; no tier (ignored) = 9."""
    return TIER_ORDER.index(t) if t in TIER_ORDER else 9


ROLL_STEP_DOWN = 4      # 3.0.6 (owner: "a T4 max mana and a T1 max mana have different values"): from this roll tier
                        # on, a mod counts one letter lower when the search has to leave mods out


def roll_tier(m):
    """A mod's roll tier from the copy ("(Tier: 4)" -> 4), or None when the copy doesn't say."""
    t = str((m or {}).get("tier") or "").strip()
    return int(t) if t.isdigit() else None


def drop_rank(letter_rank, m):
    """How soon a mod is left out when too few listings have every mod: its letter's rank (S = 0 ... D = 4), one
    lower for a roll of tier ROLL_STEP_DOWN or worse, then the worse roll first. Automatic - nothing to set.
    Owner (Rate Mods, By roll): a roll whose group has its own letter (m["roll_grade"]) counts by that letter instead
    - and then no automatic step down (the player said what this roll is worth)."""
    rg = (m or {}).get("roll_grade")
    if rg in TIER_ORDER:
        rt = roll_tier(m)
        return (tier_rank(rg), rt if rt is not None else ROLL_STEP_DOWN - 1)
    rt = roll_tier(m)
    eff = letter_rank + (1 if rt is not None and rt >= ROLL_STEP_DOWN and letter_rank < len(TIER_ORDER) - 1 else 0)
    return (eff, rt if rt is not None else ROLL_STEP_DOWN - 1)


DEFAULT_TIERS = {}


def _load_default_rules():
    """default_rules.json (ships with the app, 2.0): built-in High / Ignore marks, below your own rules."""
    import json
    import os
    from .config import APP_DIR, RESOURCE_DIR
    out = {}
    from .core import datafiles                          # A118: data/ first, one list of places
    for path in datafiles.candidates("default_rules.json"):
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            continue
        for cat in ("tablet", "jewel", "waystone", "relic"):
            for imp in ("high", "normal", "ignore"):
                for text in (d.get(cat) or {}).get(imp) or []:
                    out[rule_key(cat, norm(text))] = imp
            for text, t in ((d.get(cat) or {}).get("tiers") or {}).items():      # 2.20.0
                if t in TIER_ORDER:
                    DEFAULT_TIERS[rule_key(cat, norm(text))] = t
        break
    return out


DEFAULT_RULES = _load_default_rules()        # normalized mod text -> impact


def default_impact(k):
    if k in DEFAULT_RULES:
        return DEFAULT_RULES[k]
    for rx, imp in DEFAULT_IMPACT:
        if rx.search(k):
            return imp
    return "normal"


LEARNED = {}                       # stat id -> {"tier": "high", "lift", "n", "from": earlier league or None}  (see Market)


HIGH_LIFT, MIN_WITH, MIN_WITHOUT = 2.0, 8, 8


def learned_info(k):
    """What the data says about a mod (normalized text) -> {"tier", "lift", "n", "from"} or None."""
    sid = TEXT2SID.get(k)
    if not sid or not LEARNED:
        return None
    for s_ in [sid] + list(DUPS.get(sid, ())):
        if s_ in LEARNED:
            return LEARNED[s_]
    return None


# ---- shared rules (Export rules / Import rules). Imported votes live in their own file so they never touch YOUR rules.
COMMUNITY = load_json("community_rules.json", {})     # normalized mod text -> {"text", "from": [sharer ids]}


COMMUNITY_ACTIVE, COMMUNITY_DISAGREE = set(), set()
BOARD_RATED = {}            # 2.31.0: Mod book key -> (High votes, all votes) from the community board


SHARE_MAX_HIGH = 80                                    # a file claiming more "high" mods than this looks wrong: refused


def rebuild_community(market=None):
    """Which imported mods count: enough different sharers, and your own data does not clearly contradict them."""
    need = max(1, int(SETTINGS.get("community_min", 1) or 1))
    cand = {k for k, v in COMMUNITY.items() if len(v.get("from", [])) >= need}
    try:                                           # 2.31.0: mods most players rate High (their own Mod book rules)
        from .communitymods import rated_high
        BOARD_RATED.clear()
        BOARD_RATED.update(rated_high())
        cand |= set(BOARD_RATED)
    except Exception:
        buglog.caught()
    bad = set()
    try:
        if market is not None:
            every = market.stats()
            for k in cand:
                sid = TEXT2SID.get(k)
                if not sid:
                    continue
                sts = [st for (b, s_), st in every.items() if s_ == sid or s_ in DUPS.get(sid, ())]
                if sts and all(st["decided"] and st["tier"] != "high" for st in sts):
                    bad.add(k)                       # your own data has enough listings and says it is NOT valuable
    except Exception:
        buglog.caught()
    COMMUNITY_DISAGREE.clear()
    COMMUNITY_DISAGREE.update(bad)
    COMMUNITY_ACTIVE.clear()
    COMMUNITY_ACTIVE.update(cand - bad)


def auto_impact(k):
    """The rule when YOU have set nothing: the built-in default, but a mod the data (or enough sharers) say is valuable becomes High."""
    if scoped(k):                                  # waystone / relic: only the shipped defaults (nothing is learned)
        return DEFAULT_RULES.get(k, "normal")
    d = default_impact(k)
    if d == "normal":
        li = learned_info(k)
        if (li and li["tier"] == "high") or k in COMMUNITY_ACTIVE:
            return "high"
    return d


def impact_key(k):
    v = RULES.get(k)
    return v if v in IMPACTS else auto_impact(k)


def impact_of(text):
    return impact_key(norm(text))


def impact_for(cat, text_or_key):
    """The rule for a mod of this category (waystone and relic rules are their own)."""
    return impact_key(rule_key(cat, norm(text_or_key)))


def migrate_scoped_rules(waystone_lines, relic_lines):
    """Once (2.6.0): rules set from Regex for waystone / relic mods were saved under the plain wording. Give them their
    own names. A wording that is also a tablet / jewel mod keeps its plain rule too (it belongs to that mod as well).
    -> how many were moved."""
    moved = 0
    for cat, lines in (("waystone", waystone_lines), ("relic", relic_lines)):
        for k in {norm(l) for l in lines}:
            if k in RULES and rule_key(cat, k) not in RULES:
                RULES[rule_key(cat, k)] = RULES[k]
                if k not in TABS and k not in JEWELS:
                    del RULES[k]
                moved += 1
    return moved


# ---- modlists.json (replaces tabs.txt + jewels.txt): every tablet and jewel mod, so the Mod rules pages can list them
#      all. Built from RePoE's export of the game files by tools/build_modlists.py:
#      {"version", "source", "game_version", "tablets": {"Abyss Tablet": {"Prefix": [...], "Suffix": [...], "Corrupted": [...]}},
#       "jewels": {"Ruby": {"Prefix", "Suffix", "Corrupted"}}}; mods keep the game's wording with (min—max) ranges.
#      Prefix / Suffix give a mod's kind; Corrupted mods have none. Any other key (e.g. "Desecrated") is not read:
#      those mods are always searched as 'Any'.
_RANGE = re.compile(r"\(-?\d+(?:\.\d+)?\s*[—–-]\s*-?\d+(?:\.\d+)?\)")
JEWEL_NAMES = ["Ruby", "Emerald", "Sapphire", "Diamond", "Time-Lost Ruby", "Time-Lost Emerald", "Time-Lost Sapphire", "Time-Lost Diamond"]
TAB_KINDS = {}      # normalized mod text -> {"Prefix", "Suffix"}
JEWEL_KINDS = {}    # normalized mod text -> {"Prefix", "Suffix"}


def load_modlists():
    """modlists.json -> (tablet mods, jewel mods), each {normalized mod text: [display text, {types it can roll on}]}.
    Tablet types are the first word ("Abyss"); jewel types the jewel's name. Fills TAB_KINDS / JEWEL_KINDS."""
    try:
        with open(P("modlists.json"), encoding="utf-8-sig") as f:
            data = json.load(f)
    except Exception:
        return {}, {}

    def read(pools, kinds, only, label):
        out = {}
        for name, secs in (pools or {}).items():
            if only is not None and name not in only:
                continue
            cur = label(name)
            for sec, kind in (("Prefix", "Prefix"), ("Suffix", "Suffix"), ("Corrupted", "")):
                for line in (secs or {}).get(sec) or []:
                    t = _RANGE.sub("#", line.strip())
                    if t:
                        out.setdefault(norm(t), [t, set()])[1].add(cur)
                        if kind:
                            kinds.setdefault(norm(t), set()).add(kind)
        return out
    return (read(data.get("tablets"), TAB_KINDS, None, lambda n: n.rsplit(" ", 1)[0]),
            read(data.get("jewels"), JEWEL_KINDS, JEWEL_NAMES, lambda n: n))


TABS, JEWELS = load_modlists()


def _canon(k):
    """One spelling for wordings that differ only in 'an additional' vs '# additional' and singular vs plural."""
    k = re.sub(r"\ban additional\b", "# additional", k)
    return hash_singular(k) or k


def migrate_rule_keys(d, save=None):
    """2.0 beta 12: the tablet / jewel lists now use the game's own wording (RePoE). Rules saved with the old website
    wording ('map contains # additional summoning circles') are moved to the new one ('... an additional summoning
    circle'), and cut-off old wordings ('#% increased armour break') to the one full wording they start."""
    known = set(TABS) | set(JEWELS)
    if not known:
        return 0
    canon = {}
    for k in known:
        canon.setdefault(_canon(k), k)
    moved = 0
    for k in list(d):
        if k in known:
            continue
        new = canon.get(_canon(k))
        if not new:
            longer = [n for n in known if n.startswith(k + " ")]
            new = longer[0] if len(longer) == 1 else None
        if new and new not in d:
            d[new] = d.pop(k)
            moved += 1
    if moved and save:
        save()
    return moved


def current_key(k):
    """An old-wording mod key -> today's (or k itself)."""
    d = {k: 1}
    migrate_rule_keys(d)
    return next(iter(d))


migrate_rule_keys(RULES, lambda: save_json("mod_rules.json", RULES))
migrate_rule_keys(DEFAULT_RULES)


def mod_cat(k, base=None):
    """'tablet' or 'jewel' for a normalized mod text (base = the item's base type, used when the lists don't know the mod)."""
    if k in JEWELS:
        return "jewel"
    if k in TABS:
        return "tablet"
    if base:
        return "jewel" if JEWEL_BASE.search(base) else "tablet"
    return "tablet"


DUPS = {}       # stat id -> every stat id with the same wording (trade site lists some mods twice)
OPTS = {}       # 2.74.1: stat id -> {wording with the option filled in: option id} - "Legacy of #" with Gold, ...


def search_sid(m, sid=None):
    """2.79.1: the id the trade site searches: a stat with a choice is "<id>|<option>" (Legacy of Quicksilver:
    explicit.stat_264262054|8)."""
    sid = sid or m["sid"]
    o = m.get("option")
    return sid if o is None or "|" in sid else f"{sid}|{o}"


def merge_dups(filters):
    """2.79.1: the same stat more than once with no roll (two Legacy of Quicksilver) -> one filter, Min = how many.
    3.3.0 owner: the same stat more than once WITH rolls (41% and 100% increased Energy Shield, one from a hybrid) ->
    one filter, the rolls added up - the trade site adds them up too, so two filters asked for an impossible item."""
    out, n, rolled = [], {}, {}
    for f in filters:
        k = f.get("id")
        v = f.get("value")
        if isinstance(v, dict) and set(v) <= {"min", "max"} and v:
            if k in rolled:
                g = rolled[k]["value"]
                for b in ("min", "max"):
                    g[b] = (g[b] + v[b]) if g.get(b) is not None and v.get(b) is not None else None
                rolled[k]["value"] = {b: x for b, x in g.items() if x is not None}
                continue
            f = dict(f, value=dict(v))
            rolled[k] = f
            out.append(f)
            continue
        if "value" not in f and k in n:
            n[k] += 1
            continue
        if "value" not in f:
            n[k] = 1
        out.append(f)
    for f in out:
        if "value" not in f and n.get(f.get("id"), 1) > 1:
            f["value"] = {"min": n[f["id"]]}
    return out


def option_for(sid, text):
    """2.74.1: a stat the trade site lists with a choice (Mageblood's "Legacy of #": Gold, Quicksilver ...) -> the
    option id for this line's wording, or None."""
    for i in DUPS.get(sid, [sid]):
        o = (OPTS.get(i) or {}).get(norm(text))
        if o is not None:
            return o
    try:                                    # 2.98.4 (feedback: a Mageblood couldn't be priced): the trade site's list
        from . import gamedata              # isn't loaded yet / didn't match - the game data's own choices
        want = norm(text)
        for st in gamedata.load().get("stats") or []:
            if sid in [i for ids in st["trade"].values() for i in ids]:
                if re.search(r"#%|[+-]#", st.get("ref") or ""):
                    return None             # 3.4.1 (Skysliver's "No Physical Damage" = -100%): a number's own wording,
                for mt in st.get("matchers") or []:     # not a choice - searched by its value like any number
                    if mt.get("value") is not None and norm(mt.get("string", "")) == want:
                        if "#" in mt.get("string", ""):
                            continue                # 2.103.4 (feedback): "Has # Charm Slot" = 1 is the one-slot
                        return int(mt["value"])     # wording of a number, not a choice - it takes a Min
    except Exception:
        buglog.caught()
    return None


def option_live(text, valid=None):
    """2.127.0 (feedback: a Mageblood's search had no Legacies): the trade site's own id and option for a wording with
    a choice ("Legacy of Gold"), found by the wording - for when the game data's id isn't on the trade site's list
    (a new league can change it). -> (id, option) or None."""
    want = norm(text)
    for sid, opts in OPTS.items():
        if want in opts and (not valid or sid in valid):
            return sid, opts[want]
    return None


# ---- what the trade site calls each stat, so a listing's mod lines can be compared with what we searched for
SIDTEXT = {}        # stat id -> normalized wording


TEXT2SID = {}       # normalized wording -> stat id (explicit if there is one)
