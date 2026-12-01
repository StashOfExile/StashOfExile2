"""d10 (owner, 2026-11-30): "Error reports" is now "Help improve Stash of Exile" - one box, one switch.
Not ticked in Setup; the same name and line in Setup and Settings; nobody is switched on by the rename; what is sent
doesn't change."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("HOME", tempfile.mkdtemp(prefix="soe2-d10-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import errorreports as ER
from soe2 import features_page as FP
from soe2 import names
from soe2.config import SETTINGS

LINE = ("Sends an error report when something breaks: where in the app, the type of error, how often, your app "
        "version, your Windows version or Linux, and a random install ID. Never your name, character or account. Turn it off in "
        "Settings › Privacy & community.")


class HelpImprove(unittest.TestCase):
    def setUp(self):
        self.keep = {k: SETTINGS.get(k) for k in ("error_reports", "error_asked")}

    def tearDown(self):
        for k, v in self.keep.items():
            if v is None:
                SETTINGS.pop(k, None)
            else:
                SETTINGS[k] = v

    def test_owners_words(self):
        self.assertEqual(ER.NAME, "Help improve Stash of Exile")
        self.assertEqual(ER.LINE, LINE)

    def test_setup_uses_the_same_name_and_line(self):
        from soe2.community_page import share_rows          # r98: Setup and Settings draw the same rows
        row = [c for c in share_rows() if c[0] == "errors"][0]
        self.assertEqual(row[1:3], (ER.NAME, ER.LINE_HERE))
        self.assertFalse(hasattr(FP, "SHARE_CHOICES"), "gone: Setup's own list")

    def test_one_name(self):
        self.assertIn(ER.NAME, names.__dict__.get("NAMES", ()) or open(names.__file__, encoding="utf-8").read())
        src = open(names.__file__, encoding="utf-8").read()
        self.assertNotIn('"Error reports",', src)

    def test_the_rename_switches_nobody_on(self):
        SETTINGS.pop("error_reports", None)
        SETTINGS.pop("error_asked", None)
        self.assertFalse(ER.on())
        SETTINGS.update(error_reports=False, error_asked=True)
        self.assertFalse(ER.on())
        SETTINGS.update(error_reports=True, error_asked=True)
        self.assertTrue(ER.on())

    def test_what_is_sent_is_unchanged(self):
        head = "--- 2026-11-30 10:00:00  v3.4.0  [error]  pricecheck.py:search:12"
        body = 'Traceback (most recent call last):\n  File "x/pricecheck.py", line 12, in search\nValueError: bad'
        got = ER.item(head, body)
        self.assertIsNotNone(got)
        self.assertEqual(set(got[1]), {"kind", "place", "etype", "frames", "msg"})
        self.assertEqual(got[1]["msg"], "")


if __name__ == "__main__":
    unittest.main()
