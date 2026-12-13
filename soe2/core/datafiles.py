"""One place for the game data files the app ships (A54 part 4, R-A44 plan step 9): every bundled data file is
found, read, checked and cached here, and one call says which version of each a PC has.

    path(name)            -> the copy the app uses: the data folder's first (updated by the data sync), then the files
                             packed with the app
    load(name, ok=None)   -> the file's JSON, read once and kept; the first copy that reads and passes ok wins, so a
                             damaged copy in the data folder falls back to the packed one
    forget(name=None)     -> read again next time (after the data sync takes a new copy)
    stamp()               -> [(name, shipped version, this PC's version, where it's read from)] for About and the
                             patch picker

Modules move here one at a time (tools/check_datafiles.py; its baseline only shrinks). No tkinter, no network:
the data sync downloads, this reads. A file that can't be read is logged by place and error type only, never its
contents, and the caller gets its default."""
import json
import os
import threading

from .. import buglog

GAME_DATA = ("searchdata.json", "uniquedata.json", "gamedb.json", "gamedb_hide.json", "regexdata.json",
             "modlists.json", "tierdata.json", "trialdata.json", "mapdata.json", "bossdata.json", "anointdata.json",
             "gamedata.json", "weightdata.json", "cleanwords.json", "cxnames.json", "atlasmasters.json")
_cache = {}
_lock = threading.Lock()


def candidates(name):
    """The places a data file can be, in the order they count."""
    from ..config import APP_DIR, P, RESOURCE_DIR
    out = []
    for p in (P(name), os.path.join(RESOURCE_DIR, name), os.path.join(APP_DIR, name)):
        if p not in out:
            out.append(p)
    return out


def path(name):
    """The first copy that exists, or None."""
    return next((p for p in candidates(name) if os.path.isfile(p)), None)


def _read(p):
    with open(p, encoding="utf-8-sig") as f:
        return json.load(f)


def load(name, ok=None, default=None):
    """The file's JSON from the first copy that reads and passes ok(data); default when none does. Kept after the
    first read: callers get the same object until forget()."""
    with _lock:
        if name in _cache:
            return _cache[name][1]
        for p in candidates(name):
            if not os.path.isfile(p):
                continue
            try:
                d = _read(p)
            except (OSError, ValueError) as e:
                buglog.record("debug", "datafiles.load", type(e).__name__)
                continue
            if ok is None or ok(d):
                _cache[name] = (p, d)
                return d
        return default


def where(name):
    """The copy load() read from, or None when it hasn't, or none read."""
    hit = _cache.get(name)
    return hit[0] if hit else None


def forget(name=None):
    with _lock:
        if name is None:
            _cache.clear()
        else:
            _cache.pop(name, None)


def stamp():
    """[(name, shipped, have, source)] for every bundled data file: the version this app ships (BUNDLED_DATA), the
    version this PC has (data_versions.json: shipped or taken by the data sync) and "data folder", "app" or "none"."""
    from ..config import BUNDLED_DATA, P, load_json
    seen = load_json("data_versions.json", {}) or {}
    out = []
    for name in sorted(set(BUNDLED_DATA) | set(GAME_DATA)):
        p = path(name)
        src = "none" if p is None else ("data folder" if os.path.abspath(p) == os.path.abspath(P(name)) else "app")
        out.append((name, BUNDLED_DATA.get(name), seen.get(name), src))
    return out
