"""Game search (2.0 beta 10): every skill, support, unique, base, currency, rune, modifier and keyword in one search.

Data: searchdata.json (8,500+ entries from the RePoE export of Path of Exile 2's game files; tools/build_searchdata.py).
Search rules (same as the PoE2 Keyword Search page): every word must match; -word excludes; "exact phrase" for
phrases. Ranking: exact name, then name starts with it, then name contains it, then tags, then text."""
import re

from . import buglog, gamecards, gamesearch_clean
from .core import gs_merge, gs_query
from .config import APP_DIR

try:
    from .config import RESOURCE_DIR
except ImportError:                 # older config
    RESOURCE_DIR = APP_DIR

_DATA = {"rows": None}


JEWELS = "Jewels"


def load():
    if _DATA["rows"] is not None:
        return _DATA
    from .core import datafiles                          # A54: one loader for every data file
    path = datafiles.path("searchdata.json")
    try:
        d = datafiles.load("searchdata.json", ok=lambda d: isinstance(d, dict) and isinstance(d.get("rows"), list))
        if d is None:
            raise ValueError("no readable copy")
        rows = []
        gone, new = d.get("gone") or {}, d.get("added") or {}     # 3.3.0: tools/update_game_data.py's marks
        for n, g, c, k, t in d["rows"]:
            rows.append({"n": n, "g": g, "c": c, "k": k, "t": t, "ln": n.lower(), "lk": (k or "").lower(),
                         "lt": (t or "").lower()})
            if gone.get(f"{n}|{g}"):
                rows[-1]["gone"] = gone[f"{n}|{g}"]
            elif new.get(f"{n}|{g}"):
                rows[-1]["added"] = new[f"{n}|{g}"]
        order = list(d.get("order") or [])
        # 3.0.6 (owner): jewels get their own category, right after the rings and belts one
        for r in rows:
            if r["c"] == "Jewel" and r["g"] == "Jewellery & Belts":  # game text
                r["g"] = JEWELS
        if any(r["g"] == JEWELS for r in rows) and JEWELS not in order:
            at = order.index("Jewellery & Belts") + 1 if "Jewellery & Belts" in order else len(order)  # game text
            order.insert(at, JEWELS)
        rows += anoint_rows()
        _unique_lines(rows)                              # 3.3.0 owner: a unique's mods, so its effects can be searched
        db_rows, db_order = gamedb_rows()
        rows += db_rows
        _rune_lines(rows)                                # n20261208d14: the prefixes and suffixes a rune opens
        rows = gamesearch_clean.clean_rows(rows, hidden_names())      # no developer-only entries, no placeholder text
        from .core import removed as RM                  # A133: what 1.0 took away or renamed
        RM.mark_named(rows)
        RM.mark_mods(rows, d.get("mods_off"))
        rows = RM.follow_renames(rows, d)
        try:                                             # 3.3.0 owner: what the newest patch changed, first in the list
            from . import gamesnap
            pairs = gamesnap.pairs(gamesnap.versions(), gamesnap.saved_pick())    # n20261207e: the pair you picked
            left = {r["n"] for r in rows if r.get("gone")} - {r["n"] for r in rows if not r.get("gone")}
            present = {r["n"] for r in rows if not r.get("gone")}
            marked = [r for r in rows if r.get("gone")]
            for two in reversed(pairs):                      # the newest patch goes in last: it ends up on top
                chg = gamesnap.change_rows(picked=two)
                chg = [r for r in chg if not gamesearch_clean.is_dev_name(r.get("n"))]   # same rule as the rows below
                RM.rename_changes(chg, rows, d)
                chg = [r for r in chg if r.get("of") or r["n"] not in left]      # a unique that no longer drops
                if not chg:
                    continue
                by = {r["n"]: r["labels"][1] for r in chg if not r.get("of")}      # a passive's name can be a gem's
                for r in rows:                           # r75 owner: the entry itself says it changed
                    if r.get("n") in by and not r.get("gone") and r.get("g") in ("Unique Items", "Skill Gems", "Support Gems",
                                                           "Spirit Gems"):
                        r["changed_in"] = by[r["n"]]
                rows = chg + rows
                order.insert(0, chg[0]["g"])
            for two in reversed(pairs):
                rem, review, _renamed = gamesnap.removed_rows(picked=two, present=present, gone_rows=marked)
                rem = [r for r in rem if not gamesearch_clean.is_dev_name(r.get("n"))]   # same rule as the rows above
                _DATA["review"] = review                 # A51: unsure ones, for the owner, never in the group
                if rem:                                  # A51 owner: Removed in <patch>, first in the list
                    rows = rem + rows
                    order.insert(0, rem[0]["g"])
        except Exception:
            buglog.caught()
        for g in reversed(db_order):                       # the new categories follow Endgame Items, in the file's order
            if g not in order:
                order.insert(order.index("Endgame Items") + 1 if "Endgame Items" in order else len(order), g)
        if any(r["g"] == ANOINTS for r in rows) and ANOINTS not in order:
            order.insert(order.index("Modifiers") if "Modifiers" in order else len(order), ANOINTS)
        rows, changes = gs_merge.merge(rows)            # r221 owner: one game thing, one row
        _DATA.update(rows=rows, changes=changes, order=order, nolink=set(d.get("nolink") or []) | set(db_order),
                     version=d.get("version", "?"), error=None)
    except Exception as e:
        _DATA.update(rows=[], changes=[], order=[], nolink=set(), version="?",
                     error=f"searchdata.json {'not found' if not path else 'could not be read'} ({e})")
    return _DATA


