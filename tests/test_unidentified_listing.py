"""Price check owner: a listing the trade data marks unidentified says "Unidentified" in red where its mods would be.
Only the rows already fetched.

    python3.12 -m unittest tests.test_unidentified_listing"""
import tkinter as tk
import unittest
from unittest import mock

import test_pricecheck_layout as L
from soe2 import listingcard as LC, trade as T
from soe2.style import C


class Rows(unittest.TestCase):
    def test_an_unidentified_listing_gets_the_word(self):
        self.assertEqual(LC.with_unid({"flags": ["unidentified"]}, []), [LC.UNID])
        self.assertEqual(LC.mod_color("unid"), C["red"])

    def test_a_normal_listing_is_unchanged(self):
        mods = [("P1", "+60 to maximum Life", "explicit")]
        self.assertEqual(LC.with_unid({"flags": []}, mods), mods)
        self.assertEqual(LC.with_unid({"flags": ["unidentified"]}, mods), mods, "it has mods: they show")


class Drawn(unittest.TestCase):
    setUpClass = classmethod(L.Layout.setUpClass.__func__)
    @classmethod
    def tearDownClass(cls):
        L.Layout.tearDownClass.__func__(cls)
        import gc
        gc.collect()          # (Tk's leftovers go here, on the main thread, not later on another one)
    setUp, size, pump, show, card = L.Layout.setUp, L.Layout.size, L.Layout.pump, L.Layout.show, L.Layout.card

    def test_one_unidentified_row_and_one_normal_row(self):
        orig = L.rec_of

        def rec_unid(name, rid):
            rec = orig(name, rid)
            raw = T.RAW_LISTINGS[rec["stages"][0]["ids"][0]]["item"]
            raw["identified"] = False
            raw.pop("explicitMods", None)
            return rec
        with mock.patch.object(L, "rec_of", rec_unid), \
                mock.patch.object(T, "fetch_rich", side_effect=AssertionError("fetched")), \
                mock.patch.object(T, "fetch_prices", side_effect=AssertionError("fetched")):
            self.show("rare_gloves_quality_sockets")
        found = []

        def walk(w):
            for c in w.winfo_children():
                if isinstance(c, tk.Label) and str(c.cget("text")) == "Unidentified":
                    found.append(str(c.cget("fg")).lower())
                walk(c)
        walk(self.app.pcv.lst)
        # (the flags row keeps its own "? Unidentified" mark in text color)
        self.assertEqual(found.count(C["red"].lower()), 1, "one red Unidentified, on the unidentified row only")


if __name__ == "__main__":
    unittest.main()
