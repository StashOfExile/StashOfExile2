"""Issue #313: Map Profit and Favours prices never end a Read Key press without a word. Each give-up that was silent
says one line: no map waiting, a map closed by this read, an error, a check window with your changes, and item
pictures that are still on their way. No window, no network: the cards and the downloads are stand-ins.

    python3.12 -m unittest tests.test_helpers_say_why        (or tests/runall.sh)"""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import mapprofit as MP                      # noqa: E402
from soe2 import mapprofit_page as MPP                # noqa: E402
from soe2 import favours_page as FP                   # noqa: E402
from soe2 import topup as TU                          # noqa: E402
from soe2 import wealth as W                          # noqa: E402
from soe2.mapprofit_page import MapProfitPage         # noqa: E402
from soe2.favours_page import FavoursPage             # noqa: E402

_TMP = None


def setUpModule():                         # (the map in progress is saved: never into the real data folder)
    from soe2 import config
    global _TMP
    _TMP = (tempfile.TemporaryDirectory(), mock.patch.object(config, "DATA_DIR", None))
    _TMP[1].new = _TMP[0].name
    _TMP[1].start()


def tearDownModule():
    _TMP[1].stop()
    _TMP[0].cleanup()


class App(MapProfitPage):
    br_area = "hideout"
    _mp_restored = True

    def __init__(self):
        self.notes, self.reviews, self.status = [], [], []

    def mp_on(self):
        return True

    def mp_price(self, n):
        return {"Divine Orb": 1.0}.get(n)

    def mp_refs(self):
        return None

    def mp_paint(self):
        pass

    def mp_map_name(self, where):
        return "Sun Temple"

    def mp_note(self, title, sub=""):
        self.notes.append((title, sub))

    def mp_review(self, pend):
        self.reviews.append(pend)


def reads(inv):
    return (mock.patch.object(MP, "identify", lambda *x, **k: (dict(inv), 0)),
            mock.patch.object(MP, "log_add", lambda e: None),
            mock.patch.object(TU, "learned", lambda: {}),
            mock.patch.object(TU, "cfg", lambda: {"items": []}))


class MapProfitSaysWhy(unittest.TestCase):
    def run_with(self, inv, fn):
        ps = reads(inv)
        for p in ps:
            p.start()
        try:
            return fn()
        finally:
            for p in ps:
                p.stop()

    def test_no_map_waiting(self):
        a = App()
        self.run_with({"Divine Orb": 2}, lambda: a.mp_seen({"cells": [1]}))
        self.assertEqual(a.notes, [(MPP.NOTE_NO_MAP, MPP.NOTE_NO_MAP_SUB)])
        self.assertEqual(a.reviews, [])

    def test_a_map_waiting_shows_the_check_window_and_no_note(self):
        a = App()

        def go():
            a.mp_seen({"cells": [1]})
            a.mp_area("map", "hideout", ("A", 1), False)
            a.mp_area("hideout", "map", None, True)
            a.notes.clear()
            a.mp_seen({"cells": [1]})
        self.run_with({"Divine Orb": 2}, go)
        self.assertEqual(len(a.reviews), 1)
        self.assertEqual(a.notes, [])

    def test_read_long_after_the_map_says_its_total(self):
        a = App()

        inv = {}

        def go():
            a.mp_seen({"cells": [1]})                       # the read before the map, empty
            a.notes.clear()
            inv["Divine Orb"] = 2
            a.mp_area("map", "hideout", ("A", 1), False)
            a.mp_area("hideout", "map", None, True)
            a.mp_pending["left"] = time.time() - MP.DONE_SECS - 5
            a.mp_seen({"cells": [1]})
        ps = (mock.patch.object(MP, "identify", lambda *x, **k: (dict(inv), 0)),) + reads({})[1:]
        for p in ps:
            p.start()
        try:
            go()
        finally:
            for p in ps:
                p.stop()
        self.assertEqual(a.reviews, [], "the read closed the map: no check window")
        self.assertEqual(len(a.notes), 1)
        self.assertTrue(a.notes[0][0].startswith("Map counted: +"), a.notes)

    def test_started_at_home_reads_too(self):
        """The app started while you were in your hideout: no area change yet, the log's last area says where."""
        a = App()
        a.br_area, a.br_area_start = None, "hideout"
        self.assertIsNotNone(self.run_with({"Divine Orb": 2}, lambda: a.mp_seen({"cells": [1]})))
        a.br_area_start = "map"
        self.assertIsNone(self.run_with({"Divine Orb": 2}, lambda: a.mp_seen({"cells": [1]})))

    def test_an_error_is_said(self):
        a = App()

        def boom(*x, **k):
            raise ValueError("x")
        with mock.patch.object(MP, "identify", boom), mock.patch.object(TU, "learned", lambda: {}):
            with self.assertRaises(ValueError):          # (topup_seen logs it: the status line says so too)
                a.mp_seen({"cells": [1]})
        self.assertEqual(a.notes, [(MPP.NOTE_FAILED, "")])

    def test_an_error_showing_the_count_is_said(self):
        a = App()
        pend = a.mp_pending = {"run": {}}
        with mock.patch.object(MapProfitPage, "_mp_entry", lambda *x: 1 / 0), \
                mock.patch.object(MPP.buglog, "caught", lambda *x, **k: None):
            self.assertIsNone(a.mp_read_card(pend))
        self.assertEqual(a.notes, [(MPP.NOTE_FAILED, "")])

    def test_a_check_window_with_your_changes_is_said(self):
        class Win:
            mp_edited = True

            def winfo_exists(self):
                return True

        class A2(App):
            mp_review = MapProfitPage.mp_review
        a = A2()
        a.mp_rev = Win()
        self.assertIs(a.mp_review({}), a.mp_rev)
        self.assertEqual(a.notes, [(MPP.NOTE_EDITED, "")])

    def test_the_note_without_a_window_is_the_status_line(self):
        class A3(MapProfitPage):
            said = None

            def _say(self, text, secs=30):
                self.said = text
        a = A3()
        self.assertIsNone(a.mp_note(MPP.NOTE_NO_MAP))
        self.assertEqual(a.said, "Map Profit: No map to count")


