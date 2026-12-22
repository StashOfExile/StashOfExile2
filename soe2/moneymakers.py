"""Money Makers (2.28.0): farming strats from the community, in one standard layout, and a simple run tracker.

Where strats come from (newest wins, by "revision"):
  1. moneymakers.json bundled with the app (built from the strats/ folder by tools/build_strats.py)
  2. the same file on GitHub main - fetched when the window opens (at most every 12 h) or with "Check for new strats",
     so a strat merged into the repo reaches everyone without a new release
  3. your own strats (my_strats.json in the data folder)
  4. 2.30.0: the Community board (board.py <-> board/, a Cloudflare Worker): players post, upvote and report;
     admins promote the best posts, which then join the Official list

The layout (SCHEMA 1) is documented in strats/README.md; validate() is the one place that checks it (the build tool
and the app use the same function). Nothing here touches the game or the trade site."""
import json
import os
import re
import time
import urllib.parse
from datetime import date

from .core import datafiles
from .config import APP_UA, APP_DIR, RESOURCE_DIR, P, load_json, save_json

SCHEMA = 2          # 2.29.0: category + type, tag groups, effort words (2.28.0 wrote 1 - migrate() converts it)
FILE = "moneymakers.json"
MINE = "my_strats.json"
RUNS = "money_runs.json"
REPO = "StashOfExile/StashOfExile2"
LIVE_URL = f"https://raw.githubusercontent.com/{REPO}/main/{datafiles.repo_path(FILE)}"
LIVE_EVERY = 12 * 3600

# ---- what a strat IS: one category and one type inside it (2.28.0: "Mapping > Breach" - the strat is Breach farming,
# done while mapping). Fixed lists, so every guide uses the same words and the browser can group them.
# 3.0.6 (this is for farming strategies only - not crafting, trading, flipping or vendor recipes): farming
# only - Mapping and Bossing. A strat of a category that was dropped (Crafting, Trading, Other) stays on disk as it is
# and doesn't show in Find (is_farming); nothing maps it to another category.
TAXONOMY = {
    "Mapping": ("Breach", "Delirium", "Ritual", "Expedition", "Abyss", "Essence", "Strongbox", "Rogue Exiles",
                "Shrines", "Overseer", "Temple", "Juiced mapping", "Alch & go"),
    "Bossing": ("Pinnacle bosses", "Map bosses", "Simulacrum", "Trial of the Sekhemas", "Trial of Chaos"),
}
CATEGORIES = tuple(TAXONOMY)


def is_farming(s):
    """A strat of one of today's categories (the rest stay on disk, out of Find)."""
    return s.get("category") in TAXONOMY and s.get("type") in TAXONOMY[s["category"]]
# ---- tags: everything else about it, in groups (checkboxes). The type above is the main thing; "Also uses" are the
# other mechanics in the same maps. Searching a tag finds both (Breach finds Mapping > Breach and strats that also
# use Breach).
TAG_GROUPS = {
    "Also uses": ("Abyss", "Breach", "Delirium", "Ritual", "Expedition", "Essence", "Strongbox", "Rogue Exiles",
                  "Shrines", "Overseer", "Temple"),
    "Map type": ("City", "Juiced maps", "Low-tier maps", "Campaign zones"),     # 3.0.6 (owner)
    "Budget": ("League start", "Low budget", "Mid budget", "High budget"),
    "Play style": ("SSF friendly", "Trade league", "Party play", "Hardcore safe"),
}
ALL_TAGS = tuple(t for g in TAG_GROUPS.values() for t in g) + ("example",)
# 2.78.0: what a strat farms in the endgame - pinnacles, bosses, map content - tags too (one tag system), ticked in the
# Strat Tracker's Atlas step and filtered by in the Content row. The lists ship in the shared strats file
# (strats/content.json -> moneymakers.json "content"), so a new league's content arrives without an app update.
CONTENT = {
    # 3.3.0 owner: every pinnacle fight in the boss list (bossdata.json) has its tag
    "Pinnacle & bosses": ("Arbiter of Ash", "Arbiter of Divinity", "Xesht (Breach)", "King in the Mists / Bodach",
                          "Olroth (Expedition)", "Simulacrum", "Raven Trickster",
                          "The Aberration", "It That Was Tul / Esh", "Vessel of Kulemak",
                          "Atziri (Vaal Temple)", "Citadel bosses", "Map bosses", "Trials (Sekhemas / Chaos)"),
    "Map content": ("Azmerian Wisps", "Viridian Wildwood", "Towers", "Unique maps", "Abyssal Fractures",
                    "Expedition logbooks"),
}
_CONTENT = {"key": None, "groups": None}


def content_groups():
    """-> {group: (tags)} - the shared file's (newest), else CONTENT."""
    paths = tuple(datafiles.candidates(FILE))
    key = tuple((p, os.path.getmtime(p)) for p in paths if os.path.isfile(p))
    if _CONTENT["key"] != key or _CONTENT["groups"] is None:
        c = shared().get("content")
        ok = isinstance(c, dict) and c and all(isinstance(v, list) and all(isinstance(x, str) for x in v)
                                               for v in c.values())
        _CONTENT.update(key=key, groups={g: tuple(v) for g, v in c.items()} if ok else dict(CONTENT))
    return _CONTENT["groups"]


def tag_groups():
    """Every tag group: TAG_GROUPS, then the content groups."""
    return {**TAG_GROUPS, **content_groups()}


def content_tags():
    return tuple(t for g in content_groups().values() for t in g)


def all_tags():
    return ALL_TAGS + content_tags()
UNITS = ("div", "ex", "chaos")
# ---- effort: two words, picked from a list (no numbers to type)
THINKING = {1: ("Autopilot", "the same every map, no decisions"),
            2: ("Easy", "a few simple choices"),
            3: ("Moderate", "some planning, a few mechanics together"),
            4: ("Hard", "constant decisions, crafting or trading know-how"),
            5: ("Big brain", "deep mechanics, market timing, risky calls")}
CLICKS = {"Chill": "slow pace, few pickups - easy on the hands",
          "Steady": "normal mapping: loot, a few stashes",
          "Busy": "lots of looting, opening and selling",
          "Frantic": "non-stop clicking: bulk crafting, juiced loot explosions"}
CLICK_BANDS = ((300, "Chill"), (900, "Steady"), (1800, "Busy"), (10 ** 9, "Frantic"))

REQUIRED = ("id", "name", "author", "updated", "patch", "category", "type", "summary", "thoughts_per_click",
            "clicks_per_hour", "steps")
LISTS = ("tags", "requirements", "tablets", "waystones", "atlas", "craft_steps", "setup", "steps", "loot", "tips",
         "risks")
ORDER = ("id", "name", "author", "updated", "patch", "league", "category", "type", "summary", "thoughts_per_click",
         "clicks_per_hour", "tags", "waystone_tiers", "est_cost", "est_profit",
         "requirements", "tablets", "waystones", "atlas", "masters", "atlas_trees", "genesis_tree", "craft_steps", "setup", "steps", "loot",
         "tips", "risks", "regex", "sources", "items", "ledger", "atlas_image")
# Quick tips (3.0.6: was the Lucrative Strats tab): one-liners
ONE_ORDER = ("id", "text", "author", "updated", "category", "type", "tags")


def thinking_word(n):
    return THINKING.get(n, ("?", ""))[0]


def type_text(s):
    """"Mapping > Breach"."""
    return f"{s.get('category', '')} › {s['type']}" if s.get("type") else s.get("category", "")


def click_band(n):
    """A number (older files, typed text) -> its band word; a band word stays as it is."""
    if n in CLICKS:
        return n
    try:
        n = int(float(str(n).replace(",", "")))
    except (TypeError, ValueError):
        return ""
    return next(name for top, name in CLICK_BANDS if n < top)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:60] or "strat"


def _amount(d):
    """{"low", "high", "unit"} / {"amount", "unit"} -> problems (empty = fine)."""
    out = []
    if d is None:
        return out
    if not isinstance(d, dict):
        return ["must be an object"]
    if d.get("unit", "div") not in UNITS:
        out.append(f"unit must be one of {', '.join(UNITS)}")
    for k in ("low", "high", "amount"):
        if k in d and d[k] is not None and not isinstance(d[k], (int, float)):
            out.append(f"{k} must be a number")
    if isinstance(d.get("low"), (int, float)) and isinstance(d.get("high"), (int, float)) and d["low"] > d["high"]:
        out.append("low is bigger than high")
    return out


def validate(s):
    """-> list of problems with one strat (empty = it follows the layout)."""
    if not isinstance(s, dict):
        return ["a strat must be an object"]
    out = [f"missing \"{k}\"" for k in REQUIRED if s.get(k) in (None, "", [])]
    if s.get("id") and s["id"] != slug(s["id"]):
        out.append("id: lower-case letters, digits and dashes only")
    if s.get("category") and s["category"] not in CATEGORIES:
        out.append(f"category must be one of {', '.join(CATEGORIES)}")
    elif s.get("type") and s["type"] not in TAXONOMY[s["category"]]:
        out.append(f"type for {s['category']} must be one of {', '.join(TAXONOMY[s['category']])}")
    tpc = s.get("thoughts_per_click")
    if tpc is not None and (not isinstance(tpc, int) or not 1 <= tpc <= 5):
        out.append("thoughts_per_click must be 1-5 (" + ", ".join(f"{k} {w}" for k, (w, _d) in THINKING.items()) + ")")
    cph = s.get("clicks_per_hour")
    if cph is not None and cph not in CLICKS:
        out.append(f"clicks_per_hour must be one of {', '.join(CLICKS)}")
    if s.get("updated") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(s["updated"])):
        out.append("updated must be YYYY-MM-DD")
    for k in LISTS:
        v = s.get(k)
        if v is not None and (not isinstance(v, list) or not all(isinstance(x, str) for x in v)):
            out.append(f"{k} must be a list of text lines")
    for k in ("est_profit", "est_cost"):
        out += [f"{k}: {p}" for p in _amount(s.get(k))]
    if isinstance(s.get("tags"), list):
        out += [f"tags: \"{x}\" is not in the tag list" for x in s["tags"] if x not in all_tags()]
    wt = s.get("waystone_tiers")
    if wt is not None:
        lo, hi = (wt.get("min"), wt.get("max")) if isinstance(wt, dict) else (None, None)
        if not all(isinstance(x, int) and 1 <= x <= 16 for x in (lo, hi)) or lo > hi:
            out.append("waystone_tiers must be {\"min\": 1-16, \"max\": 1-16} with min <= max")
    src = s.get("sources")
    if src is not None and (not isinstance(src, list) or not all(isinstance(x, dict) and x.get("url") for x in src)):
        out.append("sources must be a list of {\"title\", \"url\"}")
    it = s.get("items")                       # 2.46.0: what the strat runs, with the mods that matter (cost check)
    def _item_ok(x):                          # 2.85.0: the same checks as the board (a bad one broke the view)
        return (isinstance(x, dict) and isinstance(x.get("base"), str) and x["base"]
                and all(x.get(k) is None or (isinstance(x[k], int) and not isinstance(x[k], bool) and 1 <= x[k] <= lim)
                        for k, lim in (("count", 1000), ("lasts", 100)))
                and all(x.get(k) is None or (isinstance(x[k], list) and all(isinstance(m, str) for m in x[k]))
                        for k in ("key_mods", "mods"))                 # 3.0.6: mods = every line of the copy
                and (x.get("rarity") is None or isinstance(x["rarity"], str))
                and (x.get("est") is None or div_value(x["est"]) is not None))      # 3.4.1: the author's price
    if it is not None and (not isinstance(it, list) or not all(_item_ok(x) for x in it)):
        out.append("items must be a list of {\"kind\", \"base\", \"count\", \"lasts\", \"key_mods\", \"mods\"}")
    lg = s.get("league")                      # 3.0.6: the league it was made in (none: from its game version)
    if lg is not None and (not isinstance(lg, str) or not lg.strip() or len(lg) > 60):
        out.append("league: a league name, 60 characters at most")
    if s.get("masters") is not None and not masters_ok(s["masters"]):
        out.append(f"masters must be one master with up to {MASTER_PICKS} of its choices - " + ", ".join(MASTERS))
    if s.get("atlas_trees") is not None:
        from .core import atlastrees as AT
        if not AT.saved_ok(s["atlas_trees"]):
            out.append("atlas_trees must be {tree: [node id, ...]} for " + ", ".join(AT.TREES))
    if s.get("genesis_tree") is not None:
        from .core import genesistree as GT
        if not GT.saved_ok(s["genesis_tree"]):
            out.append(f"genesis_tree must be [node id, ...], {GT.MAX_IDS} at most")
    img = s.get("atlas_image")                # 2.78.0: a screenshot of the atlas (l: on this PC, b: on the board)
    if img is not None and not (isinstance(img, str) and re.fullmatch(r"(l:[A-Za-z0-9._-]{1,80}|b:[0-9a-f]{32})", img)):
        out.append("atlas_image must be \"b:<board image id>\" (or \"l:<file>\" on your PC)")
    lg = s.get("ledger")
    if lg is not None and (not isinstance(lg, dict) or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                                and k in LEDGER_FIELDS for k, v in lg.items())):
        out.append("ledger must be numbers: " + ", ".join(LEDGER_FIELDS))
    unknown = set(s) - set(ORDER) - {"origin"}
    if unknown:
        out.append("unknown field(s): " + ", ".join(sorted(unknown)))
    return out


