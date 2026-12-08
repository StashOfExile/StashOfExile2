"""3.3.0 owner: poe.ninja's economy prices through the community board (board/src/index.js, ninjaProxy). poe.ninja's
API page asks desktop apps to call it through their own server; the board keeps one copy per league and type for
5 minutes and every app shares it. When the board doesn't answer, the app asks poe.ninja itself, so prices never
stop. SOE2_NINJA (tests) points both at a local server."""
import os
import threading
import time

import requests

DIRECT = "https://poe.ninja"
KEEP = 300                       # seconds: the board's own max-age; the same list is never asked for again sooner
_kept, _lock = {}, threading.Lock()


def _key(path, params):
    return path, tuple(sorted((str(k), str(v)) for k, v in (params or {}).items()))


def forget():
    """Drop every kept answer (tests)."""
    with _lock:
        _kept.clear()


def bases():
    """The addresses to try, in order: the board's /ninja, then poe.ninja itself."""
    env = os.environ.get("SOE2_NINJA")
    if env:
        return [env.rstrip("/")]
    out = []
    try:
        from . import board
        if board.configured():
            out.append(board.url() + "/ninja")
    except Exception:
        pass
    return out + [DIRECT]


def get(path, params=None, headers=None, timeout=20):
    """GET poe.ninja's path ("/poe2/api/economy/...") -> the requests.Response of the first address that answers.
    A board that fails (no answer, or anything but 200) hands over to the next; poe.ninja's own answer is returned
    as it is."""
    last = None
    tries = bases()
    key = _key(path, params)
    with _lock:
        had = _kept.get(key)
    if had and time.time() - had[0] < KEEP:
        return had[1]
    for i, base in enumerate(tries):
        try:
            hd = dict(headers or {})
            if base.endswith("/ninja"):
                hd["X-SOE2"] = "1"                   # (3.4.1: the board answers only the app's own requests)
            r = requests.get(base + path, params=params, headers=hd, timeout=timeout)
        except requests.RequestException as e:
            last = e
            if i == len(tries) - 1:
                raise
            continue
        if base.endswith("/ninja"):                  # (the board's word on trade site requests rides on its answer)
            from .online import tradeswitch
            tradeswitch.heard(getattr(r, "headers", None))
        if r.status_code != 200 and i < len(tries) - 1:   # (3.3.0: a board without the route said 401 - any
                                                          # answer but a price list goes to the next address)
            last = r
            continue
        if r.status_code == 200 and base.endswith("/ninja"):
            with _lock:
                _kept[key] = (time.time(), r)
        return r
    if isinstance(last, Exception):
        raise last
    return last