class Art:
    GIVE_UP = 5

    def __init__(self, wait=(), misses=0):
        self.wait, self.misses = set(wait), misses


class Fav(FavoursPage):
    def __init__(self):
        self.notes, self.bg, self.fetched = [], [], 0

    def favours_note(self, title, sub=""):
        self.notes.append((title, sub))

    def run_bg(self, work, done):
        self.bg.append((work, done))

    def mp_art_fetch(self):
        self.fetched += 1


class FavoursSaysLoading(unittest.TestCase):
    def test_loading_while_pictures_are_on_their_way(self):
        a = Fav()
        with mock.patch.object(W.WPRICES, "parts", {"Currency": {}}):
            self.assertFalse(a.favours_loading(3), "no downloader: nothing on its way")
            a._mp_art = Art(wait={"u"})
            self.assertTrue(a.favours_loading(3))
            self.assertFalse(a.favours_loading(0), "every reward named: nothing to wait for")
            a._mp_art = Art(wait={"u"}, misses=5)
            self.assertFalse(a.favours_loading(3), "the downloads gave up: not loading")
            a._mp_art = Art()
            self.assertFalse(a.favours_loading(3), "all arrived")

    def test_no_prices_yet_asks_for_them_once(self):
        a = Fav()
        asked = []
        with mock.patch.object(W.WPRICES, "parts", {}), mock.patch.object(W.WPRICES, "ensure", asked.append), \
                mock.patch.dict(FP.__dict__, {}), mock.patch.dict("soe2.config.SETTINGS", {"league": "Std"}):
            self.assertFalse(a.favours_loading(3), "nothing asked: not loading")
            self.assertTrue(a.favours_prices_start())
            self.assertFalse(a.favours_prices_start(), "one at a time")
            self.assertTrue(a.favours_loading(0), "prices on their way")
            work, done = a.bg[0]
            work()
            done(None)
            self.assertEqual(asked, ["Std"])
            self.assertEqual(a.fetched, 1, "then the pictures")
            self.assertFalse(a.favours_loading(3))
        with mock.patch.object(W.WPRICES, "parts", {"Currency": {}}):
            self.assertFalse(Fav().favours_prices_start(), "prices loaded: nothing asked")

    def test_the_press_says_so(self):
        """The job's done(): the window seen, rewards unnamed, pictures on their way -> the one line."""
        import inspect
        src = inspect.getsource(FavoursPage.favours_look_job)
        self.assertIn('self.favours_loading(res.get("unnamed") or 0)', src)
        self.assertIn("self.favours_note(NOTE_LOADING, NOTE_LOADING_SUB)", src)
        self.assertIn('"unnamed": len(left)', src)

    def test_the_note_without_a_window_is_the_status_line(self):
        class F2(FavoursPage):
            said = None

            def _say(self, text, secs=30):
                self.said = text
        a = F2()
        self.assertIsNone(a.favours_note(FP.NOTE_LOADING))
        self.assertEqual(a.said, "Favours prices: Item pictures still loading")


if __name__ == "__main__":
    unittest.main()
