"""The community Mod book (2.31.0): players' Mod Book ratings and map ranks, pooled.

Once an hour (and when the app closes) the app sends the Community board the Mod book rules you set (High / Normal /
Ignore count as your vote), your map ranks, campaign zones and unrecognized mod lines. 3.4.1 owner (compliance): no
prices from trade-site searches are sent or pooled any more - the board would be redistributing a dataset built from
GGG's website (Terms of Use 7.1, 7.6). 2.69.1: off until you say yes - the first run asks (Settings › General › Community data sharing,
"share_prices"; "share_asked" once answered). The same switch covers putting strats on the Money Makers board.
Reading the pooled ratings works either way: a mod most players rate High (at least 3 votes, 60 %) counts as shared
High (mods.COMMUNITY_ACTIVE). Your own rules always win. Nothing here searches the trade site."""
import re
import secrets
import threading
import time

from . import board as B
from .config import SETTINGS, load_json, save_json

FILE = "community_mods.json"          # what was downloaded: {league, ratings, maps, players, ts}
SENT = "community_sent.json"          # {votes: {key: value}, maps, unmatched, pushed}
EVERY = 3600
UPLOAD_EVERY = 45 * 60      # 2.98.5: "Upload to community" - the board takes one batch per install per 45 min
VOTE_MIN, VOTE_SHARE = 3, 0.6

_lock = threading.Lock()


# Wording sweep (owner, 2026-11-30): who, what, when - the same words in Setup, Settings and the Dashboard.
# FINAL_LINES_V2 (owner, 2026-11-30). Best times need Community data sharing, a community name and Leaderboard times
# (leaderboard.sharing_on: "lb_share", off until you tick it), so the lines name that box.
SHARE_LINE = ("About once an hour, sends the StashOfExile2 community server your Mod "
              "Book ratings, map ranks, campaign zones missing from the built-in guide, and unrecognized mod lines. "
              "With a community name and Leaderboard times on, it also sends your best times, with class, level and "
              "deaths. Each send carries a random install ID, never your name, character or account. Turn it off any "
              "time in Settings › Privacy & community.")
# r97 (owner): Settings › Privacy & community is where you already are, so its line drops the "Turn it off" sentence
SHARE_LINE_HERE = SHARE_LINE.replace(" Turn it off any time in Settings › Privacy & community.", "")
SHARE_TITLE = "Share ratings, map ranks, new zones and unrecognized mod lines with the community?"
# Settings › Data sharing and Setup's last page: every box, Leaderboard times included, is off until you tick it
# (owner's line; an install from before keeps Leaderboard times on: migrations.lb_share_kept_340).
SHARE_SUB_SETTINGS = ("Each box is off until you tick it. Nothing is sold or used for ads. You get shared ratings and "
                      "map ranks either way.")
ON_SAY = "Community data sharing is on. You can turn it off any time in Settings › Privacy & community."
OFF_SAY = "Community data sharing is off. Nothing more is sent. You still get shared ratings and map ranks."
SHORT = ("Ratings, map ranks, new zones, unrecognized mod lines and, with a community name and Leaderboard "
         "times on, best times, about once an hour, with a random install ID. Never your name, character or account.")

# 2.69.1: what "Community data sharing" sends - said the same way in Settings and in the first-run question
WHAT = SHARE_LINE

