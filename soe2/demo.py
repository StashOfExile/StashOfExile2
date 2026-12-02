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
    return d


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
        if "file" in r:
            with open(os.path.join(base, r["file"]), "rb") as f:
                data = f.read()
        else:
            data = json.dumps(body if body is not None else {}).encode("utf-8")
        ROUTES.append((r.get("method", "GET").upper(), re.compile(r["url"]), int(r.get("status", 200)), data,
                       r.get("type", "application/json")))


def answer(method, url):
    """-> a requests.Response from the pack, or None (no route: offline)."""
    import requests
    for m, pat, status, data, ctype in ROUTES:
        if m in (method.upper(), "*") and pat.search(url):
            r = requests.models.Response()
            r.status_code, r._content, r.url, r.encoding = status, data, url, "utf-8"
            r.headers = requests.structures.CaseInsensitiveDict({"Content-Type": ctype})
            return r
    return None


def install(app_dir):
    """Every request through the requests library is answered from the pack or fails as offline."""
    import requests
    load_routes(app_dir)

    def request(self, method, url, *a, **kw):
        r = answer(method, str(url))
        if r is None:
            raise requests.ConnectionError(f"Demo mode: offline ({method} {url})")
        return r

    requests.sessions.Session.request = request
