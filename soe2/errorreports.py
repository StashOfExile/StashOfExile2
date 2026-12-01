"""2.137.0: Error reports (feedback: send error log data to the server so bugs and issues can be handled
automatically, debug and trade errors included).

Off until you say yes - its own switch (Settings › Privacy & community › Error reports, "error_reports"; asked once
in the Feature Picker or, if that's done, once at start: "error_asked"). A no is final and never asked again.

Once an hour the app reads its own log (app_log.txt, already cleaned by buglog: no folders, no names) and sends the
community board one line per KIND of error, with how many times it happened since the last send:
  * kind   - error / crash / freeze / slow / net (trade site and other web errors) / caught / debug
  * place  - where in the code (file:function:line) or the log's short fixed words ("HTTP 400 trade search")
  * etype  - the error's type (ValueError) - never its message
  * frames - up to 6 code places (file:function:line) it passed through
  * msg    - trade site errors only: the site's short answer ("Unknown stat provided: explicit.stat_123")
Every field must match a narrow pattern (letters, digits, a few marks) or the line isn't sent. Never sent: error
messages, items, prices, chat, your names, file paths, the web address asked. Nothing is sent while it's off."""
import re
import threading

from .config import SETTINGS, load_json, save_json

STATE = "error_sent.json"        # {"last": newest log time sent, "sent": n}
POOLED = "error_reports.json"    # board admins only: everyone's reports, kept in this PC's data folder - never the repo
POOL_EVERY = 86400
EVERY = 3600
MAX_ITEMS = 50
KINDS = ("error", "crash", "freeze", "slow", "net", "caught", "debug")
_PLACE = re.compile(r"^[A-Za-z0-9 _.:()/'#,-]{1,80}$")
_TYPE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]{0,60}$")
_FRAME = re.compile(r"^[A-Za-z0-9_.-]{1,40}:[A-Za-z0-9_<>.-]{1,60}:\d{1,6}$")
_MSG = re.compile(r"^[A-Za-z0-9 _.:,'()#/-]{0,120}$")
_HEAD = re.compile(r"^--- (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\s+v(\S+)\s+\[(\w+)\]\s+(.*)$")
_TB = re.compile(r'File "([^"]+)", line (\d+), in (\S+)')
_SHORT = re.compile(r"^\s+([A-Za-z0-9_.-]{1,40}):([A-Za-z0-9_<>.-]{1,60}):(\d{1,6})\s*$")
_LAST = re.compile(r"^([A-Za-z_][A-Za-z0-9_.]{0,60})(?::|$)")
_SITE_MSG = re.compile(r'"message"\s*:\s*"([^"]{1,200})"')
_lock = threading.Lock()

# d10 (owner, 2026-11-30): the switch's one name and the line under it, the same in Setup and Settings.
NAME = "Help improve Stash of Exile"
LINE = ("Sends an error report when something breaks: where in the app, the type of error, how often, your app "
        "version, your Windows version or Linux, and a random install ID. Never your name, character or account. Turn it off in "
        "Settings › Privacy & community.")
LINE_HERE = LINE.replace(" Turn it off in Settings › Privacy & community.", "")   # r97 (owner): Settings' own line
NEVER = ("Error reports never include your name, character or account, your items, or your chat messages. Reports go "
         "only to the StashOfExile2 community server and are never published.")
ON_SAY = (f"{NAME} is on. An error report is sent when something breaks. You can turn it off any time in "
          "Settings › Privacy & community.")
OFF_SAY = f"{NAME} is off. No error reports are sent."

# What Settings and the question say - keep it TRUE: every field sent gets a line here.
# FINAL_LINES_V2 item 2: one fact per line, as (label, text). "Where" is the log entry's place (a fixed task name or
# file:function:line) and up to 6 file:function:line frames, so it names the function too.
WHAT = LINE
DETAILS = (
    ("Where", "what the app was doing, and the file, function and line in the app's code where it broke."),
    ("Error type", "the kind of error."),
    ("How often", "how many times each kind happened since the last report."),
    ("Also sent", "your app version, and your Windows version or Linux."),
    ("Trade site errors", "only its fixed messages, like \"Unknown stat provided\", with the code of the stat it "
     "didn't know."),
    ("Install ID", "a random ID made on this PC. It also goes with what you share. Leave and "
     "delete my data removes it."),
)


def on():
    return bool(SETTINGS.get("error_reports", False)) and bool(SETTINGS.get("error_asked"))


