"""Trade-site searches and fetches for price checks, and checking listings really carry the mods.

Part of StashOfExile2. Split out of the single-file app in 1.37 (see the launcher's VERSION HISTORY)."""

import json
import re
import statistics
import threading
import time
from datetime import datetime
from . import buglog
from .config import AGE_OPTIONS, APP_VERSION, BASE, P, SETTINGS, STATUS_OPTIONS
from .net import call
from .rates import RATES
from .mods import DUPS, FLIP_PAIRS, impact_of, IMPACTS, merge_dups, norm, plural_wordings, search_sid, SIDTEXT, strip_markup, TEXT2SID, VAL, vfilter


# ------------------------------------------------------------------ trade searching
_search_cache, _fetch_cache = {}, {}


CACHE_SECS = 600          # a repeated identical search within 10 minutes is free; after that listings are re-checked


def _cached(cache, key):
    hit = cache.get(key)
    return hit[1] if hit and time.time() - hit[0] < CACHE_SECS else None


_uses_cache = {}


def uses_stat_id(table):
    """The trade site's '# Uses Remaining (Tablets)' stat, found by name in the downloaded stat list."""
    key = id(table)
    if key not in _uses_cache:
        cands = [(k, entry) for k, entry in table.items() if re.match(r"^#?\s*uses? remaining", k)]
        found = next((c for c in cands if "(tablets)" in c[0]), cands[0] if cands else None)
        sid = None
        if found:
            for g in ("implicit", "explicit", "enchant", "pseudo"):
                if g in found[1]:
                    sid = found[1][g]
                    break
            sid = sid or next(iter(found[1].values()))
        _uses_cache.clear()
        _uses_cache[key] = sid
    return _uses_cache[key]


def uses_filter(table, is_tablet, own_uses):
    """-> ([stat filter], label note). Tablets only; follows the 'Min uses' dropdown (default 10)."""
    if not is_tablet:                  # 1.35: always "at least 10 uses" for tablets (the dropdown is gone)
        return [], ""
    n = 10
    if not n:
        return [], ""
    sid = uses_stat_id(table or {})
    if not sid:
        return [], " · uses-remaining filter unavailable"
    return [{"id": sid, "value": {"min": n}}], f" · {n}+ uses"


def ov_key(mod):
    """2.97.1 (feedback: ticking the fractured lightning res ticked the rune's too): the name a tick on THIS item is
    saved under - the wording, plus where the line comes from when it isn't an affix (a rune's "+18% to Lightning
    Resistance" and a fractured "+37% to Lightning Resistance" are different lines)."""
    k = norm(mod["text"])
    kind = str(mod.get("kind") or "")
    if mod.get("twin"):                      # r237: a second mod with the same words has its own tick
        k = f"{k} #{mod['twin']}"
    return f"{kind.lower()}:{k}" if kind in ("Rune", "Implicit", "Enchant") else k


def cultivated(rec):
    """A unique whose copy marks a mod "{ Vaal Unique Modifier }": corruption changed it, so few others match it."""
    it = (rec or {}).get("item") or {}
    return it.get("rarity") == "Unique" and any("vaal" in (m.get("header") or ()) for m in it.get("mods") or [])


def mod_impact(rec, mod):
    """What this mod counts for on THIS item: your tick/star on the item first, else the global rule."""
    ov = (rec.get("ov") or {}).get(ov_key(mod))
    if ov in IMPACTS:
        return ov
    if mod.get("unknown"):                  # a jewel mod 1.0 removed, in a league that has only 1.0 jewels: never
        return "ignore"                     # searched unless you tick it (soe2/core/legacy_mods.py)
    if as_base(rec):                        # Item rarity Normal / Magic on a rare: its mods would find nothing
        return "ignore"
    if cultivated(rec) and mod.get("kind") not in ("Total", "Rune") and mod.get("sid"):
        return "normal"                     # r140 owner: a unique with Vaal-changed mods is searched by all its mods
    from .core.unique_rules import implicit_always
    if implicit_always(rec.get("item"), mod):
        return "high"                       # n20261206q owner: a runeforged Runeseeker's Call's implicit decides its price
    if mod.get("covered"):                  # gear (1.41): already counted in a total, or an implicit / rune - 3.3.0
        return "ignore"                     # owner: before a By roll letter too (the total is what's searched)
    rg = mod.get("roll_grade")              # owner: By roll in Rate Mods - this roll's group has its own letter
    if rg:                                  # (a tick on the item still wins)
        return "ignore" if rg == "ignore" else "high" if rg in ("S", "A") else "normal"
    if (rec.get("item") or {}).get("gear"):  # 2.96.0: your ▲ / ▼ for this gear class (or waystones)
        from .ratemods import key_for
        k = key_for(rec, mod)
        from .mods import RULES
        if k and RULES.get(k) in IMPACTS:
            return RULES[k]
    if mod.get("auto") in IMPACTS:          # 2.72.0: gear - filler and low-tier affixes left out
        return mod["auto"]
    if mod.get("kind") == "Total":          # gear totals (defenses, DPS, pseudo totals) are must-haves
        return "high"
    if (rec.get("item") or {}).get("gear"):
        return "normal"                     # 2.0: tablet / jewel rules are worded like gear mods but aren't about gear
    return impact_of(mod["text"])


