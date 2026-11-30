"""owner 2026-11-30: Leave and delete my data for an install: it needs the install's own secret, and a PC that left
gets new ids so nothing sent later links back."""
import unittest
from unittest import mock

from soe2 import communitymods as CM
from soe2.config import SETTINGS


class InstallLeave(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(SETTINGS, {"contrib_id": "c" * 32, "contrib_key": "b" * 64, "usage_id": "d" * 32,
                                       "board_url": "http://board.test"})
        p.start()
        self.addCleanup(p.stop)
        for target, name, value in ((CM, "save_json", lambda *a, **k: True), (CM.B, "configured", lambda: True)):
            q = mock.patch.object(target, name, value)
            q.start()
            self.addCleanup(q.stop)

    def test_it_sends_the_id_the_secret_and_the_usage_id(self):
        sent = {}
        ok, _d = CM.leave(call=lambda m, path, body=None: (sent.update(m=m, path=path, body=body), (True, {"ok": True}))[1])
        self.assertTrue(ok)
        self.assertEqual((sent["m"], sent["path"]), ("POST", "/install/leave"))
        self.assertEqual(sent["body"], {"cid": "c" * 32, "key": "b" * 64, "usage_id": "d" * 32})

    def test_after_leaving_the_pc_gets_new_ids(self):
        CM.leave(call=lambda *a, **k: (True, {"ok": True}))
        for k in ("contrib_id", "contrib_key", "usage_id"):
            self.assertNotIn(k, SETTINGS)
        self.assertNotEqual(CM.cid(), "c" * 32)

    def test_a_refused_leave_keeps_everything(self):
        ok, _d = CM.leave(call=lambda *a, **k: (False, "this install can't be confirmed"))
        self.assertFalse(ok)
        self.assertEqual(SETTINGS["contrib_id"], "c" * 32)

    def test_the_secret_is_made_once(self):
        SETTINGS.pop("contrib_key")
        k = CM.install_key()
        self.assertEqual(len(k), 64)
        self.assertEqual(CM.install_key(), k)


if __name__ == "__main__":
    unittest.main()
