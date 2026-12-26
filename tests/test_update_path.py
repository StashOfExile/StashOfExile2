"""Update path: a release with a sha256 digest installs; one without is skipped and the app runs on."""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import app as A                                 # noqa: E402

EXE = "StashOfExile2.exe"


def release(tag, digest):
    asset = {"name": EXE, "size": 10, "browser_download_url": f"https://github.com/x/y/releases/download/{tag}/{EXE}"}
    if digest:
        asset["digest"] = "sha256:" + "a" * 64
    return {"tag_name": tag, "assets": [asset], "body": ""}


def stub(mode):
    calls = []
    s = SimpleNamespace(_upd_mode=mode, upd_btn=mock.Mock(), _upd_busy=True, status_text="", status_until=0,
                        calls=calls)
    s._upd_done = lambda: None
    s.ev_update_badge = lambda *a: None
    s.no_checksum_note = lambda tag: calls.append(("skipped", tag))
    s._download_update = lambda asset, tag: calls.append(("download", tag))
    s.info_card = lambda *a, **k: calls.append(("card",))
    s.app_toast = lambda *a, **k: calls.append(("toast",))
    s.update_waiting = lambda tag: False
    s._say = lambda *a, **k: None
    return s


class UpdatePath(unittest.TestCase):
    def run_check(self, mode, current, rel):
        s = stub(mode)
        with mock.patch.object(A, "APP_VERSION", current), mock.patch.object(A, "pick_asset", lambda d: d["assets"][0]), \
                mock.patch.object(A.messagebox, "askyesno", lambda *a, **k: True):
            A.App.ev_update(s, "ok", rel)
        return s.calls

    def test_343_to_newer_with_checksum_installs_automatically(self):
        self.assertIn(("download", "v3.4.4"), self.run_check("auto", "3.4.3", release("v3.4.4", True)))

    def test_343_to_newer_without_checksum_is_skipped(self):
        calls = self.run_check("auto", "3.4.3", release("v3.4.4", False))
        self.assertEqual(calls, [("skipped", "v3.4.4")])

    def test_button_check_without_checksum_is_skipped(self):
        calls = self.run_check("ask", "3.4.3", release("v3.4.4", False))
        self.assertEqual(calls, [("skipped", "v3.4.4")])

    def test_button_check_with_checksum_asks_then_downloads(self):
        self.assertIn(("download", "v3.4.4"), self.run_check("ask", "3.4.3", release("v3.4.4", True)))

    def test_342_client_sees_343(self):
        self.assertIn(("download", "v3.4.3"), self.run_check("auto", "3.4.2", release("v3.4.3", True)))

    def test_up_to_date_says_so(self):
        self.assertNotIn(("skipped", "v3.4.3"), self.run_check("silent", "3.4.3", release("v3.4.3", False)))


if __name__ == "__main__":
    unittest.main()