def tidy(s):
    """The fields in the standard order (for files people read and diff)."""
    return {k: s[k] for k in ORDER if k in s and s[k] not in (None, "", [], {})}


def money_text(d, per=""):
    if not d:
        return "?"
    unit = d.get("unit", "div")
    if "amount" in d:
        return f"{d['amount']:g} {unit}" if isinstance(d.get("amount"), (int, float)) else "?"
    lo, hi = d.get("low"), d.get("high")
    if lo is None and hi is None:
        return "?"
    if lo is None or hi is None or lo == hi:
        return f"{(lo if hi is None else hi):g} {unit}{per}"
    return f"{lo:g}-{hi:g} {unit}{per}"


# ---------------------------------------------------------------- the strats
def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and isinstance(d.get("strats"), list) else None
    except Exception:
        return None


def _newness(d):
    return d.get("schema", 1), d.get("revision", 0)


def shared():
    """-> the newest copy of the community file (bundled or fetched), or an empty one. Strats in an older layout
    are converted (migrate)."""
    best = None
    for path in tuple(datafiles.candidates(FILE)):
        d = _read(path)
        if d and d.get("schema", 1) <= SCHEMA and (best is None or _newness(d) > _newness(best)):
            best = d
    best = best or {"schema": SCHEMA, "revision": 0, "strats": []}
    if best.get("schema", 1) < SCHEMA:
        best = dict(best, strats=[migrate(x) for x in best["strats"]])
    return best


# ---- 2.28.0 (schema 1) -> 2.29.0
_OLD_MECH_CATS = ("Breach", "Delirium", "Ritual", "Expedition", "Abyss")
_OLD_FARM = {"League start": "League start",
             "Juiced mapping": "Juiced maps", "Low-tier mapping": "Low-tier maps"}
def retag(s):
    """Tags from before 3.0.6 -> today's (migrations.STRAT_OLD_TAGS: Map type was Farm type; a dropped one goes;
    nothing else changes)."""
    from .migrations import STRAT_OLD_TAGS as OLD_TAGS
    tags = s.get("tags") if isinstance(s, dict) else None
    if not isinstance(tags, list) or not any(t in OLD_TAGS for t in tags):
        return s
    new = [OLD_TAGS.get(t, t) for t in tags]
    return dict(s, tags=list(dict.fromkeys(t for t in new if t)))


# 3.0.6: master choices the game renamed (owner checked in game) - a saved strat keeps its pick
# 1.0.0's patch notes: "Jado's Eastern Knowledge Atlas Master Option has been replaced with Secrets of the Azmeri."
CHOICE_RENAMED = {"Refined Formula": "Archaic Corruption", "Eastern Knowledge": "Secrets of the Azmeri"}
# What older apps still send, by master: the board takes these too (board/src/schema.json).
CHOICE_OLD = {"Jado's Spycraft": ("Eastern Knowledge",)}


def _renamed_choices(s):
    ms = s.get("masters")
    if not isinstance(ms, dict) or not any(c in CHOICE_RENAMED for v in ms.values() if isinstance(v, list) for c in v):
        return s
    return dict(s, masters={m: [CHOICE_RENAMED.get(c, c) for c in v] if isinstance(v, list) else v
                            for m, v in ms.items()})


def migrate(s):
    """A strat written by 2.28.0 -> the 2.29.0 layout: a mechanic category becomes Mapping > that mechanic,
    typed clicks become a band, profit / investment get their new names, free tags that match the tag list stay
    (others move into Tips so nothing is lost)."""
    if not isinstance(s, dict):
        return s
    s = _renamed_choices(s)
    if "type" in s and isinstance(s.get("clicks_per_hour"), str):
        s = retag(s)
        if any(isinstance(x, str) for x in s.get("sources") or []):      # (an older file's plain lines: a link is
            src = sources_of(s)                                           # a source, other words stay as a tip)
            s = dict(s, sources=[x for x in src if x["url"]],
                     tips=list(s.get("tips") or []) + [f"Source: {x['title']}" for x in src if not x["url"]])
        return s
    s = dict(retag(s))
    cat = s.get("category")
    if cat in _OLD_MECH_CATS:
        s["category"], s["type"] = "Mapping", cat
    elif cat in TAXONOMY:
        s.setdefault("type", {"Mapping": "Juiced mapping", "Bossing": "Map bosses"}[cat])
    # (any other category is left as it was: not a farming strat - kept on disk, not shown; 3.0.6)
    if not isinstance(s.get("clicks_per_hour"), str) or s["clicks_per_hour"] not in CLICKS:
        s["clicks_per_hour"] = click_band(s.get("clicks_per_hour", 600)) or "Steady"
    for old, new in (("profit_per_hour", "est_profit"), ("investment", "est_cost")):
        if old in s:
            s.setdefault(new, s.pop(old))
    tags, extra = [], []
    for t in list(s.get("tags") or []) + list(s.pop("mechanics", None) or []):
        (tags if t in all_tags() else extra).append(t)
    tags += [_OLD_FARM.get(f) or (retag({"tags": [f]})["tags"] or [None])[0]
             for f in s.pop("farm_types", None) or [] if f in _OLD_FARM or retag({"tags": [f]})["tags"] != [f]]
    tags = [t for t in tags if t]
    if s.pop("league_start", False):
        tags.append("League start")
    s["tags"] = list(dict.fromkeys(t for t in tags if t != s.get("type") or t == "example"))
    if extra:
        s["tips"] = list(s.get("tips") or []) + ["Tags: " + ", ".join(extra)]
    return {k: v for k, v in s.items() if k in ORDER or k == "origin"}


def mine():
    d = load_json(MINE, [])
    return [migrate(s) for s in d if isinstance(s, dict)] if isinstance(d, list) else []


def save_mine(items):
    save_json(MINE, [tidy(s) for s in items])


def all_strats():
    out = []
    for s in shared()["strats"]:
        s = migrate(s)                                    # (3.0.6: older tags - Map type)
        if not validate(s):
            out.append(dict(s, origin="example" if "example" in (s.get("tags") or []) else "community"))
    for s in mine():
        out.append(dict(s, origin="mine"))
    return out


MINE_ONE = "my_lucrative.json"


def oneliners():
    out = [dict(o, origin="community") for o in shared().get("oneliners") or [] if not validate_one(o)]
    d = load_json(MINE_ONE, [])
    out += [dict(o, origin="mine") for o in (d if isinstance(d, list) else []) if isinstance(o, dict)]
    return out


def mine_one():
    d = load_json(MINE_ONE, [])
    return [o for o in d if isinstance(o, dict)] if isinstance(d, list) else []


def save_mine_one(items):
    save_json(MINE_ONE, [tidy_one(o) for o in items])


def fetch_live(get=None, force=False, now=None):
    """Fetch the community file from GitHub. -> ("new", n strats) / ("same", n) / ("skip", "") / ("error", why).
    One small public download; nothing is sent about you."""
    from .config import SETTINGS
    now = now or time.time()
    if not force and now - float(SETTINGS.get("mm_checked", 0) or 0) < LIVE_EVERY:
        return "skip", ""
    if get is None:
        import requests
        get = requests.get
    try:
        r = get(LIVE_URL, headers={"User-Agent": APP_UA}, timeout=15)
        if r.status_code != 200:
            return "error", f"GitHub answered {r.status_code}."
        d = r.json()
    except Exception as e:
        return "error", f"Could not reach GitHub ({e.__class__.__name__})."
    SETTINGS["mm_checked"] = now
    if not isinstance(d, dict) or not isinstance(d.get("strats"), list):
        return "error", "The strats file on GitHub could not be read."
    if d.get("schema", 1) > SCHEMA:
        return "error", "New strats need a newer version of the app. Update it in Settings > About."
    have = shared()
    if _newness(d) <= _newness(have):
        return "same", len(have["strats"])
    save_json(FILE, d)
    return "new", len(d["strats"]) + len(d.get("oneliners") or [])


def validate_one(o):
    """A Quick tips one-liner -> problems."""
    if not isinstance(o, dict):
        return ["must be an object"]
    out = [f"missing \"{k}\"" for k in ("id", "text", "author") if not o.get(k)]
    if o.get("id") and o["id"] != slug(o["id"]):
        out.append("id: lower-case letters, digits and dashes only")
    if len(str(o.get("text", ""))) > 300:
        out.append("text: keep it to one line (300 characters at most)")
    out += [f"tags: \"{x}\" is not in the tag list" for x in o.get("tags") or [] if x not in all_tags()]
    if o.get("category") and o["category"] not in CATEGORIES:
        out.append("category is not in the list")
    elif o.get("type") and o["type"] not in TAXONOMY.get(o.get("category"), ()):
        out.append("type does not belong to that category")
    unknown = set(o) - set(ONE_ORDER) - {"origin"}
    if unknown:
        out.append("unknown field(s): " + ", ".join(sorted(unknown)))
    return out


def tidy_one(o):
    return {k: o[k] for k in ONE_ORDER if k in o and o[k] not in (None, "", [])}


def tiers_text(wt):
    if not wt:
        return ""
    return f"T{wt['min']}" if wt["min"] == wt["max"] else f"T{wt['min']}-{wt['max']}"


# ---------------------------------------------------------------- the .txt layout (opens in Notepad on any PC)
TXT_HEAD = "STASHOFEXILE2 STRAT 1"
# The labels below are the strat file format: changing one breaks every saved strat file
TXT_FIELDS = (("name", "Name"), ("id", "ID (empty = made from the name)"), ("author", "Author"),
              ("updated", "Updated (YYYY-MM-DD)"), ("patch", "Game version"),
              ("league", "League (empty = the league of its game version)"), ("summary", "Summary"),
              ("category", "Category"), ("type", "Type"), ("thoughts_per_click", "Thinking"),
              ("clicks_per_hour", "Clicks per hour"), ("waystone_tiers", "Waystone tiers (1-16, e.g. 14-16)"),
              ("est_cost", "Est. cost (div)"), ("est_profit", "Profit per hour (div, older strats - runs say it now)"),
              ("regex", "Stash regex"), ("tags", "Tags"),
              ("requirements", "Requirements"), ("tablets", "Tablets"), ("waystones", "Waystones"),
              ("atlas", "Atlas / master setup"), ("masters", "Atlas masters"), ("items", "Items (what a run uses)"),
              ("craft_steps", "Craft steps"), ("setup", "Other setup"),
              ("steps", "Steps"), ("loot", "Loot to sell"), ("tips", "Tips"), ("risks", "Risks"),
              ("sources", "Sources (links)"))
