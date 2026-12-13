"""3.3.0 owner: Play Time - played, active and AFK time per day, from the session tracker (r75)."""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import playtime as PT  # noqa: E402

from soe2 import gamelog as GL  # noqa: E402
from soe2.tracker import Session  # noqa: E402

LOG = """2026/11/20 10:00:10 1 a [DEBUG Client 1] Generating level 1 area "HideoutFelled" with seed 1
2026/11/20 10:10:10 1 a [DEBUG Client 1] Generating level 80 area "MapSump" with seed 5
2026/11/20 10:12:00 1 a [INFO Client 1] : Hero has been slain.
2026/11/20 10:20:10 1 a [DEBUG Client 1] Generating level 1 area "HideoutFelled" with seed 1
2026/11/20 10:21:00 1 a [INFO Client 1] : AFK mode is now ON. Autoreply "This player is AFK."
2026/11/20 10:31:00 1 a [INFO Client 1] : AFK mode is now OFF.
"""


class FromSessions(unittest.TestCase):
    """r75 owner: Play Time comes from the session tracker, never from reading the whole Client.txt."""

    def session(self):
        from datetime import datetime
        t0 = datetime(2026, 11, 20, 10, 0, 0).timestamp()
        s = Session(now=t0)
        for line in LOG.splitlines():
            ev = GL.parse(line)
            if ev:
                s.feed(*ev)
        s.stop(now=t0 + 40 * 60)
        return s

    def test_counts(self):
        d = PT.from_sessions([self.session()])["2026-11-20"]
        self.assertEqual(int(d["played"]), 40 * 60)
        self.assertEqual(int(d["afk"]), 10 * 60)
        self.assertEqual(int(PT.active(d)), 30 * 60)
        self.assertEqual(int(d["map"]), 10 * 60)
        self.assertEqual((d["runs"], d["deaths"]), (1, 1))

    def test_never_reads_client_txt(self):
        import inspect
        src = inspect.getsource(PT)
        self.assertNotIn("open(", src)
        self.assertNotIn("Client.txt\")", src)

    def test_afk_survives_save(self):
        s = self.session()
        s2 = Session.from_json(s.to_json())
        self.assertEqual(int(s2.afk_secs()), 10 * 60)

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


class NarrowPage(unittest.TestCase):
    """i0502: in the Drawer the last columns ran off the edge. They fit the width; when even the headings don't fit,
    a sideways bar shows, and it hides again on a wide page."""

    def test_columns_fit_or_scroll(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from soe2 import playtime_page as P

        class App:
            tk_session, tk_sessions = None, None
        try:
            from unittest import mock
            with mock.patch.object(PT, "days", lambda app=None: {}):
                root.geometry("1500x400+0+0")
                v = P.PlayTimeView(App(), root)
                for _ in range(4):
                    root.update()
                tv = v.tree
                cols = list(tv["columns"])
                used = int(tv.column("#0", "width")) + sum(int(tv.column(c, "width")) for c in cols)
                self.assertLessEqual(used, tv.winfo_width())
                self.assertFalse(v.hsb.winfo_ismapped(), "wide: no sideways bar")
                root.geometry("600x400")
                for _ in range(4):
                    root.update()
                self.assertTrue(v.hsb.winfo_ismapped(), "narrow: the sideways bar shows")
                root.geometry("1500x400")
                for _ in range(4):
                    root.update()
                self.assertFalse(v.hsb.winfo_ismapped())
        finally:
            root.destroy()