ANOINTS = "Anoints"
_NOTABLES = {}


def notable_effect(name):
    """3.3.0 owner (a Megalomaniac listing said "Allocates Paragon" and not what Paragon does): a notable's effect
    lines, from anointdata.json -> [lines] or []."""
    if not _NOTABLES:
        _NOTABLES[""] = []
        for r in anoint_rows():
            _NOTABLES[r["ln"]] = [x.strip() for x in str(r["t"] or "").split("|") if x.strip()]
    return list(_NOTABLES.get(str(name or "").strip().lower(), []))


FILES = ("searchdata.json", "anointdata.json", "gamedb.json", "gamedb_hide.json")


def _find(name):
    """Shim (A54): the copy soe2/core/datafiles.py reads."""
    from .core import datafiles
    return datafiles.path(name)


def _json(name):
    from .core import datafiles
    return datafiles.load(name)


def anoint_rows():
    """2.17.0: Game search > Anoints - every notable an amulet can be instilled with, and the three Liquid Emotions it
    takes (anointdata.json, tools/build_anointdata.py). Searching an emotion's name finds every anoint that uses it."""
    d = _json("anointdata.json")
    if not d:
        return []
    try:
        names, gone = d["emotions"], d.get("gone") or {}
        out = []
        for n, rec, stats in d["rows"]:
            em = [names.get(r, r) for r in rec]
            k = ", ".join(dict.fromkeys(em)) + " · anoint, instil, amulet"
            out.append({"n": n, "g": ANOINTS, "c": "Amulet Anoint", "k": k, "t": stats, "a": em, "ln": n.lower(),
                        "lk": k.lower(), "lt": (stats or "").lower()})
            if gone.get(n):                              # the notable left the passive tree, so it can't be instilled
                out[-1]["gone"] = gone[n]
        return out
    except Exception:
        return []


def gamedb_rows():
    """3.0.6: the offline game database (gamedb.json, tools/build_gamedb.py): tablets, waystones, Atlas masters, Vaal
    Temple, pinnacles and areas, Trial of the Sekhemas, Ritual altars, leagues - facts from the game's own files only.
    A row listed in gamedb_hide.json ([{"id": ..., "reason": ...}] or {"name": ..., "group": ..., "reason": ...}) is left out, so a wrong row is removed by adding
    its id there, with no rebuild. -> (rows, the categories in order)"""
    d = _json("gamedb.json")
    if not d:
        return [], []
    try:
        hide, order = hidden_ids(), list(d.get("order") or [])
        out = []
        for r in d["rows"]:
            if r["id"] in hide:
                continue
            t, k = r["text"], r.get("tags") or ""
            out.append({"n": r["name"], "g": r["group"], "c": r["class"], "k": k, "t": t, "ln": r["name"].lower(),
                        "lk": k.lower(), "lt": t.lower(), "db": True, "id": r["id"], "src": r["source"],
                        "v": r["version"], "props": r.get("props") or [], "lines": r.get("lines") or []})
            if r.get("gone"):
                out[-1]["gone"] = r["gone"]
            if r["group"] not in order:                  # a socketable in searchdata.json's category: its wiki link
                out[-1]["wiki"] = True
        return out, order
    except Exception:
        buglog.caught()
        return [], []


