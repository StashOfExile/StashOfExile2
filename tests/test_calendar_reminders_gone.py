"""3.4.0 owner: Calendar reminders are removed because they only worked while the app was open.

The migration leaves no reminder data in calendar.json or settings, and the Calendar and the Dashboard's Upcoming list
still show the board's events with their countdown."""
import datetime as dt
import json
import os
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-calgone-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import calendar_data as CD          # noqa: E402
from soe2 import config, migrations           # noqa: E402

# what 3.3.x saved for reminders: kept here as old data for the migration to clear (removed in 3.4.0)
OLD = {"board": [{"id": "b1", "kind": "league", "name": "Start", "start": 1795000000.0, "end": 0.0, "link": "",
                  "note": "", "by": "Official"}],
       "mine": [{"id": "m1", "kind": "mine", "name": "Sell", "start": 1795000000.0, "end": 0.0, "note": "", "link": ""}],
       "remind": {"b1": [86400, 0], "m1": [0]}, "told": {"b1:86400": 1794913600.0}, "seq": 1}


def others_done():
    """Every step but this one counts as done, so the test runs only the Calendar step."""
    return [s[0] for s in migrations.STEPS if s[0] != "calendar_reminders_gone_340"]


class Migration(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="soe2-calgone-data-")
        p = mock.patch.object(config, "DATA_DIR", self.dir)
        p.start()
        self.addCleanup(p.stop)
        CD.reset()
        self.addCleanup(CD.reset)

    def path(self):
        return os.path.join(self.dir, CD.FILE)

    def write(self, data):
        with open(self.path(), "w", encoding="utf-8") as f:
            json.dump(data, f)

    def read(self):
        with open(self.path(), encoding="utf-8") as f:
            return json.load(f)

    def test_it_leaves_no_reminder_data(self):
        self.write(OLD)
        CD.state()                                   # loaded before the step: the step reads the file again
        S = {"cal_hide": ["race", "mine"], "cal_view": "List", "migrations_done": others_done()}
        done = migrations.run(S, "app")
        self.assertEqual(done, ["calendar_reminders_gone_340"])
        left = self.read()
        self.assertEqual(set(left), {"board"}, "remind, told, mine and seq are gone")
        self.assertEqual(left["board"], OLD["board"], "the board's events stay")
        self.assertEqual(S["cal_hide"], ["race"], "the Mine filter leaves cal_hide")
        self.assertEqual(S["cal_view"], "List")
        self.assertEqual(set(CD.state()), {"board"})
        self.assertEqual([e["id"] for e in CD.events()], ["b1"])
        self.assertEqual(migrations.run(S, "app"), [], "once per PC")

    def test_a_pc_without_calendar_data_is_fine(self):
        S = {"migrations_done": others_done()}
        self.assertEqual(migrations.run(S, "app"), ["calendar_reminders_gone_340"])
        self.assertFalse(os.path.exists(self.path()), "no file is made")
        self.assertNotIn("cal_hide", S)

    def test_it_is_the_last_step_and_runs_with_the_app(self):
        sid, ver, stage, _fn, legacy = migrations.STEPS[-1]
        self.assertEqual((sid, ver, stage, legacy), ("calendar_reminders_gone_340", "3.4.0", "app", None))


def texts(canvas):
    return [canvas.itemcget(i, "text") for i in canvas.find_all() if canvas.type(i) == "text"]


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Upcoming(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.geometry("1200x900")
        from soe2 import style
        style.apply_look()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        CD.reset({})
        p = mock.patch.object(CD, "save", lambda: True)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(CD.reset)
        day = dt.date.today() + dt.timedelta(days=11)
        CD.set_board([{"id": "b1", "kind": "league", "name": "Launch", "start": CD.at(day, 20), "end": 0}])

    def test_upcoming_shows_the_event_and_its_countdown_and_no_reminder(self):
        from soe2 import dashboard_page as D

        class Shell:
            modules = {"calendar": object()}

            def visible(self, mod):
                return True

            def open(self, key):
                pass

        class App:
            shell = Shell()

            def cal_drafts_count(self):
                return 0
        d = D.Dashboard(App(), self.root)
        d.pack(fill="both", expand=True)
        self.root.update()
        d.delete("all")
        d.acts, d.tips = {}, {}
        for narrow in (False, True):
            d.delete("all")
            d._upcoming(20, 20, 1100, narrow)
            said = texts(d)
            self.assertIn("Launch", said)
            self.assertTrue(any(t.startswith("in 11 days") for t in said), said)
            self.assertFalse([t for t in said if "Remind" in t or "Reminder" in t], said)
            self.assertFalse([k for k in d.acts if k.startswith("cal_r")], "no Remind me link")
        self.assertFalse(hasattr(D, "CP_REMIND_ON"))
        self.assertFalse(hasattr(D, "CP_REMIND_OFF"))
        d.destroy()


if __name__ == "__main__":
    unittest.main()
