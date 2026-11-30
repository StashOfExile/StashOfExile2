"""r93 (owner, 2026-11-30): Remind me says what it does and when it works, confirms the times, and the Calendar can
show only the events you set a reminder for."""
import datetime as dt
import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("HOME", tempfile.mkdtemp(prefix="soe2-r93r-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import calendar_data as CD
from soe2 import calendar_page as CP
from soe2 import dashboard_page as DP


class Remind(unittest.TestCase):
    def test_tooltip_words(self):
        self.assertEqual(DP.CP_REMIND_ON, "Reminds you 1 day before and at the start, with a card on your screen. "
                         "Works while Stash of Exile is running, also from the tray, not while it is closed.")
        self.assertNotIn("One click", DP.CP_REMIND_ON + DP.CP_REMIND_OFF)
        self.assertNotIn("Click to", DP.CP_REMIND_OFF)

    def test_confirmation_has_both_times_in_this_pcs_time(self):
        start = dt.datetime(2026, 12, 11, 0, 0).timestamp()
        with mock.patch.object(CD, "h24", lambda: True):
            self.assertEqual(CP.remind_set_words({"start": start}), "Reminder set: 10 Dec, 00:00 and 11 Dec, 00:00")

    def test_remind_me_says_it(self):
        said = []
        h = CP.CalendarPage.__new__(CP.CalendarPage)
        h.cal_changed = lambda: None
        h.app_toast = lambda text, title="": said.append(text)
        ev = {"id": "x1", "name": "League start", "start": dt.datetime(2026, 12, 11).timestamp()}
        store = {}
        with mock.patch.object(CD, "events", lambda: [ev]), \
                mock.patch.object(CD, "reminders", lambda e: store.get(e["id"], [])), \
                mock.patch.object(CD, "set_reminders", lambda i, leads: store.__setitem__(i, list(leads))):
            h.cal_remind_me("x1")
            self.assertTrue(said[-1].startswith("Reminder set: "))
            h.cal_remind_me("x1")
            self.assertEqual(said[-1], "Reminder off: League start.")


if __name__ == "__main__":
    unittest.main()
