"""3.4.1 owner (Finish Line 2): after switching to Standard the league couldn't be changed at all. Every league can be
picked, and back, with no question box in the way; a league that appears after the app started joins the box when
it is opened (one request per click, only when the saved list is over an hour old).

    python3.12 -m unittest tests.test_league_switch_341"""
import os
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import app as A  # noqa: E402
from soe2.config import P, SETTINGS, save_json  # noqa: E402

LEAGUES = ["Forbidden Rites", "Hardcore Forbidden Rites", "Standard", "Hardcore"]


class Host:
    league_combo = A.App.league_combo
    league_list_refresh = A.App.league_list_refresh
    ev_leagues = A.App.ev_leagues
    on_league, league_moved_note = A.App.on_league, A.App.league_moved_note
    leagues_known = staticmethod(A.App.leagues_known)
    league_changed = A.App.league_changed
    _alive, newest_league = staticmethod(A.App._alive), staticmethod(A.App.newest_league)
    LEAGUE_REFRESH_S = A.App.LEAGUE_REFRESH_S

    def __init__(self, root):
        self.root, self.records, self.notes = root, {}, {}
        self.league_var = tk.StringVar(root, value="")
        self.status_text, self.status_until = "", 0

    def notes_set(self, kind, text=None, *a):
        self.notes.pop(kind, None)
        if text:
            self.notes[kind] = text

    def run_bg(self, work, done):
        done(work())


class Switch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        SETTINGS["league"] = "Forbidden Rites"
        save_json("trade_leagues.json", {"result": [{"id": l} for l in LEAGUES]})
        self.h = Host(self.root)
        self.h.league_list = list(LEAGUES)
        self.cb = self.h.league_combo(self.root)

    def pick(self, league):
        self.cb.set(league)
        self.h.on_league()
        return SETTINGS["league"]

    def test_every_league_and_back_with_no_question(self):
        with mock.patch("tkinter.messagebox.askyesno", side_effect=AssertionError("a question box")), \
                mock.patch.object(A.MARKET, "has_data", lambda lg: lg == "Forbidden Rites"):
            for lg in LEAGUES + ["Standard", "Forbidden Rites", "Standard", "Hardcore", "Forbidden Rites"]:
                self.assertEqual(self.pick(lg), lg)
                self.assertEqual(SETTINGS["market_league"], lg)

    def test_a_new_league_joins_when_the_box_is_opened(self):
        old = time.time() - 2 * 3600
        os.utime(P("trade_leagues.json"), (old, old))
        new = LEAGUES + ["Fate of the Vaal"]
        with mock.patch("soe2.engine.fetch_leagues", lambda: list(new)):
            self.assertTrue(self.h.league_list_refresh(self.cb))
        self.assertIn("Fate of the Vaal", self.cb["values"])
        self.assertEqual(self.pick("Fate of the Vaal"), "Fate of the Vaal")
        self.assertEqual(self.pick("Standard"), "Standard")

    def test_a_fresh_list_asks_nothing(self):
        with mock.patch("soe2.engine.fetch_leagues", side_effect=AssertionError("asked")):
            self.assertFalse(self.h.league_list_refresh(self.cb))


if __name__ == "__main__":
    unittest.main()