_LABEL2KEY = {re.sub(r"\s*\(.*\)$", "", lab).lower(): k for k, lab in TXT_FIELDS}
_LABEL2KEY["est. profit per hour"] = "est_profit"           # (files written before 3.0.6)


_NUM = r"-?(?:\d+(?:\.\d+)?|\.\d+)"              # (3.4.1: ".5" too)
_RANGE = re.compile(rf"^({_NUM})(?:(?:-|to|–)({_NUM}))?$")


def _num_range(text):
    """"5-10", "-3.2", "-3 - -1", "5 to 10" -> (low, high); "" -> None. 2.85.0: negative numbers work (a losing
    setup's profit) - "-3.2" used to fail."""
    t = str(text).replace(" ", "").replace(",", ".").lower()
    for u in ("divineorbs", "divineorb", "exaltedorbs", "exaltedorb", "chaosorbs", "chaosorb") + UNITS + (
            "divine", "divines", "exalted", "exalts", "chaos"):
        t = t.replace(u, "") if t.endswith(u) else t
    t = t.replace("/h", "").replace("/run", "")
    if not t:
        return None
    m = _RANGE.match(t)
    if not m:
        raise ValueError(text)
    lo, hi = float(m.group(1)), float(m.group(2) if m.group(2) is not None else m.group(1))
    return (lo, hi) if lo <= hi else (hi, lo)


def _unit_of(text, default="div"):
    t = str(text).lower()
    for word, u in (("chaos", "chaos"), ("ex", "ex"), ("div", "div")):
        if re.search(rf"\d\s*{word}|\b{word}", t):
            return u
    return default


LEDGER_WORDS = {"runs": "runs", "minutes": "minutes", "cost_per_run_div": "div cost / run", "loot_per_run_div": "div loot / run",
                "profit_per_run_div": "div profit / run", "div_per_hour": "div per hour"}


def ledger_text(lg):
    """2.85.0: the author's Strat Tracker numbers in words (they read "cost per rund")."""
    out = []
    for k, w in LEDGER_WORDS.items():
        v = lg.get(k) if isinstance(lg, dict) else None
        if isinstance(v, (int, float)):
            out.append(f"{v:g} {w}")
    return ", ".join(out)


def div_value(d):
    """A cost / profit -> divines (its middle for a range; ex and chaos at today's rates), or None."""
    if not isinstance(d, dict):
        return None
    nums = [d.get(k) for k in ("amount", "low", "high") if isinstance(d.get(k), (int, float))]
    if not nums:
        return None
    v = d["amount"] if isinstance(d.get("amount"), (int, float)) else sum(n for n in nums) / len(nums)
    unit = d.get("unit", "div")
    if unit == "div":
        return v
    try:
        from .rates import RATES
        per = RATES.value({"ex": "exalted", "chaos": "chaos"}.get(unit, unit))     # (no fetch: the rates in hand)
    except Exception:
        per = None
    if per is None:
        if unit not in ("ex", "chaos"):                         # r123: any currency; none without its rate
            return None
        per = {"ex": 1 / 100, "chaos": 1 / 200}.get(unit, 1)      # (rough, until the rates are in)
    return v * per


# ---------------------------------------------------------------- 3.0.6: Find / an opened strat (the numbers and how)
# Each strat's picture is the game's tablet for its mechanic (the trade site's art: pricecheck_page.TABLET_ICONS);
# anything else gets the generic tablet. No art (offline, never loaded): the word alone.
# 3.3.0 owner (the tablet on a mechanic's tile read as the tablet section's): each mechanic's own picture - an item of
# it from the trade site's list, or from the game's art (an "https:" link). Overseer and Rogue Exiles have none yet.
_ART = "https://raw.githubusercontent.com/repoe-fork/poe2/1905f2adc28e07848cb925605c24e2c8bbf82197/data/Art/"
# r80 owner: each mechanic shows an item he picked, from RePoE - the same place every item picture comes from
# (downloaded when shown, never shipped: ToS 7a). Overseer: its Precursor Tablet (no pick yet).
_I = _ART + "2DItems/"
MECH_ICON = {
    "Abyss": _I + "Currency/Abyss/PreservedCranium.png",                       # Preserved Cranium
    "Breach": _I + "Currency/Breach/Breachstone.png",                          # Breachstone
    "Delirium": _I + "Maps/DeliriumFragment.png",                              # Simulacrum
    "Expedition": _I + "Currency/Expedition2/ExpeditionLogbook5.png",          # Expedition Logbook
    "Overseer": _I + "Currency/PrecursorTablets/PrecursorTabletBoss.png",      # Overseer Tablet
    "Ritual": _I + "QuestItems/KingoftheMistHead.png",                         # Head of the King
    "Temple": _I + "Currency/IncursionCraftingOrbs/IncursionGreaterVaalOrb.png",   # Architect's Orb
    "Essence": _I + "Currency/Essence/CorruptedEssenceHysteria.png",           # Essence of Hysteria
    "Strongbox": _I + "Currency/Omens/VoodooOmens4Dark.png",                   # Omen of Secret Compartments
    "Shrines": _I + "Currency/Omens/VoodooOmens4Blue.png",                     # Omen of Answered Prayers
    "Rogue Exiles": _I + "Currency/Omens/VoodooOmens4Purple.png",              # Omen of Reinforcements
}
MECH_TABLET = {"Breach": "Breach Tablet", "Ritual": "Ritual Tablet", "Expedition": "Expedition Tablet",
               "Delirium": "Delirium Tablet", "Abyss": "Abyss Tablet", "Temple": "Temple Tablet",
               "Overseer": "Overseer Tablet"}
GENERIC_TABLET = "Irradiated Tablet"
BUDGETS = TAG_GROUPS["Budget"]


def mechanic(s):
    """The league mechanic a strat farms (its type, else one it also uses) - or None."""
    if s.get("type") in MECH_TABLET:
        return s["type"]
    return next((t for t in s.get("tags") or [] if t in MECH_TABLET), None)


def tablet_of(s):
    """The tablet whose picture stands for this strat."""
    return MECH_TABLET.get(mechanic(s)) or GENERIC_TABLET


def budget_of(s):
    return next((t for t in s.get("tags") or [] if t in BUDGETS), None)


def short_div(v):
    """2.35 -> "2.4", 0.43 -> "0.43", 12.2 -> "12" (divines, for the big numbers)."""
    if v is None:
        return "-"
    a = abs(v)
    t = f"{v:.0f}" if a >= 10 else f"{v:.1f}" if a >= 1 else f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if t in ("-0", "") else t


# ---------------------------------------------------------------- 3.0.6: New strat - the league, Atlas masters, copies
# A strat's league: its own "league" (New strat writes your league from Settings) or, for the shipped and older ones,
# the league of its game version (LEAGUE_VERSIONS - only versions the app knows for sure; unknown: "Game 0.4").
LEAGUE_VERSIONS = {"Forbidden Rites": "0.5.5"}
# 3.3.0 owner: every Path of Exile 2 league with its game version, for Game Search's Leagues. Newest last.
# (league, game version, the update it came with, started, ended or "")
LEAGUE_HISTORY = (
    ("Standard", "0.1.0", "Early Access", "2024-12-06", ""),
    ("Dawn of the Hunt", "0.2.0", "Dawn of the Hunt", "2025-04-04", "2025-08-26"),
    ("Rise of the Abyssal", "0.3.0", "The Third Edict", "2025-08-29", "2025-12-09"),
    ("Fate of the Vaal", "0.4.0", "The Last of the Druids", "2025-12-12", "2026-05-25"),
    ("Runes of Aldur", "0.5.0", "Return of the Ancients", "2026-05-29", ""),
    ("Forbidden Rites", "0.5.5", "Forbidden Rites event", "2026-09-04", "2026-12-11"),
    ("Conquerors of Wraeclast", "1.0.0", "1.0 Release", "2026-12-11", ""),
)



def league_history():
    """A95: LEAGUE_HISTORY and the leagues learned since from poe.ninja's list (soe2/online/leaguefetch.py), newest last."""
    try:
        from .core import leaguelist
        from .online import leaguefetch
        return leaguelist.history(LEAGUE_HISTORY, leaguefetch.saved())
    except Exception:
        from . import buglog
        buglog.caught()
        return LEAGUE_HISTORY

# A league's launch, unix seconds UTC, from GGG's announced start: Leaderboards counts nothing dated before it.
LEAGUE_STARTS = (
    ("Conquerors of Wraeclast", 1797015600),
    ("HC Conquerors of Wraeclast", 1797015600),
)
ALL_LEAGUES = "All leagues"
TAB_STRATS = "All Strats"                  # 3.3.0 owner: Farming Strategies' list tab (was Find)
_LEAGUE_HEAD = re.compile(r"^(hardcore|hc|ssf|solo self-found)\s+", re.I)


def draft_worth(s):
    """Is there anything in a new strat worth keeping as a draft? A name, a mechanic, a step, an item or loot."""
    return bool((s.get("name") or "").strip() or s.get("type") or s.get("steps") or s.get("items") or s.get("loot"))


def league_base(name):
    """"HC SSF Forbidden Rites (PL123)" -> "Forbidden Rites" (one league for its trade, hardcore and SSF sides)."""
    n = re.sub(r"\s*\(PL\d+\)\s*$", "", str(name or "").strip(), flags=re.I)
    while _LEAGUE_HEAD.match(n):
        n = _LEAGUE_HEAD.sub("", n, count=1)
    return n.strip()


def default_league(league, strats):
    """The League filter's start: your league when it has a farming strat, else All leagues, so a new league
    never opens on an empty list."""
    base = league_base(league)
    if base and any(is_farming(s) and league_of(s) == base for s in strats):
        return base
    return ALL_LEAGUES


def league_version(league):
    return LEAGUE_VERSIONS.get(league_base(league))


def league_text(league):
    """"Forbidden Rites" -> "Forbidden Rites · 0.5.5" (its game version when known)."""
    v = league_version(league)
    return f"{league_base(league)} · {v}" if v else league_base(league)


def league_of(s):
    """The league a strat is for (Find's League filter): its own, else its game version's, else "Game <version>"."""
    own = league_base(s.get("league")) if isinstance(s.get("league"), str) else ""
    if own:
        return own
    p = str(s.get("patch") or "").strip()
    for name, v in LEAGUE_VERSIONS.items():
        if re.match(re.escape(v) + r"(?![\d])", p):
            return name
    return f"Game {p}" if p and p != "?" else "Unknown game version"


# Atlas masters: the strat runs with ONE of the atlas' three masters, and up to 4 of its 12 choices. Shipped with the
# data model, like TAXONOMY; each master's choices in the game's order (its grid: 3 across, 4 down).
MASTER_PICKS = 4
MASTER_COLS = 3
MASTERS = {
    "Doryani's Science": ("Evolutionary Pressure", "Stitch the Flesh", "Archaic Corruption", "Disengaged Safeties",
                          "Improved Calibration", "Careful Procurement", "Mechanical Guardians", "Hidden Patterns",
                          "Volatile Connection", "Head of the Snake", "Dam the River", "Remnants of Greatness"),
    "Hilda's Hunting": ("Breeding Season", "Mighty Prey", "Scarred Lands", "Soul Eaters", "Dangerous Game",
                        "Will of the Draíocht", "Lethal Adaptation", "Call of the Spirits", "Ancient Inscriptions",
                        "Gutting and Skinning", "Claimed Territories", "Patient Battue"),
    "Jado's Spycraft": ("Unexpected Missions", "In the Wrong Hands", "Trove Seekers", "Mysterious Gifts",
                        "Secrets of the Azmeri", "Unforeseen Threats", "Partial Translations", "Long Days",
                        "Stolen Relics", "Ancient Activations", "Keen Appraisal", "Untold Histories"),
}


def masters_ok(ms):
    return isinstance(ms, dict) and len(ms) <= 1 and all(
        k in MASTERS and isinstance(v, list) and len(v) <= MASTER_PICKS and len(set(v)) == len(v)
        and all(x in MASTERS[k] for x in v) for k, v in ms.items())


_MASTER_TEXT = {"key": False, "data": {}}


