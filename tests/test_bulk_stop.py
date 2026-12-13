"""TOS.md 3b, checked on the Engine and the app: every trade search comes from one press for one item.

  * one press, one search
  * a 429: every waiting item says Not priced, and one press searches its own item
  * Stop: the waiting items say Not priced; new copies and Search still price

    python3.12 -m unittest tests.test_bulk_stop"""
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-bulkstop-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()                                            # the whole app starts here: as on a PC with no internet

from soe2 import engine as E                            # noqa: E402


def item_jobs(eng):
    return [job for _p, _s, job in list(eng.jobs.queue) if job and job[0] in E.Engine.ITEM_JOBS]


class OnePressOneSearch(unittest.TestCase):
    def test_one_press_runs_one_search(self):
        eng = E.Engine({}, mock.Mock())
        rec = {"id": 1, "item": {"base": "Ruby Ring", "mods": []}, "state": "done", "prices": [], "est": None,
               "total": 0}
        with mock.patch.object(eng, "_price_rec", return_value={}) as one:
            eng.price_rec(rec)
        self.assertEqual(one.call_count, 1, "one press runs exactly one search")

    def test_drain_drops_item_jobs_and_keeps_the_rest(self):
        eng = E.Engine({}, mock.Mock())
        eng.add(0, "init")
        eng.add(1, "resolve", 7)
        eng.add(2, "price", 8)
        eng.hold(9)
        self.assertEqual(eng.drain(), {7, 8, 9})
        self.assertEqual(item_jobs(eng), [])
        self.assertEqual([job for _p, _s, job in list(eng.jobs.queue)], [("init",)])
        self.assertEqual(eng.held, {})


class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except tk.TclError:
            pass
        from soe2 import lineicons
        lineicons._CACHE.clear()

    def rec(self, rid, state="queued"):
        item = {"name": "Test Ring", "base": "Ruby Ring", "rarity": "Rare", "mods": [], "ilvl": 80}
        return {"id": rid, "item": item, "state": state, "label": "", "total": 0, "prices": [], "est": None,
                "resolved": True, "raw": f"Item {rid}", "src": "manual", "mark": "new"}

    def setUp(self):
        self.app.engine.drain()
        self.app.engine.paused = self.app.engine.rate_stopped = False
        self.app.records.clear()
        for rid in (1, 2, 3):
            self.app.records[rid] = self.rec(rid)
            self.app.engine.add(2, "price", rid)

    def tearDown(self):
        self.app.engine.drain()
        self.app.engine.paused = self.app.engine.rate_stopped = False
        self.app.records.clear()

    def test_a_429_leaves_every_waiting_item_not_priced(self):
        self.app.ev_rate_stop("The trade site asked us to slow down - try again in 60 s")
        self.assertEqual(item_jobs(self.app.engine), [], "nothing waits to go on by itself")
        self.assertEqual({r["state"] for r in self.app.records.values()}, {"idle"})

    def test_after_a_429_one_press_searches_one_item(self):
        self.app.ev_rate_stop("The trade site asked us to slow down - try again in 60 s")
        with mock.patch("soe2.app.rate_blocked_text", return_value=""):
            self.app.reprice([2])
        self.assertEqual([job[1] for job in item_jobs(self.app.engine)], [2])
        self.assertEqual(self.app.records[1]["state"], "idle")
        self.assertEqual(self.app.records[3]["state"], "idle")

    def test_a_copy_after_a_429_says_not_priced(self):
        self.app.ev_rate_stop("The trade site asked us to slow down - try again in 60 s")
        self.app.records[4] = self.rec(4)
        self.app.queue_new(4)
        self.assertEqual(item_jobs(self.app.engine), [])
        self.assertEqual(self.app.records[4]["state"], "idle")

    def test_stop_twice_leaves_nothing_waiting(self):
        self.app.toggle_pause()
        self.assertEqual(item_jobs(self.app.engine), [])
        self.assertFalse(self.app.engine.paused)
        self.app.toggle_pause()                                     # a second press
        self.assertEqual(item_jobs(self.app.engine), [])
        self.assertNotIn("Resume", self.app.pause_btn.cget("text"))

    def test_after_stop_a_copy_and_a_search_still_price(self):
        self.app.toggle_pause()
        self.app.records[4] = self.rec(4)
        self.app.queue_new(4)
        with mock.patch("soe2.app.rate_blocked_text", return_value=""):
            self.app.reprice([2])
        self.assertEqual(sorted(job[1] for job in item_jobs(self.app.engine)), [2, 4])
        self.assertIn("new copies and Search still price", self.app.status_text)

    def test_item_menu_actions(self):
        labels = [a[0] for a in self.app.checks_menu_actions(["1", "2", "3"]) if a]
        self.assertFalse([t for t in labels if "Pause" in t or "Resume" in t], labels)


if __name__ == "__main__":
    unittest.main()
