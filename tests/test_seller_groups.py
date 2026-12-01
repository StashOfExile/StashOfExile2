"""Price check owner: listings from the same seller account sit together under one header, "<seller> · N listings"
(hover: "Same seller has N of these"); everyone else stays as they were. Only the results already fetched.

    python3.12 -m unittest tests.test_seller_groups"""
import tkinter as tk
import unittest
from unittest import mock

import test_pricecheck_layout as L
from soe2 import listingcard as LC, trade as T


def facts(*sellers, times=None):
    return [{"seller": s, "price": (i + 1, "divine"), "times": (times or {}).get(i, 1)} for i, s in enumerate(sellers)]


def shape(blocks):
    return [("head", b[1], b[2]) if b[0] == "head" else b[1] for b in blocks]


class Blocks(unittest.TestCase):
    def test_one_seller_with_three(self):
        got = LC.seller_blocks(facts("x", "a", "b", "a", "a", "c"))
        self.assertEqual(shape(got), [0, ("head", "a", 3), 1, 3, 4, 2, 5], "a's three sit together where a first was")

    def test_two_sellers_with_two(self):
        got = LC.seller_blocks(facts("a", "b", "a", "b", "c"))
        self.assertEqual(shape(got), [("head", "a", 2), 0, 2, ("head", "b", 2), 1, 3, 4])

    def test_all_different(self):
        got = LC.seller_blocks(facts("a", "b", "c"))
        self.assertEqual(shape(got), [0, 1, 2], "no headers")

    def test_the_sort_inside_a_group_is_kept(self):
        f = facts("a", "b", "a")
        got = [b[2]["price"][0] for b in LC.seller_blocks(f) if b[0] == "card"]
        self.assertEqual(got, [1, 3, 2])

    def test_n_counts_what_each_listing_stands_for(self):
        got = LC.seller_blocks(facts("a", "a", times={0: 3}))
        self.assertEqual(got[0], ("head", "a", 4))


class Drawn(unittest.TestCase):
    setUpClass = classmethod(L.Layout.setUpClass.__func__)
    @classmethod
    def tearDownClass(cls):
        L.Layout.tearDownClass.__func__(cls)
        import gc
        gc.collect()          # (Tk's leftovers go here, on the main thread, not later on another one)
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

    def test_a_seller_with_three_gets_one_header_and_nothing_is_fetched(self):
        orig = L.rec_of

        def rec_with_sellers(name, rid):
            rec = orig(name, rid)
            for i, lid in enumerate(rec["stages"][0]["ids"]):
                T.RAW_LISTINGS[lid]["listing"]["account"]["name"] = "shopkeeper" if i in (1, 3, 4) else f"other{i}"
            return rec
        with mock.patch.object(L, "rec_of", rec_with_sellers), \
                mock.patch.object(T, "fetch_rich", side_effect=AssertionError("fetched")), \
                mock.patch.object(T, "fetch_prices", side_effect=AssertionError("fetched")):
            self.show("rare_gloves_quality_sockets")
        texts = self.labels()
        self.assertIn("shopkeeper  ·  3 listings", texts)
        self.assertEqual(sum(1 for t in texts if t.startswith("shopkeeper")), 1, "the name once, in its header")
        self.assertFalse([t for t in texts if t.startswith("◆")], "no colored mark any more")


if __name__ == "__main__":
    unittest.main()
