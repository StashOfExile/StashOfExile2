"""Usage Statistics, the app's side: the switch, the counts file and the weekly send. The counting rules are in
soe2/core/usagestats.py.

  on() / set_on(value)  the switch, Settings › Privacy & community; off by default
  note(kind, name)      one page opened or tool used; does nothing while the switch is off. Any thread.
  send_due(call)        sends the last full week, if there is one and the switch is on. Never raises.
  start(root)           send_due on a background thread a minute after start, then every hour

Nothing is sent with an ID. A week that fails to send is tried again next hour, until the week after replaces it."""
import threading

from .. import buglog
from ..config import APP_VERSION, SETTINGS, load_json, save_json
from ..core import usagestats as US

NAME = "Usage Statistics"
LINE = "Once a week, sends which pages you opened and which tools you used, and how often. Nothing else."   # owner
FILE = "usage_stats.json"
KEY = "usage_stats"               # the switch, in settings.json
PATH = "/usage/week"
EVERY = 3600                      # seconds between checks for a week to send
_lock = threading.Lock()
_sending = threading.Lock()


def on():
    return bool(SETTINGS.get(KEY, False))


def set_on(value):
    """Off also deletes the counts kept so far: nothing waits to be sent."""
    SETTINGS[KEY] = bool(value)
    save_json("settings.json", SETTINGS)
    if not value:
        with _lock:
            save_json(FILE, {})


def note(kind, name):
    if not on():
        return
    try:
        with _lock:
            save_json(FILE, US.count(kind, name, load_json(FILE, {}), US.this_week()))
    except Exception:
        buglog.caught()


def send_due(call=None):
    if not on() or not _sending.acquire(blocking=False):
        return False
    try:
        from .. import board as B
        if call is None:
            if not B.configured():
                return False
            call = B.call
        with _lock:
            state = US.roll(load_json(FILE, {}), US.this_week())
            save_json(FILE, state)
        body = US.report(state, APP_VERSION)
        if body is None:
            return False
        ok, _got = call("POST", PATH, body=body)
        if ok:
            with _lock:
                save_json(FILE, US.sent(load_json(FILE, {}), body["week"]))
        return bool(ok)
    except Exception:
        buglog.caught()
        return False
    finally:
        _sending.release()


def start(root):
    def tick():
        threading.Thread(target=send_due, daemon=True).start()
        try:
            root.after(EVERY * 1000, tick)
        except Exception:
            buglog.caught()
    try:
        root.after(60_000, tick)
    except Exception:
        buglog.caught()