def listing_rules():
    """-> (API status value, API 'listed within' value, max age in hours or None) from the two dropdowns."""
    status = dict(STATUS_OPTIONS).get(SETTINGS.get("status"), "securable")      # unknown -> Instant Buyout
    api_age, hours = next(((a, h) for lab, a, h in AGE_OPTIONS if lab == SETTINGS.get("age")), ("3days", 48))
    o = current_opts() or {}
    if o.get("listed"):                              # 3.3.0 owner: this item's own Listed choice, as on the site
        api = o["listed"]
        return status, (None if api == "any" else api), LISTED_HOURS.get(api)
    if o.get("age_any"):                             # 2.99.0: nothing listed lately - this search looks at any age
        return status, None, None
    wide = next(((a, h) for lab, a, h in AGE_OPTIONS if lab == o.get("age")), None)
    if wide and hours is not None and wide[1] > hours:   # owner (base widening): this item's listed-within window
        return status, wide[0], wide[1]                  # ("1 week") - only ever wider than the setting's
    return status, api_age, hours


def listed_ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except Exception:
        return time.time()          # can't read the date: keep the listing


# ---------------------------------------------------------------- 2.4.1: per-item search filters (the item panel)
# Set for the item being priced (engine.price_rec), on the pricing thread only. None = the usual searches.
#   status    securable (Instant Buyout) / available / online / any
#   currency  divine / exalted / chaos / exalted_divine (only listings priced in that)
#   corrupted any / yes / no
#   ilvl, quality, sockets   minimums (gear)          base   same (this base only) / class (any base of its class)
_OPTS = threading.local()
STATUS_CHOICES = [("Instant Buyout", "securable"), ("Instant Buyout and In Person", "available"),
                  ("In Person (Online)", "online"), ("Any", "any")]
# 3.3.0 owner: the trade site's Listed choices, word for word (r74: nothing else)
LISTED_CHOICES = [("Any Time", "any"), ("Up to an Hour Ago", "1hour"),
                  ("Up to 3 Hours Ago", "3hours"), ("Up to 12 Hours Ago", "12hours"), ("Up to a Day Ago", "1day"),
                  ("Up to 3 Days Ago", "3days"), ("Up to a Week Ago", "1week"), ("Up to 2 Weeks Ago", "2weeks"),
                  ("Up to 1 Month Ago", "1month"), ("Up to 2 Months Ago", "2months")]
LISTED_HOURS = {"any": None, "1hour": 1, "3hours": 3, "12hours": 12, "1day": 24, "3days": 72, "1week": 168,
                "2weeks": 336, "1month": 720, "2months": 1440}
# 3.3.0 owner r73: the trade site's Collapse Listings by Account - one listing per seller
COLLAPSE_CHOICES = [("No", None), ("Yes", "true")]


def listed_default():
    """The Listed choice every price check starts from: your last pick (an older "2 days" is the site's 3 days)."""
    api = next((a for lab, a, _h in AGE_OPTIONS if lab == SETTINGS.get("age")), "3days")
    return api or "any"


def listing_default_set(key, value):
    """Listed within or Listings picked on a price check card: every price check starts from your last pick, Bulk Pricing
    too. value: the trade site's own word for it."""
    from .config import save_json
    if key == "listed":
        SETTINGS["age"] = next((lab for lab, a, _h in reversed(AGE_OPTIONS) if a == (None if value == "any" else value)), SETTINGS["age"])
    elif key == "status":
        SETTINGS["status"] = next((lab for lab, v in STATUS_OPTIONS if v == value), SETTINGS["status"])
    else:
        return
    save_json("settings.json", SETTINGS)