# 2.89.2 (feedback): each thing sent, and what it's for. Keep this list TRUE - every
# new upload that rides on this switch gets a line here.
DETAILS = (
    ("Your Mod Book ratings", "the S-F tier you set for a mod. F means ignore.", "the pooled ratings that decide which mods "
     "matter"),
    ("Your map ranks", "the rank you gave a map", "the community map ranks"),
    ("Your best times", "map, boss, trial and act times with your class, level, deaths and league - under your "
     "community name, never your character's", "the Leaderboards, which you can turn off on their own"),
    ("Campaign zones the guide doesn't know", "the zone's name, its act and level", "the next update of the campaign "
     "guide"),
    ("Unrecognized mod lines", "the wording only, numbers as #, and the item's base type like Solar Amulet",
     "fixing them in the next update"),
    ("Strats you upload yourself", "only when you press Upload / Post - with rates in div per hour, never your totals",
     "the Farming Strategies and Strat Tracker boards"),
    ("Your community name, votes and reports", "only when you join, vote or report yourself", "the board itself"),
)
WHERE = ("All of it goes to the StashOfExile2 community server, run by the app's developer on Cloudflare, not to GGG. "
         "It is never sold or used for ads. The server keeps a scrambled, hashed copy of your IP address for one day to "
         "limit abuse, then deletes it. What you shared stays, but Leave removes your install ID from it, so it can't "
         "be linked to you.")
NEVER = ("Never sent to the community server: your name, character or account, your wealth, your items or stash. Bug reports go only when you press Report a "
         "bug, and you see every word first. Error reports have their own switch: Help improve Stash of Exile.")


def sharing():
    """Opt-in (2.69.1): only after you said yes."""
    return bool(SETTINGS.get("share_prices", False)) and bool(SETTINGS.get("share_asked"))


def cid():
    c = SETTINGS.get("contrib_id")
    if not (isinstance(c, str) and len(c) == 32):
        c = SETTINGS["contrib_id"] = secrets.token_hex(16)
        save_json("settings.json", SETTINGS)
    return c


def install_key():
    """owner 2026-11-30: this install's own secret. Sent (and kept hashed on the board) with the first batch; Leave needs
    it, so knowing an install id alone can't make the board forget that install."""
    k = SETTINGS.get("contrib_key")
    if not (isinstance(k, str) and len(k) == 64):
        k = SETTINGS["contrib_key"] = secrets.token_hex(32)
        save_json("settings.json", SETTINGS)
    return k


def leave(call=None):
    """Leave and delete my data, for this install: what it shared stays on the board, cut loose from it (prices, Mod
    Book ratings, map ranks, campaign zones, unrecognized mod lines); its Count me ID and error reports go.
    Then this PC gets new ids, so nothing sent later links back. -> (ok, d)"""
    if not B.configured():
        return False, "The community board isn't set up."
    body = {"cid": cid(), "key": install_key()}
    uid = SETTINGS.get("usage_id")
    if isinstance(uid, str) and len(uid) == 32:
        body["usage_id"] = uid
    ok, d = (call or B.call)("POST", "/install/leave", body=body)
    if ok:
        for k in ("contrib_id", "contrib_key", "usage_id"):
            SETTINGS.pop(k, None)
        save_json("settings.json", SETTINGS)
        save_json(SENT, {})
    return ok, d


def cached():
    d = load_json(FILE, {})
    return d if isinstance(d, dict) else {}


def sent_state():
    d = load_json(SENT, {})
    return d if isinstance(d, dict) else {}


# 2.121.1 (feedback: send unmatched_mods.txt to the cloud in a way that needs no input from anyone): the mod lines
# your price checks couldn't match ride on the same switch and the same hourly batch - no new option. Only the wording
# with every number as #, and the base type; never the item's name, never a note. The board publishes a line once
# two installs sent it (GET /mods/unmatched). n20261130zi: admins see
# the lines 3 or more installs sent on a read-only Review list; nothing matches them by itself.
_UM_OK = re.compile(r"^[\w #%+\-.,'():/]{3,100}$")
_UM_BASE = re.compile(r"^[\w ',.\-]{1,60}$")