def master_text(master, choice):
    """What an Atlas master's choice does - from atlasmasters.json (shipped with the app: {"masters": {master:
    {choice: {"text", "source"}}}}), or None when the file or the choice isn't there. Read once (again when the file
    changes)."""
    from .config import APP_DIR, RESOURCE_DIR, P
    from .core import datafiles                          # A118: data/ first, one list of places
    path = datafiles.path("atlasmasters.json")
    try:
        key = (path, os.path.getmtime(path)) if path else None
    except OSError:
        key = None
    if key != _MASTER_TEXT["key"]:
        data = {}
        if path:
            try:
                with open(path, encoding="utf-8-sig") as f:
                    data = (json.load(f) or {}).get("masters") or {}
            except Exception:
                data = {}
        _MASTER_TEXT.update(key=key, data=data if isinstance(data, dict) else {})
    hit = (_MASTER_TEXT["data"].get(master) or {}).get(choice)
    text = hit.get("text") if isinstance(hit, dict) else hit if isinstance(hit, str) else None
    return str(text).strip() or None if text else None


def master_of(ms):
    """-> (the strat's master or None, its picks)."""
    for k, v in (ms or {}).items():
        if v:
            return k, list(v)
    return None, []


def master_pick(ms, master, choice):
    """Tick / untick one choice -> (new masters, what happened): "on", "off", "full" (4 of 4 used: nothing) or
    "switch" (a choice of another master: the strat's master is that one now - the old picks are cleared)."""
    cur, picks = master_of(ms)
    if cur not in (None, master):
        return {master: [choice]}, "switch"
    if choice in picks:
        picks.remove(choice)
        what = "off"
    elif len(picks) >= MASTER_PICKS:
        return ({cur: picks} if cur else {}), "full"
    else:
        picks.append(choice)
        what = "on"
    return ({master: picks} if picks else {}), what


def masters_count(ms):
    return sum(len(v) for v in (ms or {}).values())


# Effort, as New strat asks it: three of the effort words (THINKING), kept as the layout's two fields (an older
# strat keeps its own values until you pick another)
EFFORTS = {"Easy": (2, "Steady"), "Moderate": (3, "Steady"), "Hard": (4, "Busy")}


def effort_of(s):
    n = s.get("thoughts_per_click")
    if not isinstance(n, int):
        return None
    return "Easy" if n <= 2 else "Moderate" if n == 3 else "Hard"


# New strat's chips for the Budget and Play style tags (the short word shown -> the tag)
BUDGET_CHIPS = (("League start", "League start"), ("Low", "Low budget"), ("Mid", "Mid budget"),
                ("High", "High budget"))
TABLETS_MAX = 4                               # in your map device: up to 4 tablets a map
TABLET_USES = 10                              # the trade search: tablets with at least this many uses left


def copied_card(text):
    """A copied tablet or waystone (Ctrl+Alt+C) -> New strat's card {"kind", "base", "name", "rarity", "uses", "tier",
    "mods": [every line], "ticked": [the lines that matter]} - or None for anything else. Nothing is ticked yet."""
    from . import waystone as WS
    from .mods import parse_item
    if WS.is_waystone_text(text):
        w = WS.parse_waystone(text)
        if not w:
            return None
        lines = [m["shown"] for m in w["mods"] if not (m.get("endgame") and not m.get("value"))]
        return {"kind": "waystone", "base": w["base"], "name": w["name"], "rarity": w["rarity"], "uses": None,
                "tier": w.get("tier"), "mods": lines, "ticked": []}
    u = unique_from_text(text)                          # 3.0.6: a unique tablet - by its name (fixed mods)
    if u:
        return unique_card(*u)
    it = parse_item(text)
    if not it or it.get("class") != "Tablet":
        return None
    return {"kind": "tablet", "base": it["base"], "name": it["name"], "rarity": it["rarity"], "uses": it.get("uses"),
            "tier": None, "mods": [m["shown"] for m in it["mods"]], "ticked": []}


_UNIQ = {"key": None, "out": {}}


def unique_tablets():
    """Every unique tablet the app knows -> {name: base}, from three lists put together: the game data's uniques on a
    tablet base, the trade site's item list (trade_items.json, downloaded once a day) and poe.ninja's UniqueTablets
    (the Wealth prices, wealth_prices.json - newer than the game data). Kept until one of the files changes."""
    from . import gamedata as GD
    from .config import P, load_json

    def stamp(name):
        try:
            return os.path.getmtime(P(name))
        except OSError:
            return None
    key = (stamp("trade_items.json"), stamp("wealth_prices.json"), stamp("gamedata.json"))
    if key == _UNIQ["key"] and _UNIQ["out"]:
        return dict(_UNIQ["out"])
    out = {}

    def add(name, base):
        name, base = str(name or "").strip(), str(base or "").strip()
        if name and base.endswith("Tablet") and name not in out:
            out[name] = base
    try:
        for name, bases in (GD.load().get("uniques") or {}).items():
            add(name, next((x for x in bases or [] if str(x).endswith("Tablet")), None))
    except Exception:
        pass
    try:
        GD.load_trade_items()
        for name, bases in (GD.TRADE_ITEMS.get("uniques") or {}).items():
            add(name, next((x for x in bases or [] if str(x).endswith("Tablet")), None))
    except Exception:
        pass
    try:
        part = ((load_json("wealth_prices.json", {}) or {}).get("parts") or {}).get("UniqueTablets") or {}
        for ln in part.get("lines") or []:
            if isinstance(ln, list) and len(ln) > 1:
                add(ln[0], ln[1] or "Tablet")
    except Exception:
        pass
    for name in GONE_TABLETS:
        out.pop(name, None)
    _UNIQ.update(key=key, out=dict(sorted(out.items())))
    return dict(_UNIQ["out"])


# 3.0.6: unique tablets the game no longer has - the game data snapshot still lists them
GONE_TABLETS = ("Forgotten By Time",)


def unique_from_text(text):
    """A copied unique tablet -> (name, base, uses) or None."""
    lines = [ln.strip() for ln in str(text or "").replace("\r", "").split("\n") if ln.strip()]
    if len(lines) < 4 or not lines[0].startswith("Item Class:") or "tablet" not in lines[0].lower():
        return None
    if lines[1] != "Rarity: Unique":
        return None
    name, base = lines[2], lines[3]
    if not base.endswith("Tablet"):                      # (a base the lists know better)
        base = unique_tablets().get(name) or base
    m = re.search(r"(\d+)\s+uses?\s+remaining", str(text), re.I)
    return name, base, int(m.group(1)) if m else None


def unique_card(name, base=None, uses=None):
    """A unique tablet's card: added by its name (its mods are fixed - nothing to tick)."""
    base = base or unique_tablets().get(name) or "Tablet"
    return {"kind": "tablet", "base": base, "name": name, "rarity": "Unique", "uses": uses, "tier": None,
            "mods": [], "ticked": [], "unique": True}


def sources_of(s):
    """A strat's sources as [{"title", "url"}] - also from an older file's plain lines ("url" empty when a line
    isn't a link)."""
    out = []
    for x in s.get("sources") or []:
        if isinstance(x, dict) and (x.get("url") or x.get("title")):
            out.append({"title": str(x.get("title") or x.get("url")), "url": str(x.get("url") or "")})
        elif isinstance(x, str) and x.strip():
            m = re.search(r"https?://\S+", x)
            out.append({"title": (re.sub(r"\s+", " ", x.replace(m.group(0), "")).strip(" -·,|") if m else x.strip())
                        or (m.group(0) if m else x), "url": m.group(0) if m else ""})
    return out


def card_item(card):
    """A card -> the strat's item (what a run uses; key_mods = the ticked lines, mods = all of them)."""
    it = {"kind": card["kind"], "base": card["base"], "count": max(1, int(card.get("count") or 1))}
    if card.get("name") and card["name"] != card["base"]:
        it["name"] = card["name"]
    if card["kind"] == "tablet" and isinstance(card.get("uses"), int) and card["uses"] > 1:
        it["lasts"] = min(100, card["uses"])
    ticked = [m for m in card.get("mods") or [] if m in (card.get("ticked") or [])]
    if ticked:
        it["key_mods"] = ticked
    if card.get("mods"):
        it["mods"] = list(card["mods"])
    if card.get("rarity"):
        it["rarity"] = card["rarity"]
    maxes = {k: v for k, v in (card.get("maxes") or {}).items() if k in ticked}
    if maxes:
        it["key_max"] = maxes                       # each ticked line's Max, kept on this PC only
    if isinstance(card.get("est"), dict):
        it["est"] = dict(card["est"])               # 3.4.1: the author's price for one
    return it


def item_card(it):
    """A strat's item -> its card (to edit it). Older items have no "mods": their ticked lines are all there is."""
    if it.get("kind") not in ("tablet", "waystone"):
        return None
    base = str(it.get("base") or "")
    m = re.search(r"Tier (\d+)", base)
    keys = list(it.get("key_mods") or [])
    mods = list(it.get("mods") or keys)
    mods += [k for k in keys if k not in mods]
    out = {"kind": it["kind"], "base": base, "name": it.get("name") or base, "rarity": it.get("rarity") or "",
           "uses": it.get("lasts") if it["kind"] == "tablet" else None, "tier": int(m.group(1)) if m else None,
           "mods": mods, "ticked": keys, "count": int(it.get("count") or 1)}
    if str(it.get("rarity") or "").lower() == "unique":
        out["unique"] = True
    if it.get("key_max"):
        out["maxes"] = dict(it["key_max"])
    if isinstance(it.get("est"), dict):
        out["est"] = dict(it["est"])
    return out


# New strat (3.0.6, mockup v2): the Map type chips (City adds a tablet slot) and the Bosses chips -> their tags
MAP_TYPE_CHIPS = (("Campaign zones", "Campaign zones"), ("City (+1 tablet slot)", "City"),
                  ("Juiced maps", "Juiced maps"), ("Low-tier maps", "Low-tier maps"))       # (r72: A to Z)
BOSS_CHIPS = tuple(sorted((                          # r72 owner: A to Z, left to right; Expedition's other bosses
    ("Map bosses", "Map bosses"), ("Simulacrum", "Simulacrum"), ("Citadel bosses", "Citadel bosses"),
    ("Xesht", "Xesht (Breach)"), ("King in the Mists", "King in the Mists / Bodach"),
    ("Olroth", "Olroth (Expedition)"), ("Medved", "Medved"), ("Vorana", "Vorana"),
    ("Uhtred", "Uhtred"), ("Arbiter of Ash", "Arbiter of Ash"),
    ("Vessel of Kulemak", "Vessel of Kulemak"), ("Atziri", "Atziri (Vaal Temple)"),
    ("Arbiter of Divinity", "Arbiter of Divinity"), ("Raven Trickster", "Raven Trickster"),
    ("The Aberration", "The Aberration"), ("It That Was Tul / Esh", "It That Was Tul / Esh")),
    key=lambda c: c[0].lower().removeprefix("the ")))
BOSS_TYPE = {"Map bosses": "Map bosses", "Simulacrum": "Simulacrum"}      # Bossing's type from its first boss
DEVICE_TABLETS = 3                                # tablets in your map device - a City has a 4th slot
_TABLET_TEXT = re.compile(r"(?:(\d+)\s*[×x]?\s+)?(" + "|".join(MECH_TABLET) + r")\b[^.,;]*?\btablets?\b", re.I)


def _tiers_words(wt):
    """{"min": 1, "max": 15} -> "Tier 1–15"."""
    if not isinstance(wt, dict):
        return ""
    return f"Tier {wt['min']}" if wt["min"] == wt["max"] else f"Tier {wt['min']}–{wt['max']}"


def hand_tablet_affixes(base):
    """A tablet type's (prefixes, suffixes) - what it can roll (modlists.json)."""
    from .config import P
    try:
        with open(P("modlists.json"), encoding="utf-8-sig") as f:
            secs = (json.load(f).get("tablets") or {}).get(base) or {}
    except Exception:
        secs = {}
    return list(dict.fromkeys(secs.get("Prefix") or [])), list(dict.fromkeys(secs.get("Suffix") or []))


