"""The link safety scan: asks Cloudflare's malware-blocking DNS whether a link's site is known as unsafe. No tkinter.

Only the site name goes out, never the full link. An answer is kept on this PC for a day. A link is clickable only
after a safe answer; no answer yet, or no answer at all, keeps it unclickable.

ON is the one switch, shown nowhere in the app. The owner's privacy line went in on 9 Dec, so it is on. With it off, a
link typed or pasted into the app is saved but held as not checked yet: not clickable, not posted to the board.
Links the app got before, or from the board, keep working with the basic check in links.py."""
import json
import re
import threading
import time
import urllib.parse
import urllib.request

from . import links as LK

ON = True                           # owner 9 Dec: privacy line in, scan on

DOH = "https://security.cloudflare-dns.com/dns-query"
DAY = 86400
FILE = "linkscan.json"
HELD_MAX = 500

SAFE, BLOCKED, UNKNOWN = "safe", "blocked", "unknown"
OFF, HELD, CHECKING, BAD = "off", "held", "checking", "bad"

# What a link that can't be opened says on hover
WORDS = {HELD: "Not checked yet", CHECKING: "Checking link", UNKNOWN: "Couldn't check link",
         BLOCKED: "Blocked: unsafe site"}

_BLOCK_NOTE = re.compile(r"EDE\((?:15|16|17)\)")      # Blocked, Censored, Filtered
_lock = threading.Lock()
_mem = {"data": None, "failed": {}, "asking": set()}


def answer(data):
    """Cloudflare's JSON answer -> SAFE, BLOCKED or UNKNOWN. It answers 0.0.0.0 for a site it blocks; a blocked or
    filtered marker in the answer's comments counts the same."""
    if not isinstance(data, dict) or data.get("Status") != 0:
        return UNKNOWN
    notes = data.get("Comment")
    notes = " ".join(map(str, notes)) if isinstance(notes, list) else str(notes or "")
    if _BLOCK_NOTE.search(notes):
        return BLOCKED
    ans = [a for a in data.get("Answer") or [] if isinstance(a, dict)]
    if any((a.get("type") == 1 and a.get("data") == "0.0.0.0") or (a.get("type") == 28 and a.get("data") == "::")
           for a in ans):
        return BLOCKED
    return SAFE if any(a.get("type") == 1 for a in ans) else UNKNOWN


def _fetch(url):
    import os
    if os.environ.get("SOE2_NO_BOARD"):              # tests/runall.sh: tests never reach the network
        raise RuntimeError("no network in tests")
    from ..config import APP_UA
    req = urllib.request.Request(url, headers={"accept": "application/dns-json", "User-Agent": APP_UA})
    with urllib.request.urlopen(req, timeout=6) as r:
        return json.loads(r.read(20000).decode("utf-8"))


def query_url(host):
    return f"{DOH}?name={urllib.parse.quote(host, safe='.-')}&type=A"


def ask(host, fetch=None):
    """One request for one site name -> SAFE, BLOCKED or UNKNOWN. Any failure is UNKNOWN."""
    try:
        return answer((fetch or _fetch)(query_url(host)))
    except Exception:                                # offline, refused, a bad answer: the link stays unclickable
        from .. import buglog
        buglog.caught()
        return UNKNOWN


# ---------------------------------------------------------------- kept on this PC
def _load():
    from ..config import load_json
    d = load_json(FILE, {})
    return d if isinstance(d, dict) else {}


def _save(d):
    from ..config import save_json
    save_json(FILE, d)


def _data():
    if _mem["data"] is None:
        d = _load()
        hosts = d.get("hosts") if isinstance(d.get("hosts"), dict) else {}
        held = [u for u in d.get("held") or [] if isinstance(u, str)]
        _mem["data"] = {"hosts": hosts, "held": held}
    return _mem["data"]


def forget():
    """Tests: drop what this run has read."""
    _mem.update(data=None, failed={}, asking=set())


def known(host, now=None):
    """SAFE or BLOCKED from an answer less than a day old, else None."""
    k = _data()["hosts"].get(host)
    now = time.time() if now is None else now
    if isinstance(k, dict) and k.get("v") in (SAFE, BLOCKED) and now - float(k.get("at") or 0) < DAY:
        return k["v"]
    return None


def remember(host, v, now=None):
    if v not in (SAFE, BLOCKED):
        _mem["failed"][host] = time.time() if now is None else now
        return
    with _lock:
        d = _data()
        d["hosts"][host] = {"v": v, "at": time.time() if now is None else now}
        _mem["failed"].pop(host, None)
        _save(d)


def hold(url):
    """A link typed or pasted into the app while the scan is off: saved as not checked yet."""
    if ON or not url:
        return False
    with _lock:
        d = _data()
        if url in d["held"]:
            return True
        d["held"] = (d["held"] + [url])[-HELD_MAX:]
        _save(d)
    return True


def held(url):
    return bool(url) and url in _data()["held"]


# ---------------------------------------------------------------- what a page asks
def state(url, field, now=None):
    """BAD, HELD, OFF, CHECKING, UNKNOWN, SAFE or BLOCKED."""
    if LK.check(url, field) != LK.OK:
        return BAD
    if not ON:
        return HELD if held(url) else OFF
    host = LK.host_of(url)
    k = known(host, now)
    if k:
        return k
    return UNKNOWN if host in _mem["failed"] else CHECKING


def clickable(url, field):
    return state(url, field) in (SAFE, OFF)


postable = clickable


def want(url, field, done=None, fetch=None, wait=False):
    """Ask about a link's site once, in the background, when the scan is on and there is no answer yet. done(state)
    runs on that thread; the page moves it to its own."""
    if state(url, field) not in (CHECKING, UNKNOWN):
        return False
    host = LK.host_of(url)
    with _lock:
        if host in _mem["asking"]:
            return False
        _mem["asking"].add(host)

    def run():
        try:
            remember(host, ask(host, fetch))
        finally:
            _mem["asking"].discard(host)
        if done:
            done(state(url, field))
    t = threading.Thread(target=run, daemon=True)
    t.start()
    if wait:
        t.join()
    return True


def postable_sources(sources):
    """A strat's sources as sent to the board: a source whose link isn't postable stays on this PC."""
    return [x for x in sources or [] if not isinstance(x, dict) or postable(x.get("url"), "source")]


def import_sources(sources):
    """A strat file's sources: a link that fails the check in links.py is left out, the rest are held like typed
    ones."""
    out = []
    for x in sources or []:
        if isinstance(x, dict) and x.get("url"):
            if LK.check(x["url"], "source") != LK.OK:
                continue
            hold(x["url"])
        out.append(x)
    return out
