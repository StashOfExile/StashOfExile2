"""i0516 owner: Settings backup. One copy of your settings a day in the data folder, the last 7 kept, one click to
restore. Idea from Loot Sense; none of its code is used.

A copy never holds a token, an install id, the game's log path or your characters: clean() drops those settings
before anything is written (PRIVATE at the top, NESTED inside), then drops every key and every value that names one
of your characters (the names privacy.known_names finds, passed in). A restore keeps this PC's own values for PRIVATE
and NESTED. Only settings.json is copied: the board's session file and every other file stay as they are. No UI code
here."""
import datetime as _dt
import json
import os
import re

from .. import buglog

FOLDER = "settings_backups"
KEEP = 7
PRIVATE = frozenset(("contrib_key", "contrib_id", "usage_id", "share_id", "identity"))
SECRET = re.compile(r"token|secret|cookie|passw|sessid|session_key|credential|email|account", re.I)
_NAME = re.compile(r"^settings-(\d{4}-\d{2}-\d{2})\.json$")
# your characters and the game's log path, inside other settings: the places privacy.known_names reads
NESTED = (("tracker", "character"), ("tracker", "character_guess"), ("tracker", "log_path"),
          ("focus", "state", "last_char"), ("focus", "state", "levels"), ("focus", "state", "classes"),
          ("campaign", "chars"), ("campaign", "last_char"), ("campaign", "char_levels"))


def private(key):
    """True for a top-level setting a copy never holds: a token, an install id, your characters."""
    return key in PRIVATE or bool(SECRET.search(str(key)))


def _get(d, path):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return None, False
        d = d[k]
    return d, True


def _drop_names(v, names):
    """v without any dict key or value that names one of `names`. None: v itself names one."""
    if isinstance(v, str):
        return None if any(n in v for n in names) else v
    if isinstance(v, dict):
        out = {}
        for k, x in v.items():
            if any(n in str(k) for n in names):
                continue
            y = _drop_names(x, names)
            if y is not None or x is None:
                out[k] = y
        return out
    if isinstance(v, list):
        return [y for y in (_drop_names(x, names) for x in v) if y is not None]
    return v


def clean(settings, names=()):
    """A copy of the settings without the private ones and without your characters' names. The settings in use are
    not changed."""
    out = json.loads(json.dumps({k: v for k, v in dict(settings).items() if not private(k)}))
    for path in NESTED:
        d, ok = _get(out, path[:-1])
        if ok and isinstance(d, dict):
            d.pop(path[-1], None)
    names = [str(n) for n in names if isinstance(n, str) and len(n.strip()) >= 3]
    return _drop_names(out, names) if names else out


def _folder(data_dir):
    return os.path.join(data_dir, FOLDER)


def _days(data_dir):
    """The days that have a copy, oldest first."""
    try:
        names = os.listdir(_folder(data_dir))
    except OSError:
        return []
    return sorted(m.group(1) for m in map(_NAME.match, names) if m)


def daily(data_dir, settings, today=None, names=()):
    """Today's copy, when there is none yet; then only the newest KEEP stay. -> True when a copy was written."""
    today = today or _dt.date.today().isoformat()
    if today in _days(data_dir):
        return False
    path = os.path.join(_folder(data_dir), f"settings-{today}.json")
    try:
        os.makedirs(_folder(data_dir), exist_ok=True)
        text = json.dumps(clean(settings, names))
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(path + ".tmp", path)
    except (OSError, TypeError, ValueError, RuntimeError):
        buglog.caught()
        return False
    for old in _days(data_dir)[:-KEEP]:
        try:
            os.remove(os.path.join(_folder(data_dir), f"settings-{old}.json"))
        except OSError:
            buglog.caught()
    return True


def day_words(day):
    """"2026-12-05" -> "Sat, December 5, 2026"."""
    d = _dt.date.fromisoformat(day)
    return f"{d.strftime('%a')}, {d.strftime('%B')} {d.day}, {d.year}"


def listed(data_dir):
    """[(day, its words)], newest first."""
    return [(d, day_words(d)) for d in reversed(_days(data_dir))]


def restored(data_dir, day, now):
    """The settings a restore of `day` gives: the copy, with this PC's own private values from `now`. None when the
    copy is missing or broken."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(day or "")):
        return None
    try:
        with open(os.path.join(_folder(data_dir), f"settings-{day}.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        buglog.caught()
        return None
    if not isinstance(data, dict):
        return None
    out = clean(data)
    out.update({k: v for k, v in dict(now).items() if private(k)})
    for path in NESTED:                                     # this PC's own characters and log path stay
        v, ok = _get(now, path)
        if not ok:
            continue
        d = out
        for k in path[:-1]:
            if not isinstance(d.get(k), dict):
                d[k] = {}
            d = d[k]
        d[path[-1]] = json.loads(json.dumps(v))
    return out