def short_tag(t):
    """"Xesht (Breach)" -> "Xesht" (the Bosses chips' words), else the tag."""
    return next((w for w, tag in BOSS_CHIPS if tag == t), t)


def device_slots(s):
    """What goes in your map device, as slots -> [{"kind", "base", "word", "sub", "count", "item"}]: the waystone and
    one slot per tablet base (×N). From the strat's items; a strat with only text: its tablet lines ("3× Breach
    tablets", "Breach tablets") and its waystone tiers."""
    out, items = [], s.get("items") or []
    ways = [i for i in items if i.get("kind") == "waystone"]
    if ways:
        w = ways[0]
        m = re.search(r"Tier (\d+)", str(w.get("base") or ""))
        out.append({"kind": "waystone", "base": w.get("base") or "Waystone", "word": "Waystone",
                    "sub": f"Tier {m.group(1)}" if m else (_tiers_words(s.get("waystone_tiers")) or "any tier"),
                    "count": 1, "item": w})
    elif isinstance(s.get("waystone_tiers"), dict):
        wt = s["waystone_tiers"]
        out.append({"kind": "waystone", "base": f"Waystone (Tier {wt['max']})", "word": "Waystone",
                    "sub": _tiers_words(wt), "count": 1, "item": None})
    tabs = [i for i in items if i.get("kind") == "tablet"]
    if tabs:
        by = {}
        for it in tabs:
            uniq = str(it.get("rarity") or "").lower() == "unique" and it.get("name")
            by.setdefault((it["name"], it.get("base")) if uniq else (None, it.get("base") or "Tablet"), []).append(it)
        for (uname, base), its in by.items():
            n = sum(max(1, int(i.get("count") or 1)) for i in its)
            out.append({"kind": "tablet", "base": uname or base, "word": uname or base.replace(" Tablet", "") or
                        "Tablet", "sub": ("unique · " if uname else "") + f"{n} needed", "count": n, "item": its[0],
                        "fallback": (base if base in hand_tablet_types() else unique_tablets().get(uname) or base)
                        if uname else None})
    else:
        for line in s.get("tablets") or []:
            for m in _TABLET_TEXT.finditer(str(line)):
                mech = next(k for k in MECH_TABLET if k.lower() == m.group(2).lower())
                if any(o["word"] == mech for o in out):
                    continue
                n = int(m.group(1)) if m.group(1) else 1
                out.append({"kind": "tablet", "base": MECH_TABLET[mech], "word": mech, "sub": f"{n} needed",
                            "count": n, "item": None})
    return out


# 3.0.6 (owner): no waystone or tablet to copy? Fill a slot by hand - a waystone's tier and top numbers (the names the
# waystone parser reads, waystone.PROPS) and its mods (the Regex tool's waystone list); a tablet's type and mods (its
# Prefix / Suffix lists in modlists.json), each with an optional minimum. They feed Made for you and Cost per map
# like a copy.
def hand_props():
    """The waystone header numbers (waystone.WAYSTONE_HEADERS, named and searched as waystone.PROPS has them):
    Waystone Drop Chance, Pack Size, Item Rarity ... - each by its Endgame filter, at least your number."""
    from .waystone import PROPS, WAYSTONE_HEADERS
    return tuple(PROPS[k][1] for k in WAYSTONE_HEADERS if k in PROPS)


def _prop_line(name, v):
    """"Item Rarity", "30" -> "Item Rarity: +30%" (a count - Revives Available - has no %)."""
    return f"{name}: {v}" if name.lower().startswith("revives") else f"{name}: +{str(v).lstrip('+')}%"
_RANGE_TXT = re.compile(r"\((-?\d+(?:\.\d+)?)\s*[—–-]+\s*(-?\d+(?:\.\d+)?)\)")


def hand_tablet_types():
    """-> {"Breach Tablet": [mod line templates, prefixes then suffixes]} from modlists.json."""
    from .config import P
    try:
        with open(P("modlists.json"), encoding="utf-8-sig") as f:
            d = json.load(f).get("tablets") or {}
    except Exception:
        d = {}
    return {base: list(dict.fromkeys((secs or {}).get("Prefix", []) + (secs or {}).get("Suffix", [])))
            for base, secs in d.items()}


def hand_line(template, minimum=None):
    """A mod template ("(10—15)% increased Rarity", "#% more monster life") with your minimum (else its lowest)."""
    v = str(minimum).strip() if minimum not in (None, "") else None
    m = _RANGE_TXT.search(template)
    if m:
        return template[:m.start()] + (v or m.group(1)) + template[m.end():]
    return template.replace("#", v, 1) if v else template


def _num(v):
    """A typed number -> int or float, None when there is none."""
    try:
        f = float(str(v).replace(",", ".").strip().lstrip("+").rstrip("%"))
    except (TypeError, ValueError):
        return None
    return int(f) if f.is_integer() else f


def value_range(lo=None, hi=None):
    """A trade search's value for a number, the way Price Checks sends it: {"min": lo, "max": hi}, either may be left
    out. None when both are."""
    out = {}
    if lo is not None:
        out["min"] = lo
    if hi is not None:
        out["max"] = hi
    return out or None


def hand_card(kind, base=None, tier=None, props=None, mods=(), uses=10, props_max=None):
    """A slot filled by hand -> a card like a copy's, every line ticked because they're what matters. mods: the
    template, your Min and your Max, which may be left out. A Max goes in the card's "maxes", by its line."""
    maxes = {}

    def mod_line(m):
        t, lo, hi = (tuple(m) + (None, None))[:3]
        line = hand_line(t, lo)
        if _num(hi) is not None:
            maxes[line] = _num(hi)
        return line
    if kind == "waystone":
        lines = []
        for name in hand_props():
            v = str((props or {}).get(name) or "").strip()
            hi = _num((props_max or {}).get(name))
            if v or hi is not None:
                line = _prop_line(name, v or "0")
                lines.append(line)
                if hi is not None:
                    maxes[line] = hi
        lines += [mod_line(m) for m in mods]
        card = {"kind": "waystone", "base": f"Waystone (Tier {tier})", "name": f"Waystone (Tier {tier})",
                "rarity": "", "uses": None, "tier": tier, "mods": lines, "ticked": list(lines), "hand": True}
    else:
        lines = [mod_line(m) for m in mods]
        card = {"kind": "tablet", "base": base, "name": base, "rarity": "", "uses": uses, "tier": None,
                "mods": lines, "ticked": list(lines), "hand": True}
    if maxes:
        card["maxes"] = maxes
    return card


def unknown_fields(answer):
    """The top-level fields an older board names as unknown in its answer, "unknown field(s): a, b" -> {"a", "b"}."""
    m = re.search(r"unknown field\(s\): ([\w, ]+)", str(answer or ""))
    return {f.strip() for f in m.group(1).split(",") if f.strip()} if m else set()


def board_compat(data):
    """A strat for an older community board: without the league, the Atlas masters, the Atlas and Genesis tree
    nodes and the copies' other lines. An older board refuses fields it doesn't know."""
    out = {k: v for k, v in data.items() if k not in ("league", "masters", "atlas_trees", "genesis_tree")}
    if out.get("items"):
        out["items"] = [{k: v for k, v in it.items() if k not in ("mods", "rarity")} for it in out["items"]]
    return out


def made_for_you(kind, cards, league, sid_of=None, uses_sid=None):
    """Made for you: the stash search and the trade search for the copies' ticked mods ->
    {"regex", "url", "caption", "ticked"}. Tablets: their base (the one most of them share), each ticked mod the
    trade site knows (sid_of: line -> stat id) - all of them for one tablet, any of them for several - and at least
    TABLET_USES uses (uses_sid). A waystone: its tier and each ticked number (Endgame filters)."""
    cards = [c for c in cards if c]
    if not cards:
        return {"regex": "", "url": None, "caption": "", "ticked": 0}
    items = [card_item(c) for c in cards]
    if kind == "tablet" and len(cards) == 1 and cards[0].get("unique"):      # a unique: by its name
        c = cards[0]
        q = {"query": {"status": {"option": _status()}, "name": c["name"], "type": c["base"]}, "sort": {"price": "asc"}}
        return {"regex": f'"{c["name"].lower()}"', "query": q, "ticked": 0, "caption": f"{c['name']} · unique",
                "url": (f"https://www.pathofexile.com/trade2/search/poe2/{urllib.parse.quote(league or 'Standard')}"
                        f"?q=" + urllib.parse.quote(json.dumps(q, separators=(",", ":"))))}
    cards = [c for c in cards if not c.get("unique")]
    items = [card_item(c) for c in cards]
    if not cards:
        return {"regex": "", "url": None, "caption": "", "ticked": 0}
    ticked = sum(len(i.get("key_mods") or []) for i in items)
    rx = item_regex([i for i in items if i.get("key_mods")]) if ticked else ""
    word = f"{ticked} ticked mod{'s' if ticked != 1 else ''}"
    if kind == "waystone":
        c = cards[0]
        url = item_trade_link(league, items[0])
        return {"regex": rx, "url": url, "ticked": ticked,
                "caption": " · ".join(x for x in (f"Tier {c['tier']}" if c.get("tier") else "", word) if x)}
    bases = [c["base"] for c in cards]
    base = max(dict.fromkeys(bases), key=bases.count)
    lines = [m for i in items if i["base"] == base for m in i.get("key_mods") or []]
    maxes = {m: v for i in items if i["base"] == base for m, v in (i.get("key_max") or {}).items()}
    sids, mins, his = [], {}, {}
    for line in lines:
        try:
            sid = (sid_of or stat_id)(line)
        except Exception:
            sid = None
        if sid and sid not in sids:
            sids.append(sid)
            n = re.search(r"\d+(?:\.\d+)?", str(line))            # (its number: the search's minimum)
            if n:
                mins[sid] = float(n.group(0)) if "." in n.group(0) else int(n.group(0))
            if maxes.get(line) is not None:
                his[sid] = maxes[line]
    q = {"query": {"status": {"option": _status()}, "type": base}, "sort": {"price": "asc"}}
    groups = []
    if sids:
        several = len([i for i in items if i["base"] == base and i.get("key_mods")]) > 1
        flt = [dict({"id": s}, **({"value": value_range(mins.get(s), his.get(s))}
                                   if s in mins or s in his else {})) for s in sids]
        groups.append({"type": "count", "value": {"min": 1}, "filters": flt} if several
                      else {"type": "and", "filters": flt})
    if uses_sid:
        groups.append({"type": "and", "filters": [{"id": uses_sid, "value": {"min": TABLET_USES}}]})
    if groups:
        q["query"]["stats"] = groups
    url = (f"https://www.pathofexile.com/trade2/search/poe2/{urllib.parse.quote(league or 'Standard')}?q="
           + urllib.parse.quote(json.dumps(q, separators=(",", ":"))))
    bits = [word + (" (any of them)" if sids and len(groups) and groups[0]["type"] == "count" else ""), base]
    if uses_sid:
        bits.append(f"{TABLET_USES}+ uses")
    if lines and len(sids) < len(set(lines)):
        from .mods import TEXT2SID
        bits.append("the trade site's mod list isn't loaded yet" if sid_of is None and not TEXT2SID else
                    f"{len(set(lines)) - len(sids)} not on the trade site")
    return {"regex": rx, "url": url, "caption": " · ".join(bits), "ticked": ticked, "query": q}


