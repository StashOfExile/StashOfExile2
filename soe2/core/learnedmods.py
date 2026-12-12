"""Mods players' apps couldn't match, with the trade site's stat id a person gave each one: learnedmods.json.

Made by tools/build_learnedmods.py from tools/learnedmods_src.json, shipped through the reviewed data PR. The file is
data only: a line maps to an id only when that id is in the app's current trade-site list. No tkinter."""
import re

ID = re.compile(r"^(explicit|implicit|crafted|fractured|desecrated|enchant|rune|sanctum|skill)\.stat_\d{3,12}$")


def lookup(text, learned, known_ids, norm):
    """The trade-site id learned for this mod line, or None. known_ids: every id in the app's trade list now."""
    m = (learned or {}).get("map") if isinstance(learned, dict) else None
    if not isinstance(m, dict):
        return None
    sid = m.get(norm(text))
    return sid if isinstance(sid, str) and ID.match(sid) and sid in known_ids else None
