"""A156, his 25 Dec picks on the price card, Overlay and Setup: one window, frames to the bottom, the title band in the
item's color, Show 10 more, a search with nothing ticked, Setup's price step and the plain sound words."""
import tkinter as tk
import unittest
from unittest import mock

import test_pcpop_typing as TY

from soe2.core import searchwhy
from soe2.config import SETTINGS
from soe2.ovcard import band


class Card(unittest.TestCase):
    setUpClass = classmethod(TY.Typing.setUpClass.__func__)
    tearDownClass = classmethod(TY.Typing.tearDownClass.__func__)
    card = TY.Typing.card

    def tearDown(self):
        SETTINGS.pop("pc_beside", None)

    def cards(self):
        from soe2 import pcpop
        return [w for w in self.root.winfo_children() if getattr(w, "_title", "") == pcpop.CARD_TITLE and w.winfo_exists()]

    def test_two_presses_one_window(self):
        """Item 13: a window a close left behind goes with the next press."""
        p, rec, _t = self.card("rare_ring")
        left = p.pp_win
        p.pp_win = None                                        # as after a close that failed halfway
        p.pcpop_show(rec)
        self.assertIsNot(p.pp_win, left)
        self.assertEqual([w for w in self.cards() if w in (left, p.pp_win)], [p.pp_win])

    def test_the_second_press_uses_the_open_window(self):
        p, rec, _t = self.card("rare_ring")
        was = p.pp_win
        p.pcpop_show(rec)
        self.assertIs(p.pp_win, was)

    def test_the_frame_runs_to_the_bottom_of_both_halves(self):
        """Item 14."""
        SETTINGS["pc_beside"] = True
        p, _rec, _t = self.card("rare_ring")
        for _ in range(3):
            self.root.update()
        for cv in (p.pp_cv, p.pp_cv2):
            low = max(cv.bbox(i)[3] for i in cv.find_all() if cv.bbox(i))
            self.assertAlmostEqual(low, cv.winfo_height(), delta=4)

    def test_show_10_more_is_a_press(self):
        """Item 19: 10 listings on the press, 10 more on another press, never by itself."""
        p, rec, _t = self.card("rare_ring")
        asked = []
        rec.update(state="done", qid="q", est=.1)
        with mock.patch.object(TY.Pop, "pc_entries", lambda s, r: ([{}], 40, 1)), \
                mock.patch("soe2.pricecheck_page.listing_facts", lambda e: {"price": (5, "exalted"), "mods": []}), \
                mock.patch.object(TY.Pop, "pc_more_word", lambda s, r: "Show 10 more", create=True), \
                mock.patch.object(TY.Pop, "pc_more", lambda s, r, btn=None: asked.append(r["id"]), create=True):
            p.pcpop_fill(rec)
            self.root.update()
            self.assertIn("Show 10 more", [t for _i, t in TY.canvas_texts(p)])
            self.assertEqual(asked, [])


class Band(unittest.TestCase):
    def test_the_names_color_on_its_band_is_readable(self):
        """Item 15: yellow for rare, blue for magic, white for normal, bronze for unique."""
        def lum(c):
            v = [x / 255 for x in c]
            v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
            return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
        for color in ("#ffff77", "#8888ff", "#c8c8c8", "#af6025"):
            im = band.draw(300, 40, color)
            back = im.convert("RGB").getpixel((150, 20))
            ink = band.readable(color)
            ink = tuple(int(ink[i:i + 2], 16) for i in (1, 3, 5))
            a, b = sorted((lum(back), lum(ink)), reverse=True)
            self.assertGreaterEqual((a + .05) / (b + .05), 4.5, color)


class NothingTicked(unittest.TestCase):
    def test_a_search_press_looks_for_the_item_type(self):
        """Item 18: the trade site's button lists the item type with nothing ticked, so Search does too."""
        self.assertEqual(searchwhy.NOTHING, "Nothing is ticked. Search looks for this item type.")
        import inspect
        from soe2 import pricecheck_page
        self.assertIn('rec["open_any"] = True', inspect.getsource(pricecheck_page))


class Setup(unittest.TestCase):
    def test_pick_your_price_check(self):
        """Item 16: under the mods or beside the item, each drawn."""
        try:
            root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(str(e))
        self.addCleanup(root.destroy)
        from soe2.setup_look import PriceStep
        got = []
        st = PriceStep(root, False, lambda *a: got.append(st.beside), 800)
        self.assertEqual([n.cget("text") for _f, _c, n in st.cards.values()], ["✓ Under the mods", "Beside the item"])
        self.assertTrue(all(c.find_all() for _f, c, _n in st.cards.values()))
        st.pick(True)
        self.assertTrue(st.beside and got == [True])


class Words(unittest.TestCase):
    def test_the_text_check_stops_who_made_the_sound(self):
        """Item 17: "Sound: the app's, made by Aeske" passed because no word in it was on the check's list."""
        import os
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
        import check_ui_text as C
        for bad in ("Sound: the app's, made by Aeske", "Use the app's sound"):
            self.assertTrue(C.FILLER.search(bad), bad)
        for good in ("Default", "Your file"):
            self.assertFalse(C.FILLER.search(good), good)


if __name__ == "__main__":
    unittest.main()
