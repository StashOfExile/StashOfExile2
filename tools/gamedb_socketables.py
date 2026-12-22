"""Game Search rows for runes, soul cores, idols and the other socketables: data/socketdata.json, from
tools/build_socketdata.py, into Game Search's existing category for them. tools/build_gamedb.py calls rows().

A row's text starts with its slots, "Gloves: Can roll Marksman modifiers | Helmet: ...", the way searchdata.json
writes it: The Forge and the rune mod lines read that text, and Game Search folds searchdata.json's row of the same
name into this one. The bonded line of a slot, the kind, the limit and the level follow.

searchdata.json leaves out every row this file covers: 3.4.12 and older add gamedb.json's rows to searchdata.json's
with no merge, so a socketable in both showed twice. tools/build_searchdata.py calls drop_moved(), and
tools/update_game_data.py never puts a moved row back as gone.

WORDS holds every word a card shows; the owner approves them."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.socketables import GROUP  # noqa: E402 - after the path setup above
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above
from gamedb_parts import make_row, slug  # noqa: E402 - after the path setup above

WORDS = {"bonded": "Bonded {slot}", "kind": "Kind", "limit": "Limit", "level": "Requires level"}


def tags(rec):
    words = ["socketable", rec["kind"].lower()] + [s["slot"].lower() for s in rec["slots"]]
    return ", ".join(dict.fromkeys(words))


def parts(rec):
    p = [(s["slot"], s["text"]) for s in rec["slots"]]
    p += [(WORDS["bonded"].format(slot=s["slot"]), s["bonded"]) for s in rec["slots"]]
    return p + [(WORDS["kind"], rec["kind"]), (WORDS["limit"], rec.get("limit") or ""),
                (WORDS["level"], str(rec["level"]) if rec.get("level") else "")]


def rows(sd):
    """socketdata.json's data -> gamedb.json rows in the socketables category."""
    src, ver = sd.get("source") or "socketdata.json", sd.get("game_version") or "?"
    out, seen = [], {}
    for rec in sd.get("items") or ():
        sid = slug(rec["name"])
        seen[sid] = seen.get(sid, 0) + 1
        out.append(make_row(f"socketable/{sid}" + (f"-{seen[sid]}" if seen[sid] > 1 else ""), rec["name"], GROUP,
                            rec["kind"], tags(rec), parts(rec), src, ver))
    return out


def _read(root, name):
    try:
        with open(repo_file(root, name), encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def moved_keys(root=ROOT):
    """searchdata.json keys "name|group" that gamedb.json's socketable rows cover: every item in socketdata.json,
    which the daily job builds before searchdata.json, and every socketable row gamedb.json already has, gone ones
    too."""
    names = {rec.get("name") for rec in _read(root, "socketdata.json").get("items") or () if isinstance(rec, dict)}
    names |= {r.get("name") for r in _read(root, "gamedb.json").get("rows") or ()
              if isinstance(r, dict) and r.get("group") == GROUP}
    return {f"{n}|{GROUP}" for n in names if n}


def drop_moved(rows, keys):
    """-> (kept rows, dropped rows). rows are searchdata.json's [name, group, class, tags, text]."""
    kept, dropped = [], []
    for r in rows:
        (dropped if f"{r[0]}|{r[1]}" in keys else kept).append(r)
    return kept, dropped