def per_hour(s, mine=None):
    """What a strat makes an hour, in divines -> {"value", "low", "high", "how", "count"} or None.
    value: the middle of the author's estimate; low / high: its ends; mine: your Strat Tracker figures for it
    (ledger.figures) - only for the how and the "you" mark, never mixed into the value."""
    est = s.get("est_profit")
    v = div_value(est)
    if v is None:
        return None
    lo = div_value({"amount": est["low"], "unit": est.get("unit", "div")}) if isinstance(est.get("low"), (int, float)) else v
    hi = div_value({"amount": est["high"], "unit": est.get("unit", "div")}) if isinstance(est.get("high"), (int, float)) else v
    how = [f"The author's estimate: {money_text(est, ' an hour')}" + (f"; the middle is {short_div(v)} div." if lo != hi else ".")]
    lg = s.get("ledger") if isinstance(s.get("ledger"), dict) else {}
    runs = lg.get("runs")
    if isinstance(lg.get("div_per_hour"), (int, float)):
        how.append(f"Their Strat Tracker: {short_div(lg['div_per_hour'])} div an hour"
                   + (f" over {runs:g} runs." if isinstance(runs, (int, float)) else "."))
    score = (s.get("_post") or {}).get("score")
    if isinstance(score, int) and score > 0:
        how.append(f"▲ {score} found it useful.")
    you = (mine or {}).get("per_hour")
    if you is not None:
        how.append(f"◆ You: {short_div(you)} div an hour over {mine.get('runs', 0)} runs in your Strat Tracker.")
    count = f"{runs:g} runs" if isinstance(runs, (int, float)) else (f"▲ {score}" if isinstance(score, int) and score > 0
                                                                       else "estimate")
    from .core import stratparts as SP
    ok = SP.profit_verified(s, mine)                    # r191 owner: a typed number with no tracked runs says so
    if not ok:
        count = NOT_VERIFIED
    return {"value": v, "low": min(lo, hi), "high": max(lo, hi), "how": " ".join(how), "count": count, "you": you,
            "verified": ok}


NOT_VERIFIED = "Not verified"                           # r191 owner's words
PROFIT_PER_HOUR = "Profit Per Hour"                     # r191 owner's words: was Per Hour


def _item_label(it):
    kind = it.get("kind")
    if kind in ("waystone", "tablet"):
        return kind
    return str(it.get("name") or it.get("base") or "item").lower()


def exchange_price(name):
    """A Currency Exchange item's price in divines from the poe.ninja prices in hand for your league, or None.
    Nothing is fetched."""
    from .wealth import WPRICES
    return WPRICES.named(name)


def item_price(it, exchange=None):
    """One waystone, tablet or fragment's price -> divines or None, and True when it is poe.ninja's.
    r193 owner, step 8: a fragment is a Currency Exchange item, so it takes poe.ninja's exchange price when exchange
    knows it, else the author's. exchange: name -> divines or None, the prices in hand; nothing is fetched."""
    if it.get("kind") == "fragment" and exchange is not None and it.get("base"):
        try:
            v = exchange(str(it["base"]))
        except Exception:
            from . import buglog
            buglog.caught()
            v = None
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0:
            return float(v), True
    return div_value(it.get("est")), False


def run_cost(s, costs=None, exchange=None):
    """What one map costs, from the author's price for each item -> {"value", "sum", "how"} or None. 3.4.1 owner: the
    app searches nothing for a strat; each waystone, tablet and fragment carries its author's price ("est"), summed as
    "0.2 + 3 × 0.1 ÷ 10 uses" (a tablet's price is shared by its uses). Older strats: their one estimate (est_cost).
    exchange: item_price's, so a fragment counts at poe.ninja's price. costs: unused, kept so older callers work."""
    groups, total, ninja = [], 0.0, False          # [(label, price, lasts, count)]
    for it in s.get("items") or []:
        p, from_ninja = item_price(it, exchange)
        if p is None:
            continue
        ninja = ninja or from_ninja
        n, lasts = max(1, int(it.get("count") or 1)), max(1, int(it.get("lasts") or 1))
        total += p * n / lasts
        lab = _item_label(it)
        if lab == "tablet":
            mech = str(it.get("base") or "").replace(" Tablet", "").strip()
            lab = f"{mech} tablet" if mech and mech != "Tablet" else "tablet"
        elif it.get("kind") == "fragment":
            lab = str(it.get("base") or "fragment")
        g = next((g for g in groups if g[0] == lab and g[1] == p and g[2] == lasts), None)
        if g:
            g[3] += n
        else:
            groups.append([lab, p, lasts, n])
    if groups:
        short, long_ = [], []
        for lab, p, lasts, n in groups:
            per = f" ÷ {lasts} uses" if lasts > 1 else ""
            short.append((f"{n} × " if n > 1 else "") + short_div(p) + per)
            word = lab if n == 1 else (lab + "s" if lab.endswith("tablet") or lab == "waystone" else lab)
            long_.append((f"{n} {word}" if n > 1 else word[:1].upper() + word[1:]) + f" {short_div(p)}" + per)
        how = ", the author's prices; fragments at poe.ninja's price." if ninja else ", the author's prices."
        return {"value": total, "sum": " + ".join(short), "how": " + ".join(long_) + how}
    v = div_value(s.get("est_cost"))
    if v is None:
        return None
    return {"value": v, "sum": "the author's estimate", "how": "The author's estimate."}


# 3.4.1 owner: fragments for a strat. r193 owner, 10 Dec, from the game's own fragment list in 0.5.5: exactly these,
# in the game's groups and order. The Crisis Fragments are back; the Calamity Fragments are gone from the game.
# r193 owner, step 8, added 11 more. Each sits under the league mechanic its game file is filed under, by the name
# of that mechanic's own stash tab; the spelling is the game's, from cxnames.json.
DEVICE_FRAGMENTS = (
    ("Ultimatum Fragments", ("Cowardly Fate", "Deadly Fate", "Victorious Fate")),
    ("Pinnacle Fragments", ("Ancient Crisis Fragment", "Faded Crisis Fragment", "Weathered Crisis Fragment",
                            "Origin Cradle", "Origin Spark", "Origin Core", "Call of the Shadows")),
    ("Abyss", ("Kulemak's Invitation",)),
    ("Breach", ("Breachstone",)),
    ("Delirium", ("Simulacrum", "Raven's Reflection")),
    ("Expedition", ("Medved's Saga", "Vorana's Saga", "Uhtred's Saga", "Olroth's Saga", "The Triskelion Reforged")),
    ("Ritual", ("An Audience with the King", "Head of the King")),
)
# r191 owner: the game data still lists these, but they no longer reach the map device.
GONE_FRAGMENTS = ("Primary Calamity Fragment", "Secondary Calamity Fragment", "Tertiary Calamity Fragment")


def fragment_groups():
    """The fragments a strat can list, as the game groups them: ((group title, (names ...)), ...)."""
    return DEVICE_FRAGMENTS


def fragments():
    """Every fragment a strat can list, in the game's order."""
    return tuple(n for _title, names in DEVICE_FRAGMENTS for n in names if n not in GONE_FRAGMENTS)


def fragment_links(name, league):
    """A fragment -> stash search regex and None. r193 owner, step 8: fragments are Currency Exchange items, so they
    get no trade site link. league: unused, kept so callers read the same as the other items' links."""
    return f'"{name.lower()}"', None


def run_profit(s):
    """The author's profit a run (their Strat Tracker) -> {"value", "sum", "how"} or None."""
    lg = s.get("ledger") if isinstance(s.get("ledger"), dict) else {}
    p, loot, cost = lg.get("profit_per_run_div"), lg.get("loot_per_run_div"), lg.get("cost_per_run_div")
    if not isinstance(p, (int, float)) and isinstance(loot, (int, float)) and isinstance(cost, (int, float)):
        p = loot - cost
    if not isinstance(p, (int, float)):
        return None
    sm = f"loot {short_div(loot)} − cost {short_div(cost)}" if isinstance(loot, (int, float)) and \
        isinstance(cost, (int, float)) else "the author's Strat Tracker"
    runs = lg.get("runs")
    return {"value": p, "sum": sm, "how": "From the author's Strat Tracker" +
            (f": {runs:g} runs." if isinstance(runs, (int, float)) else ".")}


def run_time(s):
    """The author's average run (their Strat Tracker) -> {"secs", "sum", "how"} or None."""
    lg = s.get("ledger") if isinstance(s.get("ledger"), dict) else {}
    runs, mins = lg.get("runs"), lg.get("minutes")
    if not isinstance(runs, (int, float)) or not isinstance(mins, (int, float)) or runs <= 0:
        return None
    return {"secs": mins * 60 / runs, "sum": f"average of {runs:g} runs",
            "how": f"The author's Strat Tracker: {mins:g} minutes over {runs:g} runs."}


def mins_text(secs):
    secs = int(round(secs or 0))
    m, s = divmod(secs, 60)
    return f"{m} min {s} s" if m and s else f"{m} min" if m else f"{s} s"


def money_parse(text, single=False):
    """2.85.0: what you typed for a cost / profit -> the layout's object with its unit kept ("50 ex" stays ex - it
    used to become 50 div). single: one number becomes {"amount"} (a cost)."""
    rng = _num_range(text)
    if rng is None:
        return None
    unit = _unit_of(text)
    if single and rng[0] == rng[1]:
        return {"amount": rng[0], "unit": unit}
    return {"low": rng[0], "high": rng[1], "unit": unit}


def price_parse(text):
    """3.4.1: an item's price as typed ("2", "0.5 div", "50 ex", "1-2 div") -> the layout's object, or None for
    anything else (half-typed text is not an error)."""
    try:
        d = money_parse(text, single=True)
    except (ValueError, TypeError):
        return None
    return d if d and all(v >= 0 for k, v in d.items() if k != "unit") else None


def money_edit(d):
    """The layout's object -> what the editor / text / CSV show ("5-10 ex", "0.5 div"); "" for nothing."""
    if not isinstance(d, dict):
        return ""
    t = money_text(d)
    return "" if t == "?" else t


def to_text(s=None):
    """A strat (or, with None, the blank template) in the plain-text layout."""
    s = s or {}
    out = [TXT_HEAD,
           "# Farming Strategies strat - the standard layout. Lines starting with # are help: leave them or delete them.",
           "# One field per line (\"Field: value\"). Lists: one \"- item\" line per item under the field.",
           "# Checkboxes: put an x in the box, [x], for each one that applies (one in each [ ] group of Type,",
           "# Thinking and Clicks per hour; as many Tags as fit).",
           "# Needed: Name, Author, Summary, Category + Type, Thinking, Clicks per hour, Steps.",
           "# Atlas masters: ONE master - its \"- master: choice, choice\" line (up to 4 choices); leave the rest empty.",
           "# Items: one \"- kind | base | name | uses\" line per tablet or waystone, then a [x] line for each mod",
           "# that matters and a [ ] line for the rest.", ""]
    for key, label in TXT_FIELDS:
        v = s.get(key)
        if key == "category":
            continue                                         # (picked with its Type, below)
        if key == "type":
            out.append("Type (Category › Type):")
            for cat, types in TAXONOMY.items():
                for t in types:
                    on = s.get("category") == cat and v == t
                    out.append(f"[{'x' if on else ' '}] {cat} › {t}")
            out.append("")
        elif key == "thoughts_per_click":
            out.append(f"{label}:")
            out += [f"[{'x' if v == k else ' '}] {w} - {d}" for k, (w, d) in THINKING.items()]
            out.append("")
        elif key == "clicks_per_hour":
            out.append(f"{label}:")
            out += [f"[{'x' if v == w else ' '}] {w} - {d}" for w, d in CLICKS.items()]
            out.append("")
        elif key == "tags":
            for group, tags in tag_groups().items():
                out.append(f"Tags - {group}:")
                out += [f"[{'x' if t in (v or []) else ' '}] {t}" for t in tags]
                out.append("")
        elif key == "masters":
            out.append(f"{label}:")
            out += [f"- {m}: {', '.join((v or {}).get(m) or [])}".rstrip() for m in MASTERS]
            out.append("")
        elif key == "items":
            out.append(f"{label}:")
            for it in v or []:
                bits = [it.get("kind") or "item", it.get("base", ""), it.get("name") or it.get("base", "")]
                if int(it.get("count") or 1) > 1:
                    bits.append(f"×{int(it['count'])}")
                if int(it.get("lasts") or 1) > 1:
                    bits.append(f"{int(it['lasts'])} uses")
                if it.get("rarity"):
                    bits.append(it["rarity"])
                if money_edit(it.get("est")):                # 3.4.1: the author's price for one
                    bits.append("price " + money_edit(it["est"]))
                out.append("- " + " | ".join(bits))
                keys = it.get("key_mods") or []
                out += [f"[{'x' if m in keys else ' '}] {m}" for m in (it.get("mods") or keys)]
                out += [f"[x] {m}" for m in keys if m not in (it.get("mods") or keys)]
            if not v:
                out.append("- ")
            out.append("")
        elif key in LISTS or key == "sources":
            out.append(f"{label}:")
            items = [x.get("url", "") for x in v or []] if key == "sources" else v or []
            out += [f"- {x}" for x in items] or ["- "]
            out.append("")
        else:
            if key == "waystone_tiers":
                v = "" if not v else f"{v['min']}" if v["min"] == v["max"] else f"{v['min']}-{v['max']}"
            elif key in ("est_cost", "est_profit"):
                v = money_edit(v)
            elif key == "updated" and not v:
                v = date.today().isoformat()
            out.append(f"{label}: {'' if v is None else v}")
    return "\n".join(out) + "\n"


