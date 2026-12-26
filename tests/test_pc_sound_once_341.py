"""3.4.1 owner: the price check sound sometimes played twice or more for one price check.

Two causes, both fixed: the end of the queue (batch_done) played Bulk Pricing's sound after a lone price check, and a
second "priced" event for the same search played it again. Now: once per search; a new search plays once more.

    python3.12 -m unittest tests.test_pc_sound_once_341"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import app as A, sound  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402


class Fake:
    """Only what ev_priced and batch_done touch."""
    ev_priced = A.App.ev_priced
    batch_done = A.App.batch_done
    play_done_sound = A.App.play_done_sound

    def __init__(self):
        self.records, self.batch_ids, self.done_times, self.root, self.dirty = {}, set(), [], None, False
        self.status_text, self.status_until, self.toast = "", 0, mock.Mock()

    def __getattr__(self, name):                      # every other helper: a no-op
        return lambda *a, **k: None


class Once(unittest.TestCase):
    def setUp(self):
        self.played = []
        self.p = mock.patch.object(sound, "play", lambda root=None, own=None: self.played.append(1))
        self.p.start()
        self.s = mock.patch.dict(SETTINGS, {"pc_sound": True, "sound": True, "popups": False})
        self.s.start()

    def tearDown(self):
        self.p.stop()
        self.s.stop()

    def rec(self, app, rid=1, src="pc", gen=0):
        r = {"id": rid, "src": src, "state": "done", "gen": gen, "est": 1.0, "item": {"name": "Ring"}, "label": ""}
        app.records[rid] = r
        app.batch_ids.add(rid)
        return r

    def test_one_check_one_sound(self):
        app = Fake()
        self.rec(app)
        app.ev_priced(1)
        app.ev_priced(1)                              # (the same search reported again)
        app.batch_done()                              # (the queue empties)
        self.assertEqual(len(self.played), 1)

    def test_a_new_search_sounds_again(self):
        app = Fake()
        r = self.rec(app)
        app.ev_priced(1)
        r["gen"] = 1
        app.ev_priced(1)
        self.assertEqual(len(self.played), 2)

    def test_bulk_pricing_still_sounds_at_the_end(self):
        app = Fake()
        self.rec(app, 1, "bulk")
        self.rec(app, 2, "bulk")
        app.batch_done()
        self.assertEqual(len(self.played), 1)


if __name__ == "__main__":
    unittest.main()
