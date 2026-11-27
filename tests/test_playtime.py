"""3.3.0 owner: Play Time from Client.txt - played, active and AFK time per day; counts only, never a name."""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import playtime as PT  # noqa: E402

LOG = b"""2026/11/20 10:00:00 1 a [INFO Client 1] ***** LOG FILE OPENING *****
2026/11/20 10:00:10 1 a [DEBUG Client 1] Generating level 1 area "HideoutFelled" with seed 1
2026/11/20 10:10:10 1 a [DEBUG Client 1] Generating level 80 area "MapSump" with seed 5
2026/11/20 10:12:00 1 a [INFO Client 1] : Hero has been slain.
2026/11/20 10:12:00 1 a [INFO Client 1] : Stranger has been slain.
2026/11/20 10:20:10 1 a [DEBUG Client 1] Generating level 1 area "HideoutFelled" with seed 1
2026/11/20 10:21:00 1 a [INFO Client 1] : AFK mode is now ON. Autoreply "This player is AFK."
2026/11/20 10:31:00 1 a [INFO Client 1] : AFK mode is now OFF.
2026/11/20 10:31:10 1 a [INFO Client 1] : Trade accepted.
2026/11/20 12:00:00 1 a [INFO Client 1] : Trade accepted.
"""


class Reader(unittest.TestCase):
    def setUp(self):
        self.path = os.path.join(HOME, "Client.txt")
        with open(self.path, "wb") as f:
            f.write(LOG)

    def test_counts(self):
        r = PT.Reader(mine=["Hero"])
        r.read(self.path)
        d = r.days["2026-11-20"]
        self.assertEqual(int(d["played"]), 31 * 60 + 10)          # the 1.5 h gap at the end doesn't count
        self.assertEqual(int(d["afk"]), 10 * 60)
        self.assertEqual(int(d["map"]), 10 * 60)
        self.assertEqual((d["deaths"], d["trades"], d["runs"]), (1, 2, 1))

    def test_reads_on_from_where_it_ended(self):
        r = PT.Reader()
        r.read(self.path)
        before = dict(r.days["2026-11-20"])
        r2 = PT.Reader(r.state())
        self.assertFalse(r2.read(self.path))
        with open(self.path, "ab") as f:
            f.write(b"2026/11/20 12:05:00 1 a [INFO Client 1] : Trade accepted.\n")
        self.assertTrue(r2.read(self.path))
        self.assertEqual(r2.days["2026-11-20"]["trades"], before["trades"] + 1)

    def test_no_names_saved(self):
        r = PT.Reader(mine=["Hero"])
        r.read(self.path)
        self.assertNotIn("Hero", repr(r.state()))
        self.assertNotIn("Stranger", repr(r.state()))

    def test_gain_per_hour(self):
        dd = {"2026-11-20": {"played": 7200, "afk": 3600}, "2026-11-21": {"played": 3600, "afk": 0}}
        gain, secs, per = PT.gain_per_hour(dd, {"2026-11-19": 100.0, "2026-11-21": 160.0}, "2026-11-19",
                                           "2026-11-21")
        self.assertEqual((gain, secs, per), (60.0, 7200, 30.0))


if __name__ == "__main__":
    unittest.main()


class CreditGroups(unittest.TestCase):
    """3.3.0 owner: credits in groups that open and close; Claude credited."""

    def test_every_credit_in_one_group(self):
        from soe2 import about_page as AP
        groups = AP.credit_groups(AP.CREDITS)
        names = [c[0] for _g, rows in groups for c in rows]
        self.assertEqual(sorted(names), sorted(c[0] for c in AP.CREDITS))
        self.assertEqual(groups[0][0], "Made with")
        self.assertIn("Claude by Anthropic", names)
        self.assertIn("Themes", [g for g, _r in groups])