def _hide_entries():
    d = _json("gamedb_hide.json")
    if not d:
        return []
    try:
        return [e for e in d if isinstance(e, dict)]
    except Exception:
        buglog.caught()
        return []


def _unique_lines(rows):
    """Each unique row gets its lines from uniquedata.json (soe2/uniquedata.py): shown on its card and searched."""
    try:
        from . import uniquedata as UD
        gives = keyword_grants(rows)
        for r in rows:
            if r.get("g") != "Unique Items":
                continue
            u = UD.get(r.get("n"))
            if not u:
                continue
            lines = list(u.get("implicit") or []) + list(u.get("explicit") or [])
            r["ul"] = lines
            says = {x: f"{x}: {gives[x]}" for x in lines if x in gives}
            if says:
                r["ul_says"] = says
            r["lt"] = (r.get("lt") or "") + " " + " ".join(says.get(x, x) for x in lines).lower()
    except Exception:
        buglog.caught()


_GRANTS = re.compile(r"^(?P<name>.+?) is an? .+? which grants (?P<what>.+?)\.?$", re.S)


def keyword_grants(rows):
    """{keyword: what it grants} from the keywords whose own text says so: "Legacy of Topaz is a Mage's Legacy which
    grants +60% to Lightning Resistance ..." A unique's line that is only such a keyword shows it beside it."""
    out = {}
    for r in rows:
        m = _GRANTS.match(r.get("t") or "") if r.get("g") == "Keywords & Mechanics" and not r.get("gone") else None
        if m and m.group("name") == r.get("n"):
            out[r["n"]] = m.group("what").strip()
    return out


def _rune_lines(rows):
    """A rune that lets gear roll a mod family, Kolr's Hunt, gets that family's prefixes and suffixes on its card,
    each with its range over every tier, and they are searched."""
    try:
        from . import wellsouls as W
        from .core import rune_mods as R
        from .makeitem import _range_text, nice
        tags = {x["name"]: x["tag"] for x in R.runes(rows)}
        if not tags:
            return
        mods = W.data().get("mods") or {}
        for r in rows:
            tag = tags.get(r.get("n")) if r.get("g") == R.RUNE_GROUP else None
            if not tag:
                continue
            lines = [f"{side}: {_range_text(nice(tpl), R.span(rng))}" for tpl, side, rng in R.family(mods, tag)]
            r["ul"] = lines
            r["lt"] = (r.get("lt") or "") + " " + " ".join(lines).lower()
    except Exception:
        buglog.caught()


def report_ref(row):
    """3.3.0 owner: what a data report names a Game Search row by: its id, or its group and name."""
    return row["id"] if row.get("db") and row.get("id") else f"{row.get('g', '')}|{row.get('n', '')}"


def _board_hidden():
    from . import datareports as DR
    try:
        return DR.hidden("search")
    except Exception:
        buglog.caught()
        return set()


def hidden_ids():
    """gamedb_hide.json ids, and 3.3.0: rows an admin hid from a data report."""
    return {e["id"] for e in _hide_entries() if e.get("id")} | {r for r in _board_hidden() if "|" not in r}


def hidden_names():
    """gamedb_hide.json entries with a "name" (and optionally a "group") hide a Game Search row that has no id; and
    3.3.0: rows an admin hid from a data report, by group and name."""
    out = gamesearch_clean.hide_names(_hide_entries())
    for r in _board_hidden():
        if "|" in r:
            g, n = r.split("|", 1)
            out.add((n, g))
    return out


def forget():
    """The rows are read again next time: an admin hid a row."""
    _DATA.clear()
    _DATA["rows"] = None
    from .core import datafiles
    for name in FILES:                                   # (the files too: a new copy may have come)
        datafiles.forget(name)


def emotion_counts(em):
    """['Liquid Envy', 'Diluted Liquid Guilt', 'Liquid Envy'] -> [('Liquid Envy', 2), ('Diluted Liquid Guilt', 1)]"""
    out = {}
    for e in em:
        out[e] = out.get(e, 0) + 1
    return list(out.items())


def parse(text):
    """'fire -cold "added damage" kind:notable' -> (['fire', 'added damage'], ['cold']): the plain words, for the
    highlight. The whole query is soe2/core/gs_query.py."""
    q = gs_query.parse(text)
    return q.words, [t.value for t in q.neg if t.kind == "word"]


def is_query(text):
    """True when the box holds anything to search by, a filter alone included."""
    return gs_query.parse(text).any()


