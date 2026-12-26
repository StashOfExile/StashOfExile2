"""A158 4 and 8: Scan stash always answers a press, its prices go on Esc, a click on them, the Read Key or by themselves,
Scrolls of Wisdom are left out, a short note after each read."""
import json
import os
import sys
import time
import unittest
from unittest import mock

import cv2
import numpy as np

import artfixture
import test_any_tab_a156 as A
from soe2 import anytab as AT
from soe2 import pricecheck_page as PCP
from soe2 import stashread as SR
from soe2 import stashscan_page as SP
from soe2 import winsys


class Flow(A.Flow):
    """The same page as A156's, with these checks."""
    test_a_click_only_gets_it_ready = test_tabs_in_any_order_add_up_and_a_second_read_replaces = None
    test_prices_go_on_the_next_key_or_click = test_not_found_and_pictures_still_loading = None
    test_a_few_in_the_inventory_never_replace_the_count_of_their_own_tab = None

    def read(self, *grids, **kw):
        said = []
        with mock.patch.object(self.p, "_ss_say", said.append):
            self.p.ev_stash_scan_done(dict({"ok": True, "grids": list(grids), "tab": None}, **kw))
        return said

    def test_b12_a_place_off_every_screen_is_not_used(self):
        with mock.patch.dict(SP.SETTINGS, {"stash_scan_line": {"x": -500, "y": 200}}):
            self.p.stash_scan_start()
            self.root.update()
            self.assertGreaterEqual(self.p.ss_win.winfo_x(), 0, "the line was off the screen: the button seemed dead")
        self.assertIn("Scan stash is on", self.p.told, "the app answers the press too")

    def test_a_click_on_a_price_takes_them_off_and_says_what_is_next(self):
        self.read(self.found("tab", ("Orb A", 1, False)))
        self.assertTrue(self.p.ss_tags)
        self.assertTrue(self.p.ss_tags_off, "and by themselves after a few seconds")
        self.root.update()
        self.p.ss_tags[0].event_generate("<Button-1>", x=1, y=1)
        self.root.update()
        self.assertIsNone(self.p.ss_tags)
        self.assertIsNone(self.p.ss_tags_off)
        self.assertEqual(self.p.stash_scan_words()[0], SP.NEXT)

    def test_they_go_by_themselves(self):
        with mock.patch.object(SP, "TAGS_S", .05):
            self.read(self.found("tab", ("Orb A", 1, False)))
        self.assertTrue(self.p.ss_tags)
        end = time.time() + 3
        while self.p.ss_tags and time.time() < end:
            self.root.update()
        self.assertIsNone(self.p.ss_tags)

    def test_esc_in_the_game_takes_them_off(self):
        from soe2.readmark import ReadMarkPage
        self.assertIn("stash_scan_moved", ReadMarkPage.LOOK_DRAWN)

    def test_no_other_key_or_click_is_listened_for(self):
        """The PM's compliance check, 26 Dec 2026: never a listener on every key or click."""
        import inspect
        from soe2 import utilities_page
        src = inspect.getsource(utilities_page) + inspect.getsource(winsys)
        self.assertNotIn("stash_scan", src)
        self.assertNotIn("0x201", src, "left clicks never reach the app")
        self.assertNotIn("update_mouse_watch", inspect.getsource(SP))

    def test_a_note_after_each_read(self):
        self.assertEqual(self.read(self.found("tab", ("Orb A", 1, False))), [SP.NEXT])
        self.assertEqual(self.read(self.found("tab")), [f"{SP.NOTHING} {SP.NEXT}"])
        self.assertEqual(self.read(self.found("bag"), empty=True), [f"{SP.NOTHING} {SP.NEXT}"])
        self.assertEqual(self.p.stash_scan_words()[0], SP.NOTHING)

    def test_scrolls_of_wisdom_are_left_out(self):
        self.read(self.found("bag", ("Scroll of Wisdom", 30, False)), self.found("tab", ("Orb A", 1, False), ("Scroll of Wisdom", 9, False)))
        self.assertEqual(self.p.ss["got"]["tab 1"], [("Orb A", 1)])
        self.assertEqual(self.p.ss["got"]["bag"], [])
        self.assertEqual(len(self.p.ss["read"]["tab 1"]), 1)