def trade_filters(api_age):
    """The search's trade_filters part: the listed-within window and, when this item asks, one listing per seller."""
    f = {}
    if api_age:
        f["indexed"] = {"option": api_age}
    if (current_opts() or {}).get("collapse"):
        f["collapse"] = {"option": "true"}
    return {"filters": f} if f else None


# 2.79.2: "Exalted Orb Equivalent" = the trade site's default (no price option)
# Price check owner: Item rarity, as the trade site's own Type filters list it (its filter "rarity", read from the
# site's filter data: Any has no id). Default: the rarity of the item that was read (searchopts_page.default_opts).
RARITY_CHOICES = [("Any", None), ("Normal", "normal"), ("Magic", "magic"), ("Rare", "rare"), ("Unique", "unique"),
                  ("Unique (Foil)", "uniquefoil"), ("Any Non-Unique", "nonunique")]
RARITY_OF_ITEM = {"Normal": "normal", "Magic": "magic", "Rare": "rare", "Unique": "unique"}


GEAR_SINGLE = "Skipped: use a single price check"
SINGLE_SRC = ("pc", "fav", "ledger")     # a single price check, a Favorite, a Farming Strategies setup item


def bulk_gear(rec):
    """Owner, 8 Dec 2026: Bulk Pricing prices jewels, tablets, waystones, normal and magic bases, gems and
    socketables. Rare and unique gear is not searched there: its price needs a person choosing the mods."""
    it = (rec or {}).get("item") or {}
    if (rec or {}).get("src") in SINGLE_SRC or not it.get("gear") or it.get("waystone"):
        return False
    if it.get("gclass") in ("jewel", "tablet", "waystone") or str(it.get("class") or "").lower() in ("jewel", "jewels"):
        return False
    return it.get("rarity") in ("Rare", "Unique") and not as_base(rec)


def as_base(rec):
    """Is this gear item searched as a plain base? True when Item rarity is set to Normal or Magic below the item's
    own rarity. A rare's mods and totals can't be on a white or blue item, so none of them is searched unless
    ticked again by hand (rec["ov"]); the search is Base type, Item level and the boxes left ticked."""
    it = (rec or {}).get("item") or {}
    want = ((rec or {}).get("opts") or {}).get("rarity")
    own = it.get("rarity")
    return bool(it.get("gear") and not it.get("waystone") and own in ("Rare", "Magic")
                and want in ("normal", "magic") and want != RARITY_OF_ITEM[own])


# Owner: Priced in offers every currency the trade site's Buyout Price does (its filter data, trade_filters ›
# price, read 2026-11-17): the five most used first, then the rest in the site's order.
CURRENCY_CHOICES = [("Exalted Orb Equivalent", None), ("Divine Orbs", "divine"), ("Exalted Orbs", "exalted"),
                    ("Chaos Orbs", "chaos"), ("Exalted or Divine Orbs", "exalted_divine"),
                    ("Orbs of Augmentation", "aug"), ("Orbs of Transmutation", "transmute"), ("Regal Orbs", "regal"),
                    ("Vaal Orbs", "vaal"), ("Orbs of Alchemy", "alch"), ("Orbs of Annulment", "annul"),
                    ("Mirrors of Kalandra", "mirror")]


# 2.79.0: every filter the item panel offers - opts key, the trade site's group and name
NUM_OPTS = (("tier", "map_filters", "map_tier"),        # 2.103.2: a waystone's tier (feedback)
            ("ilvl", "type_filters", "ilvl"), ("quality", "type_filters", "quality"),
            ("sockets", "equipment_filters", "rune_sockets"), ("req_lvl", "req_filters", "lvl"),
            ("req_str", "req_filters", "str"), ("req_dex", "req_filters", "dex"), ("req_int", "req_filters", "int"),
            # owner decision C: the trade site's other filters that a copied item can have (off until ticked)
            ("aps", "equipment_filters", "aps"), ("crit", "equipment_filters", "crit"),
            ("dps", "equipment_filters", "dps"), ("reload", "equipment_filters", "reload_time"),
            ("block", "equipment_filters", "block"), ("spirit", "equipment_filters", "spirit"),
            ("ward", "equipment_filters", "ward"), ("gem_level", "misc_filters", "gem_level"),
            ("area_level", "misc_filters", "area_level"), ("stack", "misc_filters", "stack_size"))
