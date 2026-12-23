"""3.3.0 owner: Patch Notes on the Dashboard. The community board keeps the list from the game's Steam news feed
(3.4.1 owner, outside audits: never GGG's forum pages); this app asks the board, never Steam. Path of Exile 1 posts
are left out by the board. Asked once every 30 minutes; the last list is kept here."""
import threading
import time

from . import buglog
from .config import SETTINGS, load_json, save_json
from .core import links as LK

EVERY = 30 * 60
FILE = "patchnotes.json"
# Owner, 7 Dec 2026: GGG's own patch-notes page, always first on the list. A plain link the player's browser opens;
# nothing here or on the board reads that page (it has no feed, so reading it would be undocumented).
PINNED = {"title": "Path of Exile 2: Patch Notes Forum", "url": "https://pathofexile2.com/community/patch-notes"}
_busy = {"on": False}


def source_of(n):
    """Where a post came from, by its address."""
    u = str(n.get("url") or "")
    if "steam" in u.lower():                         # Steam's feed links through its own CDN, not steampowered.com
        return "Steam"
    if "pathofexile.com" in u or "pathofexile2.com" in u:     # A91: GGG's forum posts reach the board through our bot
        return "GGG Forum"
    return ""


def day_of(n):
    """"Wed, September 2, 2026": the post's own date, else the day the board found it."""
    at = n.get("at") or n.get("date") or n.get("seen")
    if not at:
        return ""
    tm = time.localtime(float(at))
    return f"{time.strftime('%a', tm)}, {time.strftime('%B', tm)} {tm.tm_mday}, {tm.tm_year}"


def is_new(n):
    """A post that came in since the list was first shown here, until you open it."""
    return n.get("url") in set(SETTINGS.get("patch_new") or [])


def alerts_on():
    """n20261130y owner: the Dashboard badge and the tray note for new patch notes. On unless switched off."""
    return not SETTINGS.get("patch_alert_off")


def new_count():
    """How many posts are NEW: came in since the first list, not opened yet."""
    return len(SETTINGS.get("patch_new") or [])


def mark_seen(url):
    new = [u for u in SETTINGS.get("patch_new") or [] if u != url]
    SETTINGS["patch_new"] = new
    save_json("settings.json", SETTINGS)


def _note_new(notes):
    """The first list is the starting point; any post after that is NEW. -> the urls that just became NEW."""
    known = SETTINGS.get("patch_known")
    urls = [n["url"] for n in notes]
    fresh = []
    if known is None:
        SETTINGS["patch_known"] = urls[:60]
    else:
        fresh = [u for u in urls if u not in known]
        if fresh:
            SETTINGS["patch_new"] = list(dict.fromkeys((SETTINGS.get("patch_new") or []) + fresh))[-20:]
            SETTINGS["patch_known"] = (known + fresh)[-120:]
    save_json("settings.json", SETTINGS)
    return fresh


def _forget_gone(notes):
    """A post that left the board's list is no longer counted as new here."""
    urls, new = {n["url"] for n in notes}, SETTINGS.get("patch_new") or []
    if any(u not in urls for u in new):
        SETTINGS["patch_new"] = [u for u in new if u in urls]
        save_json("settings.json", SETTINGS)


def hide(url):
    """Admins: a post GGG took down leaves the list for every user. -> (ok, the board's answer)"""
    from . import board
    ok, data = board.call("POST", "/patchnotes/hide", body={"url": url})
    if ok:
        have = cached()
        have["notes"] = [n for n in have.get("notes") or [] if n.get("url") != url]
        save_json(FILE, have)
        _forget_gone(have["notes"])
    return ok, data


def cached():
    return load_json(FILE, {}) or {}


def latest(n=3):
    return list(cached().get("notes") or [])[:n]


def refresh(done=None, force=False, on_new=None):
    """Ask the board in the background when the last ask is older than 30 minutes. done(): after a change.
    on_new(posts): the posts that just became NEW, called on the fetch's own thread."""
    have = cached()
    if _busy["on"] or (not force and time.time() - float(have.get("at") or 0) < EVERY):
        return False
    _busy["on"] = True

    def run():
        try:
            from . import board
            ok, data = board.call("GET", "/patchnotes")
            if not ok or not isinstance(data, dict):
                save_json(FILE, dict(have, at=time.time()))      # keep the last list, ask again later
                return
            notes = [n for n in data.get("notes") or [] if isinstance(n, dict) and LK.ok(n.get("url"), "news")]   # A34
            new = {"at": time.time(), "notes": notes[:20]}
            changed = [n["url"] for n in notes] != [n.get("url") for n in have.get("notes") or []]
            save_json(FILE, new)
            fresh = set(_note_new(notes))
            if notes:
                _forget_gone(notes)
            if changed and done:
                done()
            if fresh and on_new:
                on_new([n for n in notes if n["url"] in fresh])
        except Exception:
            buglog.caught()
        finally:
            _busy["on"] = False
    threading.Thread(target=run, daemon=True).start()
    return True

