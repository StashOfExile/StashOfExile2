"""One Search press, one search, on the real app: a second press while the search waits or runs sends and queues
nothing, the button is gray and says Searching…, the wait line counts down the seconds, and the button comes back
when the search is done (online/searchgate.py, ui/searchbtn.py).

    python3.12 -m unittest tests.test_search_press_gui"""
import os
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-searchpress-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()                                            # the whole app starts here: as on a PC with no internet

from soe2 import engine as E                            # noqa: E402
from soe2.online import searchgate as G                 # noqa: E402

IDLE = {"blocked": 0, "wait": 0, "why": "", "cooldown": 0, "penalties": 0, "careful": ""}


def jobs_for(eng, rid):
    return [job for _p, _s, job in list(eng.jobs.queue) if job and job[0] in E.Engine.ITEM_JOBS and job[1] == rid]


class SearchPress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.app.engine.paused = True
        cls.app.engine.take = lambda timeout=2: time.sleep(0.2)    # (the engine thread never runs a test's job)
        time.sleep(2.5)                                    # (a take already waiting ends first: its 2 s timeout)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        cls.app.engine.paused = True
        try:
            cls.root.destroy()
        except tk.TclError:
            pass
        from soe2 import lineicons
        lineicons._CACHE.clear()

    def setUp(self):
        a = self.app
        a.engine.paused = True                                 # (jobs stay in the queue: nothing is sent)
        a.engine.drain()
        a.records.clear()
        item = {"name": "Test Ring", "base": "Ruby Ring", "rarity": "Rare", "mods": [], "ilvl": 80}
        self.rec = a.records[9] = {"id": 9, "item": item, "state": "done", "label": "", "total": 0, "prices": [],
                                   "est": None, "resolved": True, "raw": "Item Class: Rings\nTest Ring", "src": "pc",
                                   "mark": "new", "time": 1.0}
        a.pc_rid = 9
        self.st = dict(IDLE)
        a.search_buttons.state_fn = lambda: self.st
        for name in ("soe2.app.rate_blocked_text", "soe2.pricecheck_page.rate_blocked_text"):
            p = mock.patch(name, return_value="")
            p.start()
            self.addCleanup(p.stop)
        self.paint()                                           # (the window's poll does this every 100 ms)

    def tearDown(self):
        self.app.engine.drain()
        self.app.records.clear()

    def paint(self):
        self.app.search_buttons.paint()

    def test_a_double_press_sends_one_search(self):
        a, btn = self.app, self.app.pc_search_btn
        btn.invoke()
        a.pc_search_go(self.rec)                               # (the press before the button turned gray)
        self.paint()
        btn.invoke()
        a.search_press([9])                                    # Enter in a box, the right-click item
        self.assertEqual(len(jobs_for(a.engine, 9)), 1, "one press, one search: nothing more is queued")

    def test_the_button_is_gray_while_it_searches_and_comes_back_after(self):
        a, btn = self.app, self.app.pc_search_btn
        btn.invoke()
        self.paint()
        self.assertEqual(str(btn.cget("text")), G.SEARCHING)
        self.assertEqual(str(btn.cget("state")), "disabled")
        self.assertEqual(str(a.pc_fewer_btn.cget("state")), "disabled", "Broaden Search is gray too")
        a.engine.drain()
        self.rec["state"] = "done"
        self.paint()
        self.assertEqual(str(btn.cget("text")), "Search again")
        self.assertEqual(str(btn.cget("state")), "normal")
        self.assertEqual(str(a.pc_fewer_btn.cget("state")), "normal")

    def test_the_wait_line_counts_the_seconds_down(self):
        a = self.app
        a.pc_search_btn.invoke()
        self.st = dict(IDLE, wait=3.4)
        self.paint()
        line = a.pc_wait_line
        self.assertEqual(str(line.cget("text")),
                         "Please wait 4 s: the trade site allows only so many searches a minute.")
        self.assertTrue(line.winfo_manager(), "the line shows under the buttons")
        self.st = dict(IDLE, wait=2.2)
        self.paint()
        self.assertTrue(str(line.cget("text")).startswith("Please wait 3 s:"))
        self.st = dict(IDLE)
        a.engine.drain()
        self.paint()
        self.assertFalse(line.winfo_manager(), "no wait: no line")

    def test_a_block_keeps_the_button_gray_with_the_countdown(self):
        a, btn = self.app, self.app.pc_search_btn
        self.st = dict(IDLE, blocked=59.2)
        self.paint()
        self.assertEqual(str(btn.cget("state")), "disabled")
        self.assertTrue(str(a.pc_wait_line.cget("text")).startswith("Please wait 60 s:"))
        self.st = dict(IDLE)
        self.paint()
        self.assertEqual(str(btn.cget("state")), "normal")

    def test_the_same_copy_again_shows_the_one_searching(self):
        a = self.app
        self.assertIsNone(a.pc_same_busy(self.rec["raw"]), "not searching: a new copy is a new check")
        a.search_press([9])
        self.assertEqual(a.pc_same_busy(self.rec["raw"]), 9)
        self.assertIsNone(a.pc_same_busy("Item Class: Rings\nOther Ring"))

    def test_the_right_click_search_is_gray_while_it_searches(self):
        a = self.app
        a.search_press([9])
        acts = {x[0]: x for x in a.checks_menu_actions(["9"]) if x}
        self.assertFalse(acts["Re-price"][2])
        a.engine.drain()
        acts = {x[0]: x for x in a.checks_menu_actions(["9"]) if x}
        self.assertTrue(acts["Re-price"][2])


if __name__ == "__main__":
    unittest.main()