MISC_OPTS = (("fractured", "fractured_item", False), ("desecrated", "desecrated", False),
             ("sanctified", "sanctified", False), ("mirrored", "mirrored", False), ("unidentified", "identified", True),
             ("twice_corrupted", "twice_corrupted", False), ("unrevealed", "veiled", False),
             ("crafted", "crafted", False), ("cultivated", "mutated", False), ("foreseeing", "foreseeing", False))

# Owner decision A: a copied item's flag (gamedata.copy_flags) -> the trade site's Miscellaneous filter. The item is
# compared with listings that have the same flag (Unidentified: the site's Identified = No); the card's toggle for
# it can switch that off (rec["opts"][flag] = "any").
FLAG_FILTERS = {"corrupted": "corrupted", "twice_corrupted": "twice_corrupted", "mirrored": "mirrored",
                "fractured": "fractured_item", "sanctified": "sanctified", "desecrated": "desecrated",
                "unrevealed": "veiled", "crafted": "crafted", "cultivated": "mutated", "unidentified": "identified"}


# 3.3.0 owner (a rule that got lost): fractured, desecrated and corrupted are shown on the card but searched as Any -
# a listing without them is still a fair price for yours. A white / blue base (searched as the base) keeps them.
ANY_FLAGS = frozenset({"corrupted", "fractured", "desecrated", "crafted"})   # 3.3.0 owner: crafted too


def flag_filters(flags, keep_all=False):
    """The item's flags -> {trade-site misc filter: {"option": ...}}: only listings with the same flags (not
    ANY_FLAGS, unless keep_all)."""
    return {FLAG_FILTERS[f]: {"option": "false" if f == "unidentified" else "true"}
            for f in sorted(flags or ()) if f in FLAG_FILTERS and (keep_all or f not in ANY_FLAGS)}


# Owner decision C: the trade site's own filter list (/data/filters, downloaded once a day with the other lists,
# engine._load_filters) -> {(group id, filter id): its text}. Empty until loaded: every filter the app knows is
# offered then.
FILTERS = {}


def set_trade_filters(data):
    """The /data/filters answer -> FILTERS (changed in place). Never raises."""
    try:
        out = {}
        for grp in (data or {}).get("result") or []:
            for f in grp.get("filters") or []:
                if f.get("id"):
                    out[(grp.get("id"), f["id"])] = f.get("text") or ""
        if out:
            FILTERS.clear()
            FILTERS.update(out)
    except Exception:
        buglog.caught()


def site_has(group, fid):
    """Does the trade site (still) offer this filter? True while its list isn't loaded."""
    return not FILTERS or (group, fid) in FILTERS


def use_opts(opts):
    _OPTS.v = dict(opts) if opts else None


def current_opts():
    return getattr(_OPTS, "v", None)