_WORD2THINK = {w.lower(): k for k, (w, _d) in THINKING.items()}


def from_text(text):
    """The plain-text layout -> a strat (check it with validate)."""
    s, cur = {}, None
    for raw in str(text).replace("\r", "").split("\n"):
        line = raw.strip()
        if not line or line.startswith("#") or line == TXT_HEAD:
            continue
        m = re.match(r"^\[( |x|X)\]\s*(.+)$", line)
        if m and cur == "items":                             # 3.0.6: a mod of the item above, [x] = it matters
            if s.get("items"):
                it = s["items"][-1]
                it.setdefault("mods", []).append(m.group(2).strip())
                if m.group(1).lower() == "x":
                    it.setdefault("key_mods", []).append(m.group(2).strip())
            continue
        if m and cur:
            if m.group(1).lower() != "x":
                continue
            opt = m.group(2).strip()
            word = opt.split(" - ")[0].strip()
            if cur == "type" and "›" in opt:
                s["category"], s["type"] = [x.strip() for x in opt.split("›", 1)]
            elif cur == "thoughts_per_click":
                s[cur] = _WORD2THINK.get(word.lower(), word)
            elif cur == "clicks_per_hour":
                s[cur] = word
            else:
                s.setdefault(cur, []).append(opt)
            continue
        if line.startswith("- ") or line == "-":
            item = line[1:].strip()
            if cur == "masters" and ":" in item:
                name, picks = item.split(":", 1)
                picks = [x.strip() for x in picks.split(",") if x.strip()]
                if picks:
                    s.setdefault("masters", {})[name.strip()] = picks
            elif cur == "items" and item:
                s.setdefault("items", []).append(_txt_item(item))
            elif cur and item:
                s.setdefault(cur, []).append(item)
            continue
        m = re.match(r"^([^:]{2,60}):\s*(.*)$", line)
        if not m:
            continue
        label, val = re.sub(r"\s*\(.*\)$", "", m.group(1).strip()).lower(), m.group(2).strip()
        key = "tags" if label.startswith("tags") else _LABEL2KEY.get(label)
        cur = key
        if not key or not val:
            continue
        if key == "thoughts_per_click":
            s[key] = _WORD2THINK.get(val.split(" - ")[0].strip().lower()) or (int(val) if val.isdigit() else val)
        elif key == "clicks_per_hour":
            s[key] = click_band(val.split(" - ")[0].strip()) or val
        elif key == "type" and "›" in val:
            s["category"], s["type"] = [x.strip() for x in val.split("›", 1)]
        elif key == "waystone_tiers":
            try:
                lo, hi = _num_range(val.lower().replace("t", ""))
                s[key] = {"min": int(lo), "max": int(hi)}
            except (TypeError, ValueError):
                s[key] = val
        elif key in ("est_cost", "est_profit"):
            try:
                s[key] = money_parse(val, single=key == "est_cost")
            except (TypeError, ValueError):
                s[key] = val
        elif key in LISTS or key == "sources":
            s.setdefault(key, []).append(val)
        else:
            s[key] = val
    if s.get("sources"):
        s["sources"] = [{"title": u, "url": u} for u in s["sources"] if u.startswith("http")]
    for it in s.get("items") or []:
        if it.get("mods") == it.get("key_mods"):             # (every line ticked, or an older item: no copy)
            it.pop("mods", None)
    if s.get("name") and not s.get("id"):
        s["id"] = slug(s["name"])
    return {k: v for k, v in s.items() if v not in (None, "", [], {})}


def _txt_item(line):
    """"tablet | Breach Tablet | Grim Charter | ×4 | 10 uses | Rare" -> an item."""
    bits = [b.strip() for b in line.split("|")]
    it = {"kind": bits[0].lower() if bits[0].lower() in ("tablet", "waystone", "fragment", "other", "item") else "item",
          "base": bits[1] if len(bits) > 1 else bits[0]}
    if len(bits) > 2 and bits[2] and bits[2] != it["base"]:
        it["name"] = bits[2]
    for b in bits[3:]:
        n = re.match(r"^[×x]\s*(\d+)$", b) or re.match(r"^(\d+)\s*[×x]$", b)
        u = re.match(r"^(\d+)\s+uses?$", b, re.I)
        pr = re.match(r"^price\s+(.+)$", b, re.I)
        if pr:
            est = price_parse(pr.group(1))
            if est:
                it["est"] = est
        elif n:
            it["count"] = max(1, min(1000, int(n.group(1))))
        elif u:
            it["lasts"] = max(1, min(100, int(u.group(1))))
        elif b:
            it["rarity"] = b
    it.setdefault("count", 1)
    return it


def new_strat(**kw):
    s = {"id": "", "name": "", "author": "me", "updated": date.today().isoformat(), "patch": "", "category": "Mapping",
         "type": "Breach", "summary": "", "thoughts_per_click": 2, "clicks_per_hour": "Steady", "steps": []}
    s.update(kw)
    s["id"] = slug(s["id"] or ("my-" + s["name"]))
    return s


# ---------------------------------------------------------------- the run tracker
def runs():
    d = load_json(RUNS, [])
    return [r for r in d if isinstance(r, dict) and "start" in r and "end" in r] if isinstance(d, list) else []


def stats(items, strat=None):
    """-> {"runs", "avg_secs", "per_hour", "profit", "profit_known", "profit_per_hour"} for one strat (or all)."""
    rs = [r for r in items if strat is None or r.get("strat") == strat]
    secs = sum(max(0.0, r["end"] - r["start"]) for r in rs)
    priced = [r for r in rs if isinstance(r.get("profit"), (int, float))]
    psecs = sum(max(0.0, r["end"] - r["start"]) for r in priced)
    profit = sum(r["profit"] for r in priced)
    return {"runs": len(rs), "secs": secs, "avg_secs": secs / len(rs) if rs else 0,
            "per_hour": len(rs) * 3600 / secs if secs else 0, "profit": profit, "profit_known": len(priced),
            "profit_per_hour": profit * 3600 / psecs if psecs else None}


# ---------------------------------------------------------------- Craft Helper (tablets: the advice)
# 2.123.0: the types and steps live in crafthelper.KINDS (one table per kind: tablets, jewels)
from .crafthelper import KINDS as _CRAFT     # noqa: E402
TABLET_TYPES = _CRAFT["tablet"]["types"]
TABLET_FLOW = _CRAFT["tablet"]["flow"]


def tablet_rarity(text):
    m = re.search(r"^Rarity:\s*(\w+)", str(text), re.M)
    return (m.group(1) if m else "").capitalize()


def tablet_advice(rarity, n_mods, n_good):
    """What to do next with a tablet, following TABLET_FLOW."""
    rarity = (rarity or "").capitalize()
    if rarity == "Normal" or (not rarity and n_mods == 0):
        return "White tablet: Orb of Transmutation, then Orb of Augmentation."
    if rarity == "Magic":
        if n_mods < 2:
            return "One mod so far: Orb of Augmentation for the second."
        if n_good >= 2:
            return "Both mods are good: Regal Orb, then Exalted Orb."
        if n_good == 1:
            return ("One good mod: your call - Regal + Exalt if that mod is rated S - see its rating below, "
                    "otherwise treat it as 2 bad mods: reforge it, or Orb of Alchemy.")
        return "Both mods are bad: reforge it, or Orb of Alchemy."
    if rarity == "Rare":
        if n_good == 0 and n_mods >= 4:
            return "4 junk mods: don't sell it - keep it to reforge."
        if n_good == 0:
            return "No good mods yet: Exalted Orb for another, or keep it to reforge."
        if n_mods < 4:
            return f"{n_good} good mod{'s' if n_good > 1 else ''}: Exalted Orb to fill it, then price it."
        return f"{n_good} good mod{'s' if n_good > 1 else ''}: worth pricing - press your price check key on it."
    return "Copy a tablet in game (Ctrl+C), click the check box and press Ctrl+V."


def _status():
    """2.84.0 (feedback: price checks should only check Instant Buyout unless the user selects in-person):
    the seller setting from Settings (Instant Buyout by default)."""
    from .trade import listing_rules
    return listing_rules()[0]


def trade_link(league, sid=None, base=None):
    """A trade-site search for tablets with this mod (to check its price), cheapest first."""
    q = {"query": {"status": {"option": _status()}}, "sort": {"price": "asc"}}
    if base:
        q["query"]["type"] = base
    if sid:
        q["query"]["stats"] = [{"type": "and", "filters": [{"id": sid}]}]
    return (f"https://www.pathofexile.com/trade2/search/poe2/{urllib.parse.quote(league or 'Standard')}?q="
            + urllib.parse.quote(json.dumps(q, separators=(",", ":"))))


def item_trade_link(league, item):
    """2.78.0: a strat's item (its base and ★ mods) -> a trade-site search for it, cheapest first: the base, and each
    ★ mod the trade site knows (with its number as the minimum). 2.84.0: a waystone's numbers (Monster Rarity: +103%)
    are the trade site's Endgame filters, with its tier."""
    q = {"query": {"status": {"option": _status()}}, "sort": {"price": "asc"}}
    if item.get("base"):
        q["query"]["type"] = item["base"]
    filters = []
    wp = waystone_props(item)
    if wp is not None:
        tier, props = wp
        his = waystone_maxes(item)
        mp = {fid: value_range(v, his.get(fid)) for fid, _ro, v in props}
        if tier:
            mp["map_tier"] = {"min": tier, "max": tier}
        if mp:
            q["query"]["filters"] = {"map_filters": {"filters": mp}}
    for line in ([] if wp is not None else item.get("key_mods") or []):
        sid = stat_id(line)
        if not sid or any(f["id"] == sid for f in filters):
            continue
        f = {"id": sid}
        n = re.search(r"[-+]?\d+(?:\.\d+)?", line)
        v = value_range(_num(n.group(0)) if n else None, (item.get("key_max") or {}).get(line))
        if v:
            f["value"] = v
        filters.append(f)
    if filters:
        q["query"]["stats"] = [{"type": "and", "filters": filters}]
    return (f"https://www.pathofexile.com/trade2/search/poe2/{urllib.parse.quote(league or 'Standard')}?q="
            + urllib.parse.quote(json.dumps(q, separators=(",", ":"))))


WAYSTONE_REGEX = {"map_iir": "item_rarity", "map_bonus": "drop_chance", "map_packsize": "pack_size",
                  "map_rare_monsters": "monster_rarity", "map_magic_monsters": "effectiveness"}


def waystone_props(item):
    """2.84.0: a waystone item -> (tier or None, [(trade filter id, regex option or None, value)]) from its ★ lines
    ("Monster Rarity: +103%"); None for anything else."""
    base = str(item.get("base") or "")
    if item.get("kind") != "waystone" and "waystone" not in base.lower():
        return None
    m = re.search(r"Tier (\d+)", base)
    tier = int(m.group(1)) if m else None
    out = [(fid, ro, v) for fid, ro, v, _line in _waystone_lines(item)]
    return tier, out