def asked():
    return bool(SETTINGS.get("error_asked"))


def set_on(value):
    SETTINGS["error_reports"] = bool(value)
    SETTINGS["error_asked"] = True
    save_json("settings.json", SETTINGS)


def _name(path):
    return re.split(r"[\\/]", path or "?")[-1]


def _endpoint(note):
    """The web address -> a fixed word for what was asked (never the address itself)."""
    n = note or ""
    for key, word in (("/trade2/search", "trade search"), ("/trade2/fetch", "trade fetch"),
                      ("/trade2/exchange", "trade exchange"), ("/trade2/data", "trade data"), ("/trade", "trade site"),
                      ("poe.ninja", "poe.ninja"), ("github", "GitHub"), ("workers.dev", "community board")):
        if key in n:
            return word
    return "web"


# d11 (owner, 2026-11-30): the trade site's reply can never carry item text, a character name or a chat line. Only a
# reply that starts with one of these fixed phrases is sent; after a colon only stat ids pass. Anything else is "other".
SITE_REPLIES = ("Unknown stat provided", "Invalid query", "Query is too complex", "Rate limit exceeded",
                "Unknown filter", "Unknown category", "Too many", "Invalid search", "Invalid stat")
_STAT_ID = re.compile(r"^[a-z_]+\.[a-z0-9_.|]+$")


def site_reply(text):
    """The trade site's error reply -> what an error report may carry: a known fixed phrase, plus stat ids after a
    colon; "other" for any other reply; "" when there is none."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if not t:
        return ""
    head, _sep, tail = t.partition(":")
    head = head.strip().rstrip(".")
    known = next((k for k in SITE_REPLIES if head.lower() == k.lower() or
                  (k in ("Too many", "Invalid search", "Invalid stat") and head.lower().startswith(k.lower()))), None)
    if known is None or not re.fullmatch(r"[A-Za-z ]{1,60}", head):
        return "other"
    ids = [x for x in re.split(r"[\s,]+", tail.strip()) if x]
    ids = [x for x in ids if _STAT_ID.match(x)][:3]
    return (head + (": " + ", ".join(ids) if ids else ""))[:120]


def item(header, body):
    """One app_log.txt entry -> (time, {kind, place, etype, frames, msg}) safe to send, or None."""
    m = _HEAD.match(header or "")
    if not m:
        return None
    when, kind, place = m.group(1), m.group(3), m.group(4).strip()
    if kind not in KINDS:
        return None
    lines = (body or "").splitlines()
    etype, frames, msg = "", [], ""
    if kind == "net":
        status = re.match(r"(HTTP \d{3}|rate limit)", place)
        place = (status.group(1) if status else "web") + " " + _endpoint(body)
        sm = _SITE_MSG.search(body or "")
        if sm:
            msg = site_reply(sm.group(1))
    elif kind == "debug":
        pass                                            # the place only: a debug entry's detail can hold anything
    else:
        for ln in lines:
            tm = _TB.search(ln)
            if tm:
                frames.append(f"{_name(tm.group(1))}:{tm.group(3)}:{tm.group(2)}")
                continue
            sm = _SHORT.match(ln)
            if sm:
                frames.append(f"{sm.group(1)}:{sm.group(2)}:{sm.group(3)}")
        for ln in reversed([x.strip() for x in lines if x.strip()]):
            if ln.startswith(("File ", "Traceback")) or _SHORT.match(" " + ln):
                continue
            lm = _LAST.match(ln)
            if lm and lm.group(1).split(".")[-1][:1].isupper():
                etype = lm.group(1)
            break
        frames = frames[-6:]
    it = {"kind": kind, "place": place[:80], "etype": etype, "frames": frames, "msg": msg}
    if not _PLACE.match(it["place"]) or (etype and not _TYPE.match(etype)) or not all(_FRAME.match(f) for f in frames):
        return None
    return when, it


def collect(text, since=""):
    """app_log.txt text -> (items to send, newest time) - one per kind of error, counted, newer than `since`."""
    from .buglog import entries
    pooled, newest = {}, since
    for h, b in entries(text or ""):
        hm = _HEAD.match(h or "")
        if not hm or (since and hm.group(1) <= since):
            continue
        newest = max(newest, hm.group(1))
        got = item(h, b)
        if not got:
            continue
        _when, it = got
        key = (it["kind"], it["place"], it["etype"], tuple(it["frames"]), it["msg"])
        if key in pooled:
            pooled[key]["n"] += 1
        else:
            pooled[key] = dict(it, n=1)
    return list(pooled.values())[:MAX_ITEMS], newest


def _os():
    import sys
    if sys.platform == "win32":
        import platform
        return "win" + re.sub(r"[^0-9.]", "", platform.release() or "")[:10]
    return "linux" if sys.platform.startswith("linux") else "mac"


def send(post=None):
    """One send (on a background thread). -> how many kinds were sent, or None when nothing went."""
    from .config import UI_OVERHAUL
    if UI_OVERHAUL or not on():
        return None
    from . import board as B
    from . import buglog
    from .communitymods import cid
    if not B.configured():
        return None
    with _lock:
        st = load_json(STATE, {}) or {}
        items, newest = collect(buglog._read("app_log.txt", 400000), st.get("last", ""))
        if not items:
            return 0
        from .config import APP_VERSION
        body = {"cid": cid(), "v": str(APP_VERSION), "os": _os(), "items": items}
        ok, _res = (post or B.call)("POST", "/errors", body=body)
        if not ok:
            return None
        st["last"], st["sent"] = newest, int(st.get("sent", 0)) + len(items)
        save_json(STATE, st)
        return len(items)


def preview():
    """What the next send would carry, as text - Settings › What's sent shows this word for word."""
    from . import buglog
    st = load_json(STATE, {}) or {}
    items, _n = collect(buglog._read("app_log.txt", 400000), st.get("last", ""))
    if not items:
        return "Nothing to send - no new errors since the last send."
    out = []
    for it in items:
        bits = [f"[{it['kind']}] {it['place']}"]
        if it["etype"]:
            bits.append(it["etype"])
        if it["msg"]:
            bits.append(f"\"{it['msg']}\"")
        if it["frames"]:
            bits.append("< " + " < ".join(it["frames"]))
        out.append("  ".join(bits) + f"  x{it['n']}")
    return "\n".join(out)