def apply_opts(query, item=None, opts=None):
    """Put this item's own search filters into a trade query (in place). -> the query."""
    o = opts if opts is not None else current_opts()
    if not o:
        return query
    flt = query.setdefault("filters", {})

    def put(group, key, val):
        g = flt.setdefault(group, {}).setdefault("filters", {})
        if val is None:
            g.pop(key, None)
            if not g:
                flt.pop(group, None)
        else:
            g[key] = val
    if o.get("age_any"):                       # 2.99.0: the retry with older listings (no "listed within")
        put("trade_filters", "indexed", None)
    if o.get("status") in dict((v, k) for k, v in STATUS_CHOICES):
        query["status"] = {"option": o["status"]}
    if "currency" in o:
        old = (flt.get("trade_filters") or {}).get("filters", {}).get("price") or {}
        put("trade_filters", "price", ({**{k: v for k, v in old.items() if k != "option"}, "option": o["currency"]}
                                       if o["currency"] else ({k: v for k, v in old.items() if k != "option"} or None)))
    if "rarity" in o and (o["rarity"] is None or o["rarity"] in dict((v, k) for k, v in RARITY_CHOICES)):
        put("type_filters", "rarity", {"option": o["rarity"]} if o["rarity"] else None)     # (Any: no filter)
    if o.get("corrupted") in ("any", "yes", "no"):
        put("misc_filters", "corrupted", None if o["corrupted"] == "any" else
            {"option": "true" if o["corrupted"] == "yes" else "false"})
    wt = re.match(r"Waystone \(Tier (\d+)\)$", str(query.get("type") or ""))
    if wt and "tier" in o:                     # 2.103.3 (feedback): the base name holds the tier, so a range other
        t, tv = int(wt.group(1)), o["tier"]    # than its own searches every waystone (the trade site's way)
        if not (isinstance(tv, dict) and tv.get("min") == t and tv.get("max") == t):
            query.pop("type", None)
            put("type_filters", "category", {"option": "map.waystone"})
    gem = bool((item or {}).get("rarity") == "Gem" or ((item or {}).get("search") or {}).get("gem")
               or "gem_level" in (flt.get("misc_filters") or {}).get("filters", {}))
    for key, group, name in NUM_OPTS:          # 2.79.0: a number (at least) or {"min", "max"}
        if key == "sockets" and gem:           # 2.130.1 (feedback: 5 gem sockets chose augmentable): a
            group, name = "misc_filters", "gem_sockets"     # gem's sockets are the trade site's Gem Sockets
            put("equipment_filters", "rune_sockets", None)
        if key in o:
            v = o[key]
            if isinstance(v, dict):
                v = {k: x for k, x in v.items() if k in ("min", "max") and x not in (None, "")}
                put(group, name, v or None)
            else:
                put(group, name, {"min": v} if v not in (None, "", 0) else None)
    for key, name, flip in MISC_OPTS:          # 2.79.0: Any / Yes / No (Unidentified is the trade site's "identified")
        if o.get(key) in ("yes", "no"):
            yes = (o[key] == "yes") != flip
            put("misc_filters", name, {"option": "true" if yes else "false"})
        elif o.get(key) == "any":
            put("misc_filters", name, None)
    if item is not None and o.get("base") in ("same", "class"):
        s = item.get("search") or {}
        if o["base"] == "same" and item.get("base"):
            query["type"] = item["base"]
            put("type_filters", "category", None)
        elif o["base"] == "class":
            # 2.120.1 (feedback: unticking Base type said "Any Belts" but the link still searched Heavy Belt): an item
            # searched on its own base has no category in its plan - take its class's from the game data
            cat = s.get("category")
            if not cat and item.get("gclass"):
                from . import gamedata
                cat = (gamedata.classes().get(item["gclass"]) or {}).get("trade")
            if cat:
                query.pop("type", None)
                put("type_filters", "category", {"option": cat})
    return query


_ONLY = threading.local()


class Built(Exception):
    """The search as it would be sent: the Trade Site button opens it in the browser, and nothing is searched."""

    def __init__(self, query):
        super().__init__("built")
        self.query = query


def built_by(fn):
    """fn up to its first search -> the query it built, or None when it came to no search. Nothing is sent."""
    _ONLY.on = True
    try:
        fn()
    except Built as b:
        return b.query
    finally:
        _ONLY.on = False
    return None


def building(query):
    if getattr(_ONLY, "on", False):
        raise Built(query)


def search_ids(league, base, filters, count_min, corrupted=None, rarity=None):
    """One trade search. Returns (total matches, first listing ids, query id). Same search twice = free.
    corrupted: True / False (corrupted only / uncorrupted only), None (either), or the item's flags (a set: only
    listings with the same flags - owner decision A)."""
    plain, extra = [], []
    for f in merge_dups(filters):                     # (two mods of one stat: their total)
        any_ = f.get("any")
        if any_ or f.get("own") and f["id"] in DUPS:
            f = {k: v for k, v in f.items() if k not in ("own", "any")}
            ids = list(dict.fromkeys(j for i in any_ or [f["id"]] for j in [i, *DUPS.get(i, ())]))
            extra.append({"type": "count", "value": {"min": 1}, "filters": [{**f, "id": i} for i in ids]})
            continue
        if f.get("own"):                              # 1.43: a count mod the trade site words in the singular
            f = {k: v for k, v in f.items() if k != "own"}
            extra.append({"type": "count", "value": {"min": 1}, "filters": [f]})
            continue
        ids = DUPS.get(f.get("id"))
        if ids and len(ids) > 1:                      # same wording under several ids: "at least 1 of these"
            extra.append({"type": "count", "value": {"min": 1},
                          "filters": [{**f, "id": i} for i in ids]})
        else:
            plain.append(f)
    plain = merge_dups(plain)                         # 2.79.1: the same stat twice -> Min 2
    if count_min is None:
        group = {"type": "and", "filters": plain}
    else:
        group = {"type": "count", "value": {"min": count_min}, "filters": plain}
    groups = ([group] if plain or not extra else []) + extra
    status, api_age, _hours = listing_rules()
    query = {"status": {"option": status}, "type": base, "stats": groups}
    flt = {}
    if isinstance(corrupted, (set, frozenset, list, tuple)):
        if flag_filters(corrupted):
            flt["misc_filters"] = {"filters": flag_filters(corrupted)}
    elif corrupted is not None:
        flt["misc_filters"] = {"filters": {"corrupted": {"option": "true" if corrupted else "false"}}}
    tf = trade_filters(api_age)
    if tf:
        flt["trade_filters"] = tf
    if rarity:                                        # 3.0.6: a tablet priced by its base - same rarity only
        flt["type_filters"] = {"filters": {"rarity": {"option": rarity}}}
    if flt:
        query["filters"] = flt
    apply_opts(query)                                 # 2.4.1: this item's own search filters
    building(query)
    key = league + json.dumps(query, sort_keys=True)
    hit = _cached(_search_cache, key)
    if hit is None:
        res = call("POST", f"{BASE}/search/poe2/{league}", json={"query": query, "sort": {"price": "asc"}})
        hit = (res.get("total", 0), res.get("result", [])[:10], res.get("id"))
        MORE_IDS[res.get("id")] = list(res.get("result", [])[10:100])  # 2.113.0 / r75: Show more, 10 a click
        _search_cache[key] = (time.time(), hit)
    return hit


