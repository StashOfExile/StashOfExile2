"""Tablet per-type ratings: for each tablet type, the mods that roll on it, each with a rating and every source that
backs it and how many data points each one has. No UI code here.

Who may set a rating, strongest last:
  shipped - the rules that ship with the app, default_rules.json and the built-in defaults; one data point.
  owner   - the owner's own S to D rating. S or A sets High, F sets Ignore; B, C and D leave the rating as it is,
            since High, Normal and Ignore have no B to D step.
  market  - our own market data, used only with at least MARKET_MIN listings.
An outside sheet, guide or video is a hypothesis: proposals() compares it with the table and never changes a rating.

Data layout, data/tablet_ratings.json, made only by tools/build_tablet_ratings.py:
  {"types": {"Abyss": {mod key: {"text", "affix", "rating", "sources": [{"source", "said", "points", "note"}]}}}}"""
import re

RATINGS = ("high", "normal", "ignore")
OWNER_TIER = {"S": "high", "A": "high", "F": "ignore"}
MARKET_MIN = 8                      # the listings Market needs on each side before it rates a mod, as in soe2/mods.py
SHIPPED_NOTE = "default_rules.json and the built-in defaults"

_RANGE = re.compile(r"\((-?\d+(?:\.\d+)?)\s*[—–-]\s*(-?\d+(?:\.\d+)?)\)")
_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def collapse_ranges(text):
    """Game data writes a roll as "(1—2)"; an item shows one number. Both become "#"."""
    return _RANGE.sub("#", str(text or ""))


def line_key(text):
    """The Mod book's key for a tablet line: numbers and ranges as "#", lower case, single spaces."""
    t = _NUM.sub("#", collapse_ranges(text))
    return re.sub(r"\s+", " ", t).strip().lower()


def type_name(base):
    """ "Abyss Tablet" -> "Abyss"."""
    b = str(base or "").strip()
    return b[:-len(" Tablet")] if b.endswith(" Tablet") else b


def _source(source, said, points, note):
    return {"source": source, "said": said, "points": int(points), "note": note}


def points(entry):
    """All data points behind one entry."""
    return sum(s.get("points", 0) for s in entry.get("sources") or [])


def _targets(table, types, text):
    """The entries one input line names; an empty list when it rolls on none of the named types."""
    key = line_key(text)
    names = list(table) if "All" in types else types
    return [table[t][key] for t in names if t in table and key in table[t]]


def _lay_over(table, rows, source, rating_of):
    for row in rows:
        hits = _targets(table, row.get("types") or ["All"], row["text"])
        if not hits:
            raise ValueError(f"{source} line rolls on no listed tablet type: {row['text']}")
        said = row.get("tier") or row.get("said")
        for e in hits:
            e["sources"].append(_source(source, said, row.get("points", 1), row.get("note", "")))
            new = rating_of(row)
            if new in RATINGS:
                e["rating"] = new


def build(game, shipped, owner=(), market=()):
    """game: modlists.json "tablets" ({base: {"Prefix": [...], "Suffix": [...]}}); shipped(key) -> rating.
    owner: [{"types", "text", "tier", "note"}]; market: [{"types", "text", "said", "points", "note"}]."""
    table = {}
    for base, sides in sorted(game.items()):
        rows = table.setdefault(type_name(base), {})
        for affix in ("Prefix", "Suffix"):
            for line in sides.get(affix) or []:
                key = line_key(line)
                if key in rows:
                    continue
                r = shipped(key)
                rows[key] = {"text": collapse_ranges(line), "affix": affix, "rating": r,
                             "sources": [_source("shipped", r, 1, SHIPPED_NOTE)]}
    _lay_over(table, owner, "owner", lambda row: OWNER_TIER.get(row.get("tier")))
    _lay_over(table, market, "market",
              lambda row: row.get("said") if row.get("points", 0) >= MARKET_MIN else None)
    return table


def _propose(score, rating):
    if score >= 4 and rating != "high":
        return "high"
    if score <= 2 and rating == "high":
        return "normal"
    if score == 3 and rating == "ignore":
        return "normal"
    return None


def owner_tier(entry):
    """The owner's own S to D rating on an entry, or None."""
    said = [s["said"] for s in entry.get("sources") or [] if s.get("source") == "owner"]
    return said[-1] if said else None


def proposals(table, sheet):
    """sheet: [{"type", "text", "score" 1 to 5}] -> (proposals, sheet rows that match no game line).
    A proposal on a mod the owner rated carries his tier, so it reads as a conflict to settle. Leaves the table as
    it is."""
    out, unmatched = [], []
    for row in sheet:
        key = line_key(row["text"])
        e = (table.get(row["type"]) or {}).get(key)
        if e is None:
            unmatched.append(row)
            continue
        new = _propose(row["score"], e["rating"])
        if new:
            out.append({"type": row["type"], "key": key, "text": e["text"], "now": e["rating"],
                        "propose": new, "score": row["score"], "backed_by": points(e),
                        "owner": owner_tier(e)})
    return out, unmatched