def admin():
    """True when this app is signed in to the board as an admin (the admin key was entered here)."""
    from . import board as B
    try:
        return bool(B.configured() and B.signed_in() and (B.session().get("user") or {}).get("admin"))
    except Exception:
        return False


def fetch_pool(call=None, force=False):
    """Board admins: everyone's error reports -> error_reports.json in this PC's data folder, once a day. Only the
    board's admin check lets it through; nothing else (no workflow, no key) can read them. -> rows saved, or None."""
    if not admin():
        return None
    old = load_json(POOLED, {}) or {}
    import time
    if not force and time.time() - float(old.get("ts") or 0) < POOL_EVERY:
        return None
    from . import board as B
    ok, d = (call or B.call)("GET", "/errors")
    if not ok or not isinstance(d, dict):
        return None
    rows = [r for r in (d.get("errors") or [])[:1000] if safe_row(r)]
    seen = {_key(r) for r in old.get("errors") or [] if isinstance(r, dict)}
    new = [r for r in rows if _key(r) not in seen]
    save_json(POOLED, {"ts": time.time(), "errors": rows, "new": len(new)})
    return len(new)


def _key(r):
    return (r.get("kind"), r.get("place"), r.get("type"), r.get("frames"), r.get("msg"))


def safe_row(r):
    """2.137.0: a downloaded report row, checked against the same narrow patterns as an upload - anything else is
    dropped before it's saved (the board checks too; this is the second lock)."""
    if not isinstance(r, dict) or r.get("kind") not in KINDS:
        return False
    frames = [f for f in str(r.get("frames") or "").split(" < ") if f]
    nums = all(isinstance(r.get(k), int) and not isinstance(r.get(k), bool) and 0 <= r.get(k) < 10 ** 12
               for k in ("n", "installs", "first", "last"))
    vers = all(re.match(r"^[0-9?][0-9.]{0,14}$", str(r.get(k) or "?")) for k in ("first_v", "last_v"))
    return bool(nums and vers and _PLACE.match(str(r.get("place") or "")) and
                (not r.get("type") or _TYPE.match(str(r["type"]))) and all(_FRAME.match(f) for f in frames[:6]) and
                len(frames) <= 6 and _MSG.match(str(r.get("msg") or "")) and
                re.match(r"^((win|linux|mac)[0-9._-]{0,20})?$", str(r.get("os") or "")))