LISTING_MOD_KEYS = ("explicitMods", "fracturedMods", "craftedMods", "desecratedMods")


def mod_lines(x):
    """One entry of a listing's explicitMods (etc.) -> [(text line, trade stat id or None)].
    2.18.0: since late October 2026 the trade site sends each mod as {"description": "15% increased ...",
    "hash": "stat.explicit.stat_57434274", "mods": {...}} instead of a plain string. Reading str() of that dict broke
    mod checks and the Mod book's learning (every line failed to match)."""
    if isinstance(x, dict):
        text = x.get("description") or x.get("text") or x.get("line") or ""
        h = str(x.get("hash") or "")
        sid = h[5:] if h.startswith("stat.") else (h or None)
        return [(l, sid) for l in str(text).split("\n") if l.strip()]
    if isinstance(x, (list, tuple)):
        return [p for v in x for p in mod_lines(v)]
    return [(l, None) for l in str(x).split("\n") if l.strip()]


RAW_LISTINGS = {}             # 2.80.0: listing id -> the trade site's own entry (item + listing), for Price Checks' cards
RAW_MAX = 400


def keep_raw(e):
    """2.80.0: remember a fetched listing as the trade site sent it (no extra request: Price Checks shows these)."""
    i = (e or {}).get("id")
    if not i:
        return
    RAW_LISTINGS[i] = e
    while len(RAW_LISTINGS) > RAW_MAX:
        RAW_LISTINGS.pop(next(iter(RAW_LISTINGS)))


def scrub_raw(e):
    """3.0.7: a fetched listing as it may be saved to session.json: no seller (account name, character), no whisper
    text or token, no stash - nothing that names a person. A copy; the one in memory is left as it is."""
    out = dict(e or {})
    lst = dict(out.get("listing") or {})
    for k in ("account", "whisper", "whisper_token", "stash", "method", "indexed_by", "seller"):
        lst.pop(k, None)
    out["listing"] = lst
    return out


LISTING_KEYS_LOGGED = []


def fetch_rich(qid, ids, max_hours=None):
    """One fetch call for up to 10 listings -> [{id, price, ts, mods}] cheapest first.
    mods = [(normalized text, [numbers])] straight from the listing, or None if the listing didn't say.
    Listings older than max_hours are dropped (the search already filters, this is the double-check)."""
    key = ("rich", qid, tuple(ids), max_hours)
    out = _cached(_fetch_cache, key)
    if out is None:
        out = []
        if ids:
            fetched = call("GET", f"{BASE}/fetch/{','.join(ids)}", params={"query": qid})
            cutoff = time.time() - max_hours * 3600 if max_hours else None
            for e in fetched["result"]:
                keep_raw(e)
                lst = (e or {}).get("listing") or {}
                if not LISTING_KEYS_LOGGED and lst:     # price check owner: which fields a listing has (names only,
                    LISTING_KEYS_LOGGED.append(1)       # once a session), so Copy whisper uses the site's real field
                    try:
                        from . import buglog
                        buglog.record("debug", "trade listing fields", ", ".join(sorted(str(k) for k in lst)))
                    except Exception:
                        pass
                p = lst.get("price")
                if not p:
                    continue
                ts = listed_ts(lst.get("indexed"))
                if cutoff is not None and ts < cutoff:
                    continue
                it = (e or {}).get("item") or {}
                lines, hsids, seen_any = [], [], False
                for k in LISTING_MOD_KEYS:
                    v = it.get(k)
                    if isinstance(v, list):
                        seen_any = True
                        for l, sid in mod_lines(v):
                            lines.append(l)
                            hsids.append(sid)
                mods = None
                if seen_any:
                    mods = [(norm(l), [float(m.group(1)) for m in VAL.finditer(strip_markup(l))]) for l in lines]
                out.append({"id": (e or {}).get("id"), "price": (p["amount"], p["currency"]), "ts": ts, "mods": mods,
                            "fields": None if mods is not None else sorted(it.keys())[:40],   # 2.0: for market_log.txt
                            # 2.4.0: what Top value shows for a listing
                            "name": " ".join(x for x in (strip_markup(str(it.get("name") or "")),
                                                         str(it.get("typeLine") or it.get("baseType") or "")) if x),
                            "text": [strip_markup(l) for l in lines], "qid": qid,
                            "seller": str((lst.get("account") or {}).get("name") or "").strip().lower(),   # 2.113.0
                            "hsids": hsids})                     # 2.18.0: the stat id the site gave, per line
        _fetch_cache[key] = (time.time(), out)
    return out