def kinds(it):
    """r225: the row's kind tags in lower case, kept on the row: typing a kind finds its rows."""
    k = it.get("lkd")
    if k is None:
        k = it["lkd"] = " · ".join(gamecards.kind_words(it) + (["Removed"] if it.get("gone") else [])).lower()
    return k


# level>=60: the first of these a row lists is its level
LEVELS = ("requireslevel", "requiredlevel", "itemlevel", "arealevel", "droplevel")
ALIASES = {"ilvl": "itemlevel", "lvl": "level"}
_FIRST_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def _numbers(it):
    """{label without spaces: its first number} of a row, kept on the row."""
    nums = it.get("_nums")
    if nums is None:
        c = gamecards.card(it)
        nums = {}
        pairs = list(c["props"]) + ([("Requires level", c["req"].split()[-1])] if c["req"] else [])
        for lab, val in pairs:
            m = _FIRST_NUM.search(str(val).replace(",", ""))
            key = re.sub(r"[^a-z0-9]", "", str(lab).lower())
            if m and key not in nums:
                nums[key] = float(m.group(0))
        nums["level"] = next((nums[k] for k in LEVELS if k in nums), None)
        it["_nums"] = nums
    return nums


class _Facts:
    __slots__ = ("it", "_hay")

    def __init__(self, it):
        self.it, self._hay = it, None

    def hay(self):
        if self._hay is None:
            it = self.it
            self._hay = it["ln"] + " " + it["lk"] + " " + kinds(it) + " " + it["lt"]
        return self._hay

    def kinds(self):
        return kinds(self.it).split(" · ")

    def name(self):
        return self.it["ln"]

    def mods(self):
        """r227 mod:word, the stat and mod lines a result's card shows, lower case."""
        m = self.it.get("_mods")
        if m is None:
            from .core import gs_sections
            m = self.it["_mods"] = "\n".join(gs_sections.sections(self.it, gamecards.card(self.it))["stats"]).lower()
        return m

    def tags(self):
        t = self.it.get("_tags")
        if t is None:
            raw = [x.strip() for x in (self.it.get("k") or "").split(",") if x.strip()]
            t = self.it["_tags"] = list(dict.fromkeys(
                [x.lower() for x in raw] + [(gamecards.ATTR.get(x) or gamecards.humanize(x)).lower() for x in raw]))
        return t

    def number(self, name):
        return _numbers(self.it).get(ALIASES.get(name, name))


def _score(it, words):
    score = 0
    for t in words:
        if it["ln"] == t:
            score += 100
        elif it["ln"].startswith(t):
            score += 60
        elif t in it["ln"]:
            score += 40
        elif t in it["lk"] or t in kinds(it):
            score += 10
        elif t in it["lt"]:
            score += 1
    return score


def search_rows(text, rows, order=()):
    """-> the rows the query matches, best first."""
    q = gs_query.parse(text)
    if not q.any():
        return list(rows)
    words, out, typed = q.words, [], " ".join((text or "").lower().split())
    hits = [it for it in rows if q.match(_Facts(it))]
    if any(it["ln"] == typed and not it.get("gone") and it.get("k") != "removed" for it in hits):
        typed = None                                       # one of that name is current: it comes first
    for it in hits:
        late = bool(it.get("gone")) and it["ln"] != typed      # A133: what the game removed comes after what it has
        out.append((late, -_score(it, words), order.index(it["g"]) if it["g"] in order else 99, it["n"], it))
    out.sort(key=lambda x: x[:4])
    return [x[4] for x in out]


def search(text):
    """-> [row] best first (all rows when nothing is typed)."""
    d = load()
    return search_rows(text, d["rows"], d["order"])


def inspector_query(it):
    """What to show in Under the hood for this entry (a base or a mod the price checker knows), or None.
    (2.0 beta 12: replaces the web links - everything stays inside the app.)"""
    from . import gamedata
    try:
        if it["g"] == "Modifiers":
            text = (it["t"] or "").split(" | ")[0]
            one = re.sub(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)", r"\1", text)      # "(5-8)" -> "5"
            e, _neg = gamedata.stat_for(one, learn=False)
            if e:
                return re.sub(r"\s+", " ", re.sub(r"[+\-]?\(?-?\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?\))?", " ", text)).strip()
        elif gamedata.base(it["n"]) is not None:
            return it["n"]
    except Exception:
        buglog.caught()
    return None