def _waystone_lines(item):
    """A waystone item's numbered lines -> [(trade filter id, regex option or None, value, the line)]."""
    from .waystone import PROPS
    out = []
    for line in item.get("key_mods") or []:
        mm = re.match(r"^\s*([A-Za-z ]+?)\s*:?\s*([+-]?\d+(?:\.\d+)?)%?", str(line).replace("★", "").strip())
        if not mm:
            continue
        key = mm.group(1).strip().lower()           # the line's own words, or the short name it is shown by
        hit = PROPS.get(key) or next((v for v in PROPS.values() if v[1].lower() == key), None)
        if hit:
            v = float(mm.group(2))
            out.append((hit[0], WAYSTONE_REGEX.get(hit[0]), int(v) if v.is_integer() else v, line))
    return out


def waystone_maxes(item):
    """A waystone item's Max per trade filter id, from the strat's key_max."""
    his = item.get("key_max") or {}
    return {fid: his[line] for fid, _ro, _v, line in _waystone_lines(item) if his.get(line) is not None}


def item_regex(items):
    """2.78.0: a stash / vendor search for these items' ★ mods (one item: all of its mods; several: any of them).
    Mods the Regex tool knows use its short terms; others are searched by their words. -> text or ''."""
    from . import regex as R
    if not items:
        return ""
    kinds = {i.get("kind") for i in items}
    kind = kinds.pop() if len(kinds) == 1 and next(iter(kinds)) in R.KINDS else "tablet"   # (3.3.0: gear, jewels too)
    lines = [l for i in items for l in i.get("key_mods") or []]
    if not lines:
        return ""
    if kind == "waystone" and len(items) == 1:                 # 2.84.0: its numbers and tier (not their words)
        tier, props = waystone_props(items[0]) or (None, [])
        opts = {ro: int(v) for _f, ro, v in props if ro}
        if tier:
            opts.update(tier_min=tier, tier_max=tier)
        if opts:
            try:
                out, _notes = R.build("waystone", [], [], options=opts)
            except Exception:
                out = ""
            if out:
                return out
    want = {}                                                   # 2.84.0: each mod at least the item's number
    for line in lines:
        n = re.search(r"\d+(?:\.\d+)?", str(line))
        for x in R.matching_mods(kind, line):
            v = int(float(n.group(0))) if n and len(items) == 1 else None
            want.setdefault(x, v)
    ids = list(want)
    if ids:
        try:
            out, _notes = R.build(kind, [(x, want[x]) for x in ids], [], len(items) == 1, {})
        except Exception:
            out = ""
        if out:
            parts = re.findall(r'"[^"]*"|\S+', out)            # (3.3.0: a term once - gear's mods share wordings)
            return " ".join(dict.fromkeys(parts))
    words = []
    for l in lines:
        w = re.sub(r"[-+]?\d+(\.\d+)?%?", "", l).strip(" :").lower()
        w = re.sub(r"\s+", " ", w)[:40].strip()
        if w and w not in words:
            words.append(w)
    if not words:
        return ""
    return " ".join(f'"{w}"' for w in words) if len(items) == 1 else '"' + "|".join(words) + '"'


def stat_id(line):
    """A tablet mod line -> the trade site's stat id (from the trade data the app downloaded), or None."""
    import difflib
    from .mods import TEXT2SID, norm
    if not TEXT2SID:
        return None
    key = norm(line)
    for k in (key, re.sub(r"\s+in (your )?maps?$", "", key), key + " in your maps", key + " found in map"):
        if k in TEXT2SID:
            return TEXT2SID[k]
    close = difflib.get_close_matches(key, list(TEXT2SID), n=1, cutoff=0.92)
    return TEXT2SID[close[0]] if close else None


# ---------------------------------------------------------------- 2.46.0: strat guides as CSV
# One layout for every Money Makers CSV: a strat guide is "section, field, value, note" rows - opens in Excel / Google
# Sheets, diffs well, and its numbers use the Strat Tracker's CSV column names (ledger.CSV_LOG_HEAD), so a guide made
# from your Strat Tracker and your Ledger's CSV say the same thing the same way.
CSV_HEAD = ("section", "field", "value", "note")
CSV_MAGIC = "stashofexile2 strat"
LEDGER_FIELDS = ("runs", "minutes", "cost_per_run_div", "loot_per_run_div", "profit_per_run_div", "div_per_hour")
_CSV_STRAT = (("name", "Name - needed"), ("id", "lower-case-with-dashes; empty = made from the name"),
              ("author", "needed"), ("updated", "YYYY-MM-DD"), ("patch", "game version, e.g. 0.4"),
              ("league", "the league it's for; empty = the league of its game version"),
              ("summary", "one line - needed"), ("category", " | ".join(CATEGORIES)),
              ("type", "a type of the category, from strats/README.md"),
              ("thinking", " | ".join(w for w, _d in THINKING.values())), ("clicks_per_hour", " | ".join(CLICKS)),
              ("waystone_tiers", "e.g. 14-16"), ("est_cost_div", "a run, e.g. 2 div or 50 ex"),
              ("est_profit_div", "an hour, e.g. 5-10 div"), ("regex", "a stash search"))
_CSV_LISTS = ("requirements", "tablets", "waystones", "atlas", "craft_steps", "setup", "steps", "loot", "tips", "risks")
_ITEM_FIELDS = ("kind", "base", "name", "count", "lasts", "rarity", "key_mod")


def to_csv(s=None):
    """A strat (or, with None, the blank template) as CSV rows."""
    import csv
    import io
    s = s or {}
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CSV_HEAD)
    w.writerow(("#", CSV_MAGIC, str(SCHEMA), "one row per value; lists: one row each, numbered"))
    for key, note in _CSV_STRAT:
        if key == "thinking":
            v = s.get("thoughts_per_click")
            v = THINKING[v][0] if v in THINKING else (v or "")
        elif key == "waystone_tiers":
            wt = s.get("waystone_tiers")
            v = "" if not isinstance(wt, dict) else str(wt["min"]) if wt["min"] == wt["max"] else f"{wt['min']}-{wt['max']}"
        elif key == "est_cost_div":
            v = money_edit(s.get("est_cost"))
        elif key == "est_profit_div":
            v = money_edit(s.get("est_profit"))
        elif key == "updated":
            v = s.get("updated") or date.today().isoformat()
        else:
            v = s.get(key, "")
        w.writerow(("strat", key, "" if v is None else v, note if not s else ""))
    tags = s.get("tags") or []
    for group, opts in tag_groups().items():
        mine = [t for t in tags if t in opts]
        for t in mine:
            w.writerow(("tag", group, t, ""))
        if not s:
            w.writerow(("tag", group, "", " | ".join(opts)))
    for key in _CSV_LISTS:
        for n, line in enumerate(s.get(key) or ([""] if not s and key in ("steps", "tablets") else []), 1):
            w.writerow((key, n, line, ""))
    for n, src in enumerate(s.get("sources") or [], 1):
        w.writerow(("source", n, src.get("url", ""), src.get("title", "")))
    for n, it in enumerate(s.get("items") or [], 1):
        for f in _ITEM_FIELDS[:-1]:
            if it.get(f) not in (None, ""):
                w.writerow(("item", f"{n}:{f}", it[f], ""))
        if money_edit(it.get("est")):
            w.writerow(("item", f"{n}:price", money_edit(it["est"]), ""))
        keys = it.get("key_mods") or []
        for m in it.get("mods") or keys:                     # 3.0.6: every line of the copy, in order
            w.writerow(("item", f"{n}:{'key_mod' if m in keys else 'mod'}", m, ""))
        for m in keys:
            if m not in (it.get("mods") or keys):
                w.writerow(("item", f"{n}:key_mod", m, ""))
    for master, picks in (s.get("masters") or {}).items():
        for c in picks:
            w.writerow(("master", master, c, ""))
    if not s:
        for master, d in MASTERS.items():
            w.writerow(("master", master, "", f"one master; up to {MASTER_PICKS} of: " + " | ".join(d)))
    for k in LEDGER_FIELDS:
        if k in (s.get("ledger") or {}):
            w.writerow(("ledger", k, f"{s['ledger'][k]:g}", "from the Strat Tracker"))
    return buf.getvalue()


def is_csv(text):
    return str(text).lstrip("\ufeff").startswith("section,field,value")


def from_csv(text):
    """CSV rows -> a strat (check it with validate)."""
    import csv
    import io
    s, items = {}, {}
    for r in csv.DictReader(io.StringIO(str(text).lstrip("\ufeff"))):
        sec, field, val = (r.get("section") or "").strip(), (r.get("field") or "").strip(), (r.get("value") or "").strip()
        if not sec or sec == "#" or val == "":
            continue
        if sec == "strat":
            if field == "thinking":
                s["thoughts_per_click"] = _WORD2THINK.get(val.split(" - ")[0].lower()) or (int(val) if val.isdigit() else val)
            elif field == "clicks_per_hour":
                s[field] = click_band(val) or val
            elif field == "waystone_tiers":
                try:
                    lo, hi = _num_range(val.lower().replace("t", ""))
                    s[field] = {"min": int(lo), "max": int(hi)}
                except (TypeError, ValueError):
                    s[field] = val
            elif field in ("est_cost_div", "est_profit_div"):
                key2 = field[:-4]
                try:
                    s[key2] = money_parse(val, single=key2 == "est_cost")
                except (TypeError, ValueError):
                    s[key2] = val
            elif field in ("name", "id", "author", "updated", "patch", "league", "summary", "category", "type",
                           "regex"):
                s[field] = val
        elif sec == "master":
            s.setdefault("masters", {}).setdefault(field, []).append(val)
        elif sec == "tag":
            s.setdefault("tags", []).append(val)
        elif sec in _CSV_LISTS:
            s.setdefault(sec, []).append(val)
        elif sec == "source":
            s.setdefault("sources", []).append({"title": (r.get("note") or val).strip(), "url": val})
        elif sec == "item" and ":" in field:
            n, f = field.split(":", 1)
            it = items.setdefault(n, {})
            if f in ("key_mod", "mod"):
                if f == "key_mod":
                    it.setdefault("key_mods", []).append(val)
                it.setdefault("_lines", []).append(val)
                if f == "mod":
                    it["_all"] = True
            elif f in ("count", "lasts"):
                try:
                    it[f] = int(float(val))
                except ValueError:
                    pass
            elif f == "price" and price_parse(val):
                it["est"] = price_parse(val)
            elif f in _ITEM_FIELDS:
                it[f] = val
        elif sec == "ledger" and field in LEDGER_FIELDS:
            try:
                s.setdefault("ledger", {})[field] = float(val)
            except ValueError:
                pass
    if items:
        out = []
        for k in sorted(items, key=lambda x: int(x) if x.isdigit() else 0):
            it = dict(items[k])
            lines, every = it.pop("_lines", []), it.pop("_all", False)
            it["key_mods"] = it.get("key_mods", [])
            if not it["key_mods"] and it.get("kind") == "fragment":
                it.pop("key_mods")                           # (a fragment has no mods)
            if every:                                        # 3.0.6: the unticked lines too
                it["mods"] = lines
            out.append(it)
        s["items"] = out
    if s.get("name") and not s.get("id"):
        s["id"] = slug(s["name"])
    return {k: v for k, v in s.items() if v not in (None, "", [])}


def read_any(raw):
    """A strat file's text (CSV, the older .txt layout, or JSON) -> what's in it."""
    if is_csv(raw):
        return from_csv(raw)
    if raw.lstrip().startswith(("{", "[")):
        return json.loads(raw)
    return from_text(raw)


def cost_now(s, costs):
    """2.46.0: what a run of this strat costs today, from the daily check -> (divines, parts, checked at) or None."""
    c = (costs or {}).get(s.get("id"))
    if not c or not s.get("items"):
        return None
    total, parts = 0.0, []
    for i, it in enumerate(s["items"]):
        p = (c.get("prices") or {}).get(str(i))
        if p is None:
            continue
        per = p * max(1, int(it.get("count") or 1)) / max(1, int(it.get("lasts") or 1))
        total += per
        parts.append((it.get("name") or it["base"], p, per))
    return (total, parts, c.get("at")) if parts else None
