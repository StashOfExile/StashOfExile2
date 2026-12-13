"""Rate limit protection in the window (roadmap n20261201k): the limit line above Price Checks warns once at 80% of
a window the trade site reported, says Rate limited with the wait counting down and what it means, and no search
goes out during the wait - Search again is the person's press after it.

The real App in a window; the trade site is never asked (the limiter gets header fixtures).

    python3.12 -m unittest tests.test_ratelimit_notice          (or tests/runall.sh)"""
import os
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-ratenotice-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()                                            # the whole app starts here: as on a PC with no internet

from soe2 import net, ratewatch as RW                    # noqa: E402

RULES = {"X-Rate-Limit-Rules": "Ip", "X-Rate-Limit-Ip": "5:10:60,15:60:300,30:300:1800"}
CALM = dict(RULES, **{"X-Rate-Limit-Ip-State": "1:10:0,3:60:0,9:300:0"})
NEAR = dict(RULES, **{"X-Rate-Limit-Ip-State": "2:10:0,12:60:0,13:300:0"})


class LimitLine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        cls.sent = []
        cls.patches = [mock.patch.object(net.requests, "request", lambda *a, **k: cls.sent.append(a)),
                       mock.patch.object(net, "rl_log", lambda t: None)]
        for p in cls.patches:
            p.start()
        from soe2.app import App
        cls.app = App(cls.root)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        for p in cls.patches:
            p.stop()
        try:
            cls.root.destroy()
        except tk.TclError:
            pass
        from soe2 import lineicons
        lineicons._CACHE.clear()

    def setUp(self):
        self.lim = net.Limiter()
        self.lim.blocked_until = self.lim.cooldown_until = 0.0
        self.lim.hits = {k: [] for k in self.lim.hits}
        self.lim.last = {k: 0.0 for k in self.lim.last}
        from soe2 import app as A
        self.lim_patches = [mock.patch.object(net, "LIMITER", self.lim), mock.patch.object(A, "LIMITER", self.lim),
                            mock.patch.object(net.Limiter, "_save", lambda self, force=False: None)]
        for p in self.lim_patches:
            p.start()
        self.app.engine.paused = self.app.engine.rate_stopped = False
        self.app.records.clear()
        self.sent.clear()

    def tearDown(self):
        self.app.engine.paused = self.app.engine.rate_stopped = False
        self.app.records.clear()
        for p in self.lim_patches:
            p.stop()

    def rec(self, rid, state="done", **kw):
        item = {"name": "Test Ring", "base": "Ruby Ring", "rarity": "Rare", "mods": [], "ilvl": 80}
        r = {"id": rid, "item": item, "state": state, "label": "", "total": 0, "prices": [], "est": None,
             "resolved": True, "raw": f"Item {rid}", "src": "pc", "mark": "new"}
        r.update(kw)
        return r

    def lines(self):
        """The limit line on every page that has one (Bulk Pricing's, then Price Checks and Favorites)."""
        self.app.update_limit_ui()
        return [b.cget("text") if b.winfo_manager() else ""
                for b, _before in [(self.app.banner, None)] + list(self.app.limit_banners)]

    def test_price_checks_has_the_limit_line(self):
        self.assertTrue(getattr(self.app, "limit_banners", []), "Price Checks has its own limit line")

    def test_calm_says_nothing(self):
        self.lim.update("search", CALM)
        self.assertEqual(set(self.lines()), {""})

    def test_warns_once_at_80_percent(self):
        self.lim.update("search", NEAR)
        want = "⚠ Near the rate limit: 12 of 15 requests used in 1 minute."
        self.assertEqual(set(self.lines()), {want})
        self.assertEqual(set(self.lines()), {want}, "it stays while it is shown")
        real = time.time
        with mock.patch.object(time, "time", lambda: real() + RW.NOTICE_SECONDS + 1):
            self.lim.update("search", NEAR)                  # the next search, the same window
            self.assertEqual(set(self.lines()), {""}, "once per window, not on every search")
        self.assertFalse(self.app.engine.paused, "a warning stops nothing")

    def test_rate_limited_says_so_with_the_wait_and_why(self):
        self.lim.penalized(240, "search")
        self.app.ev_rate_stop("The trade site asked us to slow down - try again in 240 s")
        texts = set(self.lines())
        self.assertEqual(len(texts), 1)
        first, second = texts.pop().split("\n")
        self.assertRegex(first, r"^⏳ Rate limited: you can search again in 4:0[01]\.$")
        self.assertEqual(second, RW.RL_WHY)
        self.assertTrue(self.app.status_text.startswith("⏳ Rate limited"))
        real = time.time
        with mock.patch.object(time, "time", lambda: real() + 100):          # the wait counts down
            self.assertRegex(self.lines()[0], r"search again in 2:2\d\.")

    def test_no_search_during_the_wait(self):
        self.lim.penalized(240, "search")
        self.app.ev_rate_stop("x")
        self.app.records[1] = self.rec(1, state="error", label=net.SLOW_DOWN + " - try again in 240 s")
        added = []
        with mock.patch.object(self.app.engine, "add", lambda *a, **k: added.append(a)):
            self.app.reprice([1])
            self.app.pc_search_go(self.app.records[1])
            self.app.toggle_pause()                          # Resume waits too
        self.assertEqual(added, [], "nothing is queued")
        self.assertEqual(self.app.records[1]["state"], "error")
        self.assertTrue(self.app.engine.paused)
        self.assertRegex(self.app.status_text, r"^⏳ Rate limited: you can search again in \d:\d\d\.$")
        self.assertEqual(self.sent, [], "nothing went to the trade site")

    def test_after_the_wait_the_press_searches(self):
        self.lim.penalized(240, "search")
        self.app.ev_rate_stop("x")
        self.lim.blocked_until = time.time() - 1             # the wait is over
        self.assertEqual(set(self.lines()), {RW.RL_READY})
        self.app.records[1] = self.rec(1, state="error")
        added = []
        with mock.patch.object(self.app.engine, "add", lambda *a, **k: added.append(a)):
            self.app.update_limit_ui()
            self.assertEqual(added, [], "the app does not search again by itself")
            self.assertTrue(self.app.engine.paused)
            self.app.reprice([1])                            # Search again
        self.assertEqual(len(added), 1)
        self.assertFalse(self.app.engine.paused)
        self.assertEqual(set(self.lines()), {""})

    def test_the_price_card_says_what_it_means(self):
        box = tk.Frame(self.root)
        ns = self.app.price_card_build(box)
        rec = self.rec(1, state="error", label=net.SLOW_DOWN + " - try again in 240 s")
        self.app.price_card_paint(ns, rec)
        self.assertEqual(ns.big.cget("text"), "⏳ Rate limited")
        self.assertEqual(ns.why.cget("text"), RW.RL_WHY)
        rec["label"] = "The trade site didn't answer."
        self.app.price_card_paint(ns, rec)
        self.assertEqual(ns.big.cget("text"), "✕ Couldn't search")
        self.assertIn("Wait a moment and try again.", ns.why.cget("text"))
        box.destroy()


if __name__ == "__main__":
    unittest.main()
