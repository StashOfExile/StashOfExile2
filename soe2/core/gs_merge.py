"""Game Search: one row per game thing, no tkinter. tests/test_gs_one_row.py.

The loader gathers rows from several files: searchdata.json, gamedb.json, and the Changed in and Removed in rows
the snapshots make. The same tablet, waystone or Trial item can come from two of them, and a changed unique or gem
came once in its own category and once more under Changed in. merge() folds each such pair into one row: the row
keeps one category in "g", lists the others in "also", and keeps every line and field of both.

  kind(row)            -> what sort of thing a row is: "unique", "skill gem", "item", "keyword", "mod" ...
  groups_of(row)       -> every category the row shows under, its own first
  in_group(row, g)     -> True when the row shows under category g
  merge(rows)          -> (rows, change rows): one row per thing, and every Changed in or Removed in row as it was,
                          for the Changes view"""

from ..names import ATLAS_GROUP, PASSIVE_GROUPS

CHANGE_GROUPS = ("Changed in ", "Removed in ")
GEM_GROUPS = {"Skill Gems": "skill gem", "Support Gems": "support gem", "Spirit Gems": "spirit gem"}
# a change row's class, as gamesnap writes it, to the gem group it belongs to
GEM_CLASS = {"Skill Gem": "Skill Gems", "active": "Skill Gems", "Support Gem": "Support Gems",
             "support": "Support Gems", "Spirit Gem": "Spirit Gems", "spirit": "Spirit Gems", "Meta": "Spirit Gems"}
# categories whose rows are each their own sort of thing: a Trial of the Sekhemas boon is never the gem of its name.
# A125: a passive is never the weapon of its name - Greatsword, Morning Star, Piercing Claw
OWN_GROUPS = ("Trial of the Sekhemas", "Atlas Masters", "Pinnacles & Areas", "Ritual Altars", "Leagues",
              "Anoints") + PASSIVE_GROUPS + (ATLAS_GROUP,)
TREE_GROUPS = PASSIVE_GROUPS + (ATLAS_GROUP,)        # a tree node's stats are in its key: small nodes share a name
OWN_CLASSES = ("Temple Room", "Wager", "Area", "Waystone Header Number", "Keyword")
MOD_WORDS = ("Prefix", "Suffix", "Corrupted", "Modifier")


def is_change(row):
    return str(row.get("g") or "").startswith(CHANGE_GROUPS)


def groups_of(row):
    return [row.get("g")] + [g for g in row.get("also") or () if g != row.get("g")]


def in_group(row, group):
    return row.get("g") == group or group in (row.get("also") or ())


def home_group(row):
    """The category a row's thing lives in: its own, or for a change row the one it came from."""
    g, c = row.get("of") or row.get("g") or "", row.get("c") or ""
    if is_change(row) and not row.get("of"):
        if c.startswith("Unique "):
            return "Unique Items"
        return GEM_CLASS.get(c, g)
    if g == "Skill Gems" and c in GEM_CLASS:            # a removed gem says Skill Gems for every gem kind
        return GEM_CLASS[c]
    return g


def kind(row):
    g, c = home_group(row), row.get("c") or ""
    if g == "Modifiers" or any(w in c for w in MOD_WORDS):
        return "mod"
    if g == "Keywords & Mechanics" or c == "Keyword":
        return "keyword"
    if g in GEM_GROUPS:
        return GEM_GROUPS[g]
    if g == "Unique Items":
        return "unique"
    if g in OWN_GROUPS:
        return g
    if c in OWN_CLASSES:
        return c
    return "item"


def key(row):
    """Two rows with the same key are the same thing. A mod's tiers share a name, so a mod's text is in its key; so
    does a passive's: small passives of one name have different stats."""
    k = kind(row)
    name = " ".join(str(row.get("n") or "").lower().split())
    return (name, k, row.get("t") or "") if k == "mod" or k in TREE_GROUPS else (name, k)


def _also(row, groups):
    out = list(row.get("also") or ())
    for g in groups:
        if g and g != row.get("g") and g not in out:
            out.append(g)
    row["also"] = out


def fold(keep, other):
    """other's categories, words and fields onto keep, which stays the row shown."""
    _also(keep, groups_of(other))
    for f in ("lk", "lt"):
        extra = other.get(f) or ""
        if extra and extra not in (keep.get(f) or ""):
            keep[f] = ((keep.get(f) or "") + " " + extra).strip()
    if keep.get("db") and not other.get("db"):
        if other.get("t"):
            keep["also_t"] = other["t"]                   # its words show on the card too
        keep["wiki"] = True                               # and its wiki link, as Game Search's own rows have
    for f in ("ul", "gone", "added", "changed_in"):
        if other.get(f) and not keep.get(f):
            keep[f] = other[f]
    keep.pop("_card", None)


def _words(row):
    return " ".join(str(row.get("t") or "").lower().replace("|", " ").split())


def _merge_same(rows):
    """Rows from two files that are one thing: the game database row stays, the other folds onto it. Two rows of
    the same file stay apart: they are separate records with their own ids, except a mod whose name, kind and words
    are all the same, which nothing on its card tells apart. A name and words that are the same
    make one thing too: a Medallion's glossary entry says what its Vaal Temple row says."""
    first, out = {}, []
    for r in rows:
        k = key(r)
        at = first.get(k)
        same = (k[0], "words", _words(r)) if _words(r) else None
        if at is None and same:
            at = first.get(same)
            if at is not None and bool(out[at].get("db")) == bool(r.get("db")):
                at = None
        if at is None:
            first[k] = len(out)
            if same:
                first.setdefault(same, len(out))
            out.append(r)
            continue
        have = out[at]
        twin = k[1] == "mod" and have.get("c") == r.get("c")    # one mod written twice, word for word
        if bool(have.get("db")) == bool(r.get("db")) and not twin:
            out.append(r)
            continue
        if have.get("db"):
            fold(have, r)
            continue
        fold(r, have)                                     # the database row stays, in its own place
        out[at] = None
        for kk in [kk for kk, i in first.items() if i == at]:
            first[kk] = len(out)
        first.setdefault(k, len(out))
        out.append(r)
    return [r for r in out if r is not None]


def _target(base, row):
    """The base row a change row is about, or None."""
    k = key(row)
    hits = list(base.get(k[:2], ()))
    if k[1] == "mod":                                     # the very tier when its text is known, else a gone one
        hits = [b for b in hits if key(b) == k] or [b for b in hits if b.get("gone")]
    if row.get("id"):                                     # a passive's change row knows its node
        hits = [b for b in hits if b.get("id") == row["id"]] or hits
    if str(row.get("g")).startswith("Removed in "):
        hits = sorted(hits, key=lambda b: not b.get("gone"))
    return hits[0] if hits else None


def merge(rows):
    """-> (rows, change rows). A change row about a thing that has its own row becomes a category of that row."""
    changes = [r for r in rows if is_change(r)]
    base = _merge_same([r for r in rows if not is_change(r)])
    index = {}
    for b in base:
        index.setdefault(key(b)[:2], []).append(b)
    left = []
    for c in changes:
        hit = _target(index, c)
        if hit is None:
            left.append(c)
            continue
        _also(hit, [c["g"]])
        if c.get("labels") and str(c["g"]).startswith("Changed in ") and not hit.get("changed_in"):
            hit["changed_in"] = c["labels"][1]
        hit.pop("_card", None)
    return left + base, changes
