"""Demo mode (3.4.1, owner: README screenshots without real data).

Started only by the launch flag --demo, and only when a demo pack sits next to the app (demo-pack/). Release builds ship
no pack, so the flag does nothing there but say so.

- Data: a fresh copy of demo-pack/data in a new folder under the system's temp folder, made at every start. The real
  data folder, and the data_location.txt pointer that can move it, are never read or written.
- Network: every web request is answered from demo-pack/net/routes.json. A request with no route fails as if the PC
  were offline, so nothing is sent anywhere and no real player names come back.
- Every name in the pack is made up.
"""
import json
import os
import re
import sys
import tempfile

ON = "--demo" in sys.argv
PACK_DIR = "demo-pack"
WHY = [""]                       # (why demo mode couldn't start, for the start-up message)
ROUTES = []                      # [(method, compiled url pattern, status, body bytes, content type)]


def pack_dir(app_dir):
    return os.path.join(app_dir, PACK_DIR)


def data_dir(app_dir):
    """A new folder with a copy of the pack's data. -> its path, or None (WHY says why)."""
    import shutil
    src = os.path.join(pack_dir(app_dir), "data")
    if not os.path.isdir(src):
        WHY[0] = f"Demo mode needs the demo pack next to the app: {pack_dir(app_dir)}"
        return None
    d = tempfile.mkdtemp(prefix="StashOfExile2-demo-")
    shutil.copytree(src, d, dirs_exist_ok=True)
    try:
        freshen(d)
    except (OSError, ValueError):
        pass                                           # (old dates still show; nothing else depends on it)
    return d


TIME_KEYS = {"ts", "t", "at", "time", "start", "end", "priced_at", "last_sync"}


def _shift(x, by):
    if isinstance(x, dict):
        return {k: (v + by if k in TIME_KEYS and isinstance(v, (int, float)) and v > 1.5e9 else _shift(v, by))
                for k, v in x.items()}
    if isinstance(x, list):
        return [_shift(v, by) for v in x]
    return x


def freshen(d):
    """The pack's dates move to now: every time field moves by (now - when the pack was made), so the history
    ends today. The app's version is marked seen, so no welcome card covers the shot."""
    import time
    with open(os.path.join(d, "pack.json"), encoding="utf-8") as f:
        made = float(json.load(f)["made"])
    by = int(time.time() - made)
    for name in os.listdir(d):
        p = os.path.join(d, name)
        if name.endswith(".jsonl"):
            with open(p, encoding="utf-8") as f:
                rows = [_shift(json.loads(line), by) for line in f if line.strip()]
            with open(p, "w", encoding="utf-8") as f:
                f.writelines(json.dumps(r) + "\n" for r in rows)
        elif name.endswith(".json") and name != "pack.json":
            with open(p, encoding="utf-8") as f:
                data = _shift(json.load(f), by)
            if name == "settings.json":
                from . import __version__
                data["seen_version"] = data["whatsnew_lead"] = __version__
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f)


def load_routes(app_dir):
    path = os.path.join(pack_dir(app_dir), "net", "routes.json")
    try:
        with open(path, encoding="utf-8") as f:
            spec = json.load(f)
    except (OSError, ValueError):
        spec = []
    ROUTES.clear()
    base = os.path.join(pack_dir(app_dir), "net")
    for r in spec:
        body = r.get("json")
        if "files" in r:                               # (several answers, taken in turn: prices that differ)
            data = []
            for name in r["files"]:
                with open(os.path.join(base, name), "rb") as f:
                    data.append(f.read())
        elif "file" in r:
            with open(os.path.join(base, r["file"]), "rb") as f:
                data = f.read()
        else:
            data = json.dumps(body if body is not None else {}).encode("utf-8")
        ROUTES.append((r.get("method", "GET").upper(), re.compile(r["url"]), int(r.get("status", 200)), data,
                       r.get("type", "application/json")))


TURN = {}                                              # route -> answers given (routes with "files")
_AGO = re.compile(rb"@ago:(\d+)@")


def ago(data):
    """@ago:3600@ in a canned answer -> that many seconds before now, as the trade site writes a time."""
    if b"@ago:" not in data:
        return data
    import time
    return _AGO.sub(lambda m: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - int(m.group(1))))
                    .encode(), data)


def answer(method, url):
    """-> a requests.Response from the pack, or None (no route: offline)."""
    import requests
    for i, (m, pat, status, data, ctype) in enumerate(ROUTES):
        if m in (method.upper(), "*") and pat.search(url):
            if isinstance(data, list):
                TURN[i] = TURN.get(i, -1) + 1
                data = data[TURN[i] % len(data)]
            r = requests.models.Response()
            r.status_code, r._content, r.url, r.encoding = status, ago(data), url, "utf-8"
            r.headers = requests.structures.CaseInsensitiveDict({"Content-Type": ctype})
            return r
    return None


def install(app_dir):
    """Every request through the requests library is answered from the pack or fails as offline."""
    import requests
    load_routes(app_dir)

    def request(self, method, url, *a, **kw):
        params = kw.get("params") if "params" in kw else (a[0] if a else None)
        try:                                           # (the query is part of what a route matches)
            full = requests.Request(method, str(url), params=params).prepare().url
        except Exception:
            full = str(url)
        r = answer(method, full)
        if r is None:
            raise requests.ConnectionError(f"Demo mode: offline ({method} {url})")
        return r

    requests.sessions.Session.request = request
