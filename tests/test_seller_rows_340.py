"""3.4.0 test (a unique tablet, 1,481 listings, all of the first ones from one seller): one row stood for them with no
sign of it, and Show 10 more added a row a click. A seller's row now has its header (seller and count) in every
view, Show 10 more adds new copies to the seller's row, the count says how many listings are loaded, and the strip's
View and switches are drawn on the strip itself.

    python3.12 -m unittest tests.test_seller_rows_340"""
import tkinter as tk
import unittest
from unittest import mock

import test_pricecheck_layout as L
from soe2 import listingcard as LC, pricecheck_page as PP, trade as T
from soe2.config import SETTINGS


class Blocks(unittest.TestCase):
    def test_one_row_for_many_copies_gets_its_header(self):
        got = LC.seller_blocks([{"seller": "bulk", "times": 20}, {"seller": "b", "times": 1}])
        self.assertEqual(got[0], ("head", "bulk", 20))
        self.assertEqual([b[1] for b in got[1:]], [0, 1])

    def test_show_more_adds_copies_to_the_sellers_row(self):
        T.RAW_LISTINGS.update({"m1": {"id": "m1", "listing": {"account": {"name": "Bulk#1"}}, "_times": 20},
                               "m2": {"id": "m2", "listing": {"account": {"name": "Other"}}}})
        have = ["m1"]
        PP.merge_more(have, [{"id": "m2", "seller": "other", "times": 1},
                             {"id": "m3", "seller": "bulk#1", "times": 9}])
        self.assertEqual(have, ["m1", "m2"], "a new seller gets a row; a shown one doesn't repeat")
        self.assertEqual(T.RAW_LISTINGS["m1"]["_times"], 29)
        self.assertEqual(PP.PriceCheckPage._pc_loaded([T.RAW_LISTINGS["m1"], T.RAW_LISTINGS["m2"]]), 30)


class Drawn(unittest.TestCase):
    setUpClass = classmethod(L.Layout.setUpClass.__func__)
    @classmethod
    def tearDownClass(cls):
        L.Layout.tearDownClass.__func__(cls)
        import gc
        gc.collect()
    setUp, size, pump, show, card = L.Layout.setUp, L.Layout.size, L.Layout.pump, L.Layout.show, L.Layout.card

    def labels(self):
        out = []

        def walk(w):
            for c in w.winfo_children():
                if isinstance(c, tk.Label):
                    out.append(str(c.cget("text")))
                walk(c)
        walk(self.app.pcv.lst)
        return out

    def test_one_seller_row_in_every_view(self):
        orig = L.rec_of

        def one_seller(name, rid):
            rec = orig(name, rid)
            ids = rec["stages"][0]["ids"]
            T.RAW_LISTINGS[ids[0]]["listing"]["account"]["name"] = "Bulk#1"
            T.RAW_LISTINGS[ids[0]]["_times"] = 20
            rec["stages"][0]["ids"] = ids[:1]
            return rec
        self.addCleanup(SETTINGS.__setitem__, "pc_view", SETTINGS.get("pc_view"))
        with mock.patch.object(L, "rec_of", one_seller), \
                mock.patch.object(T, "fetch_rich", side_effect=AssertionError("fetched")):
            self.show("rare_gloves_quality_sockets")
            for v in LC.VIEWS:
                SETTINGS["pc_view"] = v
                self.app.pc_draw_list(self.app.records[1])
                self.pump()
                texts = self.labels()
                self.assertIn("Bulk#1  ·  20 listings", texts, f"{v}: the seller and the count")
                self.assertEqual(sum(1 for t in texts if "Bulk#1" in t), 1, f"{v}: the name once")
                self.assertEqual(self.app.pc_count_lbl.cget("text"), "SIMILAR LISTINGS · 20 of 37")

    def test_view_and_switches_are_drawn_on_the_strip(self):
        self.show("rare_gloves_quality_sockets")
        bar = self.app.pc_count_lbl
        self.assertFalse(self.app.pc_view_btn.winfo_ismapped(), "no box of its own over the strip")
        link = bar.find_withtag("link")
        self.assertTrue(link and bar.itemcget(link[0], "text").startswith("View: "))
        opened = []
        with mock.patch.object(self.app.pc_view_btn, "bar_click", lambda x, y: opened.append((x, y))):
            bb = bar.bbox(link[0])
            bar.event_generate("<Button-1>", x=bb[0] + 3, y=bb[1] + 3)
            self.pump()
        self.assertEqual(len(opened), 1, "a click opens the View menu")
        for head in (bar, self.app.pc_yours.head):          # Without runes, Compare: the app's own switch
            self.assertTrue(head.find_withtag("tog0_sw"), "the switch picture")
        on = self.app.pc_norunes_var.get()
        bb = bar.bbox("tog0_sw")
        bar.event_generate("<Button-1>", x=bb[0] + 3, y=bb[1] + 3)
        self.pump()
        self.assertEqual(self.app.pc_norunes_var.get(), not on, "a click on the switch flips it")
        self.app.pc_norunes_var.set(on)
        SETTINGS["pc_no_runes"] = on


if __name__ == "__main__":
    unittest.main()
