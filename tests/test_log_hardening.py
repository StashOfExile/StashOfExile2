"""n20261210r8: log hardening. What the log, bug and error reports, settings backups and exports keep."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import board as B                               # noqa: E402
from soe2 import buglog                                   # noqa: E402
from soe2 import errorreports as ER                       # noqa: E402
from soe2.core import setbackup                           # noqa: E402

TOKEN = "Zq7" + "x9K2" * 10 + "_tail"
SESSION = {"token": TOKEN, "user": {"name": "Tester"}}


class _Reply:
    status_code = 200

    def __init__(self, status=200, data=None):
        self.status_code = status
        self._data = data if data is not None else {"ok": True}

    def json(self):
        return self._data


class TokenSafety(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="tok")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.p = mock.patch.object(buglog, "_p", lambda name: os.path.join(self.dir, name))
        self.p.start()
        self.addCleanup(self.p.stop)
        buglog._SEEN.clear()
        buglog._KEY_CACHE[:] = [0.0, ""]
        self.addCleanup(buglog._KEY_CACHE.__setitem__, slice(None), [0.0, ""])
        envs = mock.patch.dict(os.environ, {"SOE2_NO_BOARD": "", "SOE2_TEST_BOARD": ""})
        envs.start()
        self.addCleanup(envs.stop)
        sess = mock.patch.object(B, "load_json", side_effect=lambda name, d=None: dict(SESSION) if name == B.SESSION else d)
        sess.start()
        self.addCleanup(sess.stop)
        saved = mock.patch.object(B, "save_json")
        saved.start()
        self.addCleanup(saved.stop)

    def _log(self):
        try:
            with open(os.path.join(self.dir, "app_log.txt"), encoding="utf-8") as f:
                return f.read()
        except OSError:
            return ""

    def test_calls_without_an_account_never_send_the_key(self):
        sent = []

        def get(method, address, **kw):
            sent.append(repr(kw))
            self.assertNotIn("Authorization", kw["headers"], f"{method} {address}")
            return _Reply()
        for method, path in (("POST", "/bugs"), ("POST", "/mods/batch"), ("GET", "/mods/ratings"),
                             ("GET", "/maps/ratings"), ("GET", "/campaign/zones"), ("POST", "/usage/ping"),
                             ("GET", "/events"), ("GET", "/patchnotes"), ("POST", "/reports"),
                             ("GET", "/reports/hidden")):
            ok, _ = B.call(method, path, body={"x": 1} if method == "POST" else None, get=get)
            self.assertTrue(ok, path)
        self.assertFalse([s for s in sent if TOKEN in s])

    def test_a_failed_call_never_says_the_key(self):
        def boom(method, address, **kw):
            raise ConnectionError(f"refused, headers were Bearer {TOKEN}")
        ok, why = B.call("GET", "/me", get=boom)
        self.assertFalse(ok)
        self.assertNotIn(TOKEN, why)
        ok, why = B.call("GET", "/me", get=lambda *a, **k: _Reply(401, {}))
        self.assertFalse(ok)
        self.assertNotIn(TOKEN, why)
        self.assertNotIn(TOKEN, self._log())

    def test_the_log_never_keeps_the_key(self):
        buglog.record("error", "board call", detail=f"Authorization: Bearer {TOKEN}")
        buglog.record("error", "board call 2", exc=ValueError(f"bad key {TOKEN}"))
        buglog.record("net", "HTTP 401 /me", detail=f"token={TOKEN}")
        log = self._log()
        self.assertIn("board call", log, "the entries are written")
        self.assertNotIn(TOKEN, log)
        self.assertNotIn(TOKEN[:20], log, "no part of it either")

    def test_bug_report_and_error_report_never_carry_the_key(self):
        with open(os.path.join(self.dir, "app_log.txt"), "w", encoding="utf-8") as f:
            f.write(f"--- 2026-12-10 10:00:00  v3.5.0  [error]  board call\nAuthorization: Bearer {TOKEN}\n"
                    f"Traceback (most recent call last):\n  File \"x.py\", line 1, in f\nValueError: {TOKEN}\n"
                    f"--- 2026-12-10 10:00:01  v3.5.0  [net]  HTTP 401 /me\n{{\"message\": \"{TOKEN}\"}}\n")
        self.assertNotIn(TOKEN, buglog.diagnostics())
        items, _n = ER.collect(buglog._read("app_log.txt"))
        self.assertTrue(items, "the entries are read")
        self.assertNotIn(TOKEN, json.dumps(items))

    def test_settings_backup_never_holds_the_key(self):
        settings = {"theme": "Dusk", "board_token": TOKEN, "session_key": TOKEN, "contrib_key": TOKEN}
        self.assertTrue(setbackup.daily(self.dir, settings, today="2026-12-10"))
        folder = os.path.join(self.dir, setbackup.FOLDER)
        names = os.listdir(folder)
        self.assertEqual(names, ["settings-2026-12-10.json"], "settings only, never the board's session file")
        with open(os.path.join(folder, names[0]), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("Dusk", text)
        self.assertNotIn(TOKEN, text)

    def test_the_key_never_goes_into_settings(self):
        from soe2.config import SETTINGS
        with mock.patch.object(B, "call", return_value=(True, {"token": TOKEN, "user": {"name": "Tester"}})):
            ok, _u = B.join("Tester")
        self.assertTrue(ok)
        self.assertNotIn(TOKEN, json.dumps(SETTINGS, default=str))

    def test_map_ranks_export_never_holds_the_key(self):
        from soe2 import maplib
        out = os.path.join(self.dir, "ranks.json")
        with mock.patch.object(maplib, "ranks", return_value={"Burial Bog": "S"}):
            maplib.export_ranks(out)
        with open(out, encoding="utf-8") as f:
            self.assertNotIn(TOKEN, f.read())


if __name__ == "__main__":
    unittest.main()