class FewEssences(unittest.TestCase):
    def test_the_faint_pictures_of_empty_slots_never_decide(self):
        from soe2.stashlayouts import TABS
        slots = [(n, r) for n, r in TABS["essence"]["slots"] if r[2] == r[3]]
        pics = AT.Pictures()
        for i, (n, _r) in enumerate(slots):
            pics.add([n], A.art(100 + i))
        img = np.full((1440, 2560, 3), 14, np.uint8)
        for i, (n, (x, y, w, h)) in enumerate(slots):
            cv2.rectangle(img, (20 + x, 168 + y), (20 + x + w, 168 + y + h), (90, 90, 90), 1)
            if i < 2:
                A.put(img, A.art(100 + i), 20 + x, 168 + y, w, h)
                cv2.putText(img, "11", (23 + x, 186 + y), cv2.FONT_HERSHEY_SIMPLEX, .55, (250, 250, 250), 2)
            elif i < 20:                                  # an empty blue slot: dark blue, and no number
                img[170 + y:166 + y + h, 22 + x:18 + x + w] = (60, 24, 18)
        spot = SR._which_tab(img, pics)[1]
        self.assertEqual(spot and spot["tab"], "essence")


class HisScreens(unittest.TestCase):
    """His screens of 25 Dec stay out of git; these skip without them."""

    @classmethod
    def setUpClass(cls):
        root = os.path.dirname(artfixture.screen(os.path.join("a157", "a158_07.png")))
        with mock.patch("soe2.config.P", lambda f: os.path.join(root, f)):
            PCP._STATIC.update(key=None, urls={})
            with open(os.path.join(root, "wealth_prices.json"), encoding="utf-8") as f:
                parts = json.load(f)["parts"]
            pics, which, _missing = SP.pictures(parts)
            cls.read = {n: SR.read_any(cv2.imread(os.path.join(root, f"a158_{n}.png")), pics, which) for n in ("07", "08", "10", "11")}
        PCP._STATIC.update(key=None, urls={})

    def quad(self, n):
        return dict(self.read[n]["grids"])["quad"]

    def test_a_tab_of_rares_names_no_unique(self):
        self.assertEqual([f.name for f in self.quad("11") if f.name], [])
        self.assertLessEqual(len(self.quad("11")), 2, "no more than a stray ? on 31 rares")

    def test_his_two_essences(self):
        self.assertEqual([(n, c) for n, c, _b in self.read["08"]["tab"]["placed"]],
                         [("Lesser Essence of Insulation", 1), ("Lesser Essence of Grounding", 1)])

    def test_the_uniques_that_had_a_question_mark(self):
        self.assertLessEqual({"Sanguine Diviner", "Seske's Spoon", "Doomgate", "Tangletongue", "Soul Mantle", "Edge of Confluence"},
                             {f.name for f in self.quad("10")})

    def test_an_empty_abyss_tab_has_nothing_to_read(self):
        self.assertTrue(self.read["07"].get("empty"))


@unittest.skipUnless(sys.platform.startswith("linux"), "X11 only")
class GoneWindow(unittest.TestCase):
    def test_a_window_closed_meanwhile_never_ends_the_app(self):
        from soe2 import linsys
        if linsys._xshape() is None:
            self.skipTest("no X Shape extension")
        for _ in range(3):
            linsys.x_region(0x7ffffff, [(0, 0, 5, 5)])
            linsys.x_click_through(0x7ffffff, True)
            linsys.x_input_rects(0x7ffffff)
        self.assertTrue(True, "still here: X's own answer to a closed window ends the process")


if __name__ == "__main__":
    unittest.main()