MORE_IDS = {}                 # 2.113.0: search id -> its listings 11-20 (fetched only when too few sellers)
MIN_SELLERS = 5


def more_ids(qid, start=0):
    """The search's next 10 listings after the first 10 (start: how many of those are already shown)."""
    return (MORE_IDS.get(qid) or [])[start:start + 10]


def collapse_sellers(rich):
    """2.113.0 (core, every search): one row per seller - their cheapest listing (rich is cheapest first), with how
    many times they listed it (r["times"]). Five copies from one seller no longer make up "the 5 cheapest".
    A listing without a seller name stays on its own. The trade site's entry remembers the count for the cards."""
    out, by = [], {}
    for r in rich:
        who = r.get("seller") or ""
        n = int(r.get("times") or 1)                  # (already put together once: its count carries over)
        if who and who in by:
            by[who]["times"] += n
            continue
        r = dict(r, times=n)
        if who:
            by[who] = r
        out.append(r)
    for r in out:
        e = RAW_LISTINGS.get(r.get("id"))
        if e is not None:
            e["_times"] = r["times"]
    return out


def fetch_prices(qid, ids, max_hours=None):
    """Same call, prices only: [(amount, currency)] cheapest first."""
    return [r["price"] for r in fetch_rich(qid, ids, max_hours)]


SITE_IDS = {}                                   # wording -> {kind: id}, the trade site's own list (r237)


def build_sidtext(table):
    SIDTEXT.clear()
    TEXT2SID.clear()
    SITE_IDS.clear()
    for k, groups in table.items():
        SITE_IDS[k] = dict(groups)
        for g, sid in groups.items():
            SIDTEXT[sid] = k
        TEXT2SID[k] = groups.get("explicit") or next(iter(groups.values()))
    for sid, ids in DUPS.items():
        if sid not in SIDTEXT:
            t = next((SIDTEXT[i] for i in ids if i in SIDTEXT), None)
            if t:
                SIDTEXT[sid] = t


def acceptable_texts(sid):
    t = SIDTEXT.get(sid)
    if not t:
        return None
    bare = re.sub(r" \((?:local|global|gold piles|jewel|jewellery|weapons|armour|flask|charm|tablets)\)$", "", t)      # game text
    out = {t, bare} | plural_wordings(t)             # (the site's own word for a kind of item isn't on the item) 1.43: "an additional time" is listed as "3 additional times"
    for a, b in FLIP_PAIRS:                         # a "reduced" mod is listed under the "increased" stat with a minus
        if re.search(rf"\b{b}\b", t):
            out.add(re.sub(rf"\b{b}\b", a, t, count=1))
        if re.search(rf"\b{a}\b", t):
            out.add(re.sub(rf"\b{a}\b", b, t, count=1))
    return out


_verify_logged = [0]