def unmatched_line(line):
    """One unmatched_mods.txt line -> {"text", "base"} safe to share, or None."""
    from .mods import unmatched_text
    text, _, where = (line or "").rstrip("\n").partition("\t|")
    text = unmatched_text(text)                           # 3.4.0: never a header, separator or empty line
    if not text:
        return None
    t = re.sub(r"\d+(?:\.\d+)?", "#", text)
    t = re.sub(r"\(#-#\)", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    if not _UM_OK.match(t) or t.lower().startswith("note") or "~" in t or "#" not in t and len(t) > 80:
        return None
    m = re.match(r"^\s*.*\((.+)\)\s*$", where or "")
    base = m.group(1).strip() if m and not where.strip().startswith("closest") else ""
    return {"text": t, "base": base if _UM_BASE.match(base or "") else ""}


def unmatched_unsent(st=None, limit=100):
    """The shareable unmatched lines the board hasn't had from this install yet."""
    from .config import P
    st = st if st is not None else sent_state()
    done = set(st.get("unmatched") or [])
    out, seen = [], set()
    try:
        with open(P("unmatched_mods.txt"), encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except OSError:
        return []
    for line in lines:
        u = unmatched_line(line)
        if u and u["text"] not in done and u["text"] not in seen:
            seen.add(u["text"])
            out.append(u)
    return out[-limit:]


def vote_changes(rules, before):
    """Your Mod book rules -> the votes that changed since the last sync ({key, value}; None = you cleared it)."""
    out = [{"key": k, "value": v} for k, v in rules.items() if before.get(k) != v and v in ("high", "normal", "ignore")]
    out += [{"key": k, "value": None} for k in before if k not in rules]
    return out[:400]


def drop_waiting():
    """d11 (owner, 2026-11-30): sharing turned off or back on - what was seen before now is never sent. Unrecognized
    mod lines and campaign zones collected so far are marked as handled, so turning sharing back on
    sends only what is seen after that. Ratings and ranks are your current choices and are sent as they stand."""
    st = sent_state()
    st["unmatched"] = (list(st.get("unmatched") or []) + [u["text"] for u in unmatched_unsent(st, limit=10000)])[-2000:]
    save_json(SENT, st)
    try:
        from . import campaign as CP
        CP.pooled(CP.to_pool())
    except Exception:
        from . import buglog
        buglog.caught()


def push(market, rules, call=None):
    """Send this hour's summary + rule changes. -> (True, how many prices) / (False, why)."""
    if not B.configured() or not sharing():
        return False, "off"
    from .privacy import is_private_league                 # 2.89.3: a private league's numbers never go up
    if is_private_league(SETTINGS.get("league")):
        return False, "off"
    league = SETTINGS.get("league") or ""
    st = sent_state()
    votes = vote_changes(dict(rules), st.get("votes", {}))
    from .maplib import ranks as map_ranks                # 2.32.0: your map ranks count as your vote too
    mine_maps = map_ranks()
    before = st.get("maps", {})
    maps = [{"name": k, "rank": v} for k, v in mine_maps.items() if before.get(k) != v]
    maps += [{"name": k, "rank": None} for k in before if k not in mine_maps]
    from . import campaign as CP                          # 2.77.0: campaign zones the guide pack didn't know
    zones = CP.to_pool()
    unmatched = unmatched_unsent(st)                      # 2.121.1
    if not votes and not maps and not zones and not unmatched:
        return True, 0
    ok, d = (call or B.call)("POST", "/mods/batch", body={"cid": cid(), "key": install_key(), "league": league,
                                                         "votes": votes, "maps": maps[:400], "zones": zones,
                                                         "unmatched": unmatched})
    if not ok:
        if "too soon" not in str(d):                      # 3.3.0: a refused send is written down, never silent
            from . import buglog
            buglog.record("net", "community data send", str(d)[:200])
        return False, d
    CP.pooled(zones)
    st["pushed"] = time.time()
    st["votes"] = {k: v for k, v in dict(rules).items() if v in ("high", "normal", "ignore")}
    st["maps"] = dict(mine_maps)
    st["unmatched"] = (list(st.get("unmatched") or []) + [u["text"] for u in unmatched])[-2000:]
    save_json(SENT, st)
    return True, len(votes) + len(maps)


def upload_wait(now=None):
    """2.98.5: seconds until the next upload is allowed (0 = now). Matches the board's own limit, so a button
    can't be used to spam it."""
    last = float(sent_state().get("pushed", 0) or 0)
    return max(0, int(UPLOAD_EVERY - ((now or time.time()) - last)))


def maps_unsent():
    """2.98.5: how many of your map ranks the board doesn't have yet."""
    from .maplib import ranks as map_ranks
    mine, before = map_ranks(), sent_state().get("maps", {})
    return sum(1 for k, v in mine.items() if before.get(k) != v) + sum(1 for k in before if k not in mine)


# ---------------------------------------------------------------- what everyone pooled
# 2.137.0 (feedback: protect the database against malware, especially when the data is
# downloaded daily): what comes down is only ever data - parsed as JSON, never run - and each row is
# checked again here: plain numbers and short plain text only (letters, digits, a few marks; no control characters,
# no < > { } ` $ \\), at most MAX_ROWS rows. Anything else is dropped before it's saved.
MAX_ROWS = 20000
_SAFE_TEXT = re.compile(r"^[^\x00-\x1f\x7f<>{}`$\\]{0,160}$")


def safe_value(v, depth=0):
    if v is None or isinstance(v, bool):
        return True
    if isinstance(v, (int, float)):
        return v == v and abs(v) < 1e15                  # (no NaN, nothing absurd)
    if isinstance(v, str):
        return bool(_SAFE_TEXT.match(v))
    if isinstance(v, (list, tuple)) and depth < 2:
        return len(v) <= 40 and all(safe_value(x, depth + 1) for x in v)
    if isinstance(v, dict) and depth < 2:
        return len(v) <= 40 and all(isinstance(k, str) and _SAFE_TEXT.match(k) and safe_value(x, depth + 1)
                                    for k, x in v.items())
    return False


def safe_rows(rows):
    """Only the rows that are plain data (see above)."""
    if not isinstance(rows, list):
        return []
    return [r for r in rows[:MAX_ROWS] if safe_value(r)]


def pull(call=None):
    """Download the community ratings and map ranks, and how many installs share. -> (True, data) / (False, why).
    3.4.1 (compliance): no pooled prices come down any more."""
    if not B.configured():
        return False, "off"
    league = SETTINGS.get("league") or ""
    ok, s = (call or B.call)("GET", "/mods/stats", {"league": league})
    if not ok:
        return False, s
    ok2, r = (call or B.call)("GET", "/mods/ratings")
    ok3, mp = (call or B.call)("GET", "/maps/ratings")
    num = lambda x: x if isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x < 1e9 else 0   # noqa: E731
    d = {"league": league, "players": num(s.get("players", 0)),
         "active": num(s.get("active")) if s.get("active") is not None else None,
         "ratings": safe_rows(r.get("ratings", [])) if ok2 else cached().get("ratings", []),
         "maps": safe_rows(mp.get("maps", [])) if ok3 else cached().get("maps", []), "ts": time.time()}
    save_json(FILE, d)
    return True, d


def rated_high():
    """Mod book key -> (High votes, all votes) for the mods most players rate High."""
    out = {}
    for row in cached().get("ratings", []):
        try:
            key, high, normal, ignore = row
        except (TypeError, ValueError):
            continue
        total = (high or 0) + (normal or 0) + (ignore or 0)
        if total >= VOTE_MIN and (high or 0) / total >= VOTE_SHARE:
            out[key] = (high, total)
    return out


def installs():
    """2.133.0: (installs that ever shared, active in the last 7 days) from the last sync, or None before one."""
    d = cached()
    if not d.get("ts"):
        return None
    return int(d.get("players") or 0), d.get("active")


# ---------------------------------------------------------------- the hourly sync
def sync(market, rules, apply=None):
    """push + pull, one at a time. apply() is called after new data arrived (re-learn, repaint)."""
    if not _lock.acquire(blocking=False):
        return None
    try:
        res = push(market, rules)
        got = pull()
        if got[0] and apply:
            apply()
        return res, got
    finally:
        _lock.release()
