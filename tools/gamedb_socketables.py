"""Game Search rows for runes, soul cores, idols and the other socketables: data/socketdata.json, from
tools/build_socketdata.py, into Game Search's existing category for them. tools/build_gamedb.py calls rows().

A row's text starts with its slots, "Gloves: Can roll Marksman modifiers | Helmet: ...", the way searchdata.json
writes it: The Forge and the rune mod lines read that text, and Game Search folds searchdata.json's row of the same
name into this one. The bonded line of a slot, the kind, the limit and the level follow.

WORDS holds every word a card shows; the owner approves them."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.socketables import GROUP  # noqa: E402 - after the path setup above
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