def verify_listings(rich, mods):
    """Keep only listings that really carry every mod we searched for.
    -> (kept listings, {"ok", "bad", "unknown", "unverifiable"})."""
    required = [(m["sid"], acc) for m, acc in ((m, acceptable_texts(m["sid"])) for m in mods if m.get("sid")) if acc]
    info = {"ok": 0, "bad": 0, "unknown": 0, "unverifiable": False}
    if not required:
        info["unknown"] = len(rich)
        return list(rich), info
    verdict = []
    for r in rich:
        if r["mods"] is None:
            verdict.append("unknown")
            continue
        lines, given = {t for t, _ in r["mods"]}, set(r.get("hsids") or [])   # 2.18.0: or the site's own stat id
        verdict.append("ok" if all(sid in given or any(a in lines for a in acc) for sid, acc in required) else "bad")
    info["ok"], info["bad"], info["unknown"] = verdict.count("ok"), verdict.count("bad"), verdict.count("unknown")
    if info["bad"] and not info["ok"]:
        # EVERY readable listing failed: far more likely that our reader is wrong than that every listing is - keep them
        info["unverifiable"] = True
        if _verify_logged[0] < 3:
            _verify_logged[0] += 1
            try:
                with open(P("verify_log.txt"), "a", encoding="utf-8") as f:
                    f.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} v{APP_VERSION}\nwe searched for: "
                            f"{[acc for _sid, acc in required]}\n")
                    for r in rich[:2]:
                        f.write(f"a listing says: {r['mods']}\n")
            except Exception:
                buglog.caught()
        return list(rich), info
    return [r for r, v in zip(rich, verdict) if v != "bad"], info


def _flt(m, with_roll=True):
    ids = [search_sid(m, i) for i in m.get("search_ids") or [m["sid"]]]
    f = {"id": ids[0]}
    if len(ids) > 1:                                  # A158: several stats with one wording: at least 1 of them
        f["any"] = ids
    if m.get("novalue"):                              # no number on the trade site's wording: its own "at least 1" group
        f["own"] = True
    vf = vfilter(m) if with_roll else None
    if vf:
        f["value"] = vf
    return f


FEW = 5          # under this many listings, the middle one says little: a buyer takes the cheapest real offer
CLUSTER = 2.5    # with enough listings: the cheapest ones within this factor of the cheapest real one


def _real(conv):
    """Sorted prices in divines, price-fixers left out: a listing under a fifth of the next one up (1 chaos before
    2 divine). Why not the middle: with 2, 5, 45 and 850 the middle throws out the real offers at 2 and 5.
    r140 owner (a junk crossbow priced 50 div from listings at 5 exalted and 50 div): a cheap listing is a
    price-fixer only when the two above it agree on a price - one dear listing is a seller asking too much, and the
    cheap one is the real offer."""
    conv = sorted(conv)
    while len(conv) >= 3 and conv[0] < conv[1] / 5 and conv[2] <= conv[1] * CLUSTER:
        conv = conv[1:]
    return conv


def instant_only():
    """True when this search takes Instant Buyout listings only, the item's own Status choice first."""
    st = (current_opts() or {}).get("status")
    if st not in dict((v, k) for k, v in STATUS_CHOICES):
        st = listing_rules()[0]
    return st == "securable"


def estimate(prices, league, instant=None):
    """The price, in divines, from the cheapest 5 listings (None if currencies can't be converted).
    3.3.0 owner (a 2-exalt Doom Cloak priced 25 div from listings at 2, 5, 45 and 850): the middle of a few listings
    far apart is no price. Price-fixers out first (_real); under FEW listings: the cheapest real one, because the
    listings that match beat your item on what was searched; otherwise the middle of the cheapest cluster.
    Instant Buyout searches keep every listing: only In Person listings can be priced to fool."""
    conv = [d for d in (RATES.to_div(a, c, league) for a, c in prices[:5]) if d is not None]
    if not conv:
        return None
    if instant is None:
        instant = instant_only()
    # r140 owner: an Instant Buyout listing sells at its price, so no cheap one is a price-fixer
    kept = sorted(conv) if instant else _real(conv)
    if len(conv) < FEW:
        return kept[0]
    near = [d for d in kept if d <= kept[0] * CLUSTER]
    return statistics.median(near)


def cheapest_real(prices, league):
    """2.41.0: the cheapest listing that isn't a price-fixer, in divines (_real)."""
    conv = [d for d in (RATES.to_div(a, c, league) for a, c in prices[:5]) if d is not None]
    return _real(conv)[0] if conv else None


def unconvertible(prices, league):
    """Currencies among the cheapest listings that we have no exchange rate for (those listings are left out of the price)."""
    return sorted({cur for amt, cur in prices[:5] if RATES.to_div(amt, cur, league) is None})


def ago(ts):
    sec = max(0, time.time() - ts)
    return f"{int(sec // 60)} min ago" if sec < 3600 else f"{int(sec // 3600)} h ago" if sec < 86400 else f"{int(sec // 86400)} d ago"
