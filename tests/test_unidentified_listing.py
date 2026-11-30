"""Price check owner: a listing the trade data marks unidentified says "Unidentified" once, in red, in its flags row
(3.4.0 test: it said it twice). Only the rows already fetched.

    python3.12 -m unittest tests.test_unidentified_listing"""
import tkinter as tk
import unittest
from unittest import mock

import test_pricecheck_layout as L
from soe2 import listingcard as LC, trade as T
from soe2.style import C


class Rows(unittest.TestCase):
    def test_no_extra_mod_line(self):
        self.assertFalse(hasattr(LC, "with_unid"), "the word lives in the flags row only")
        self.assertEqual(LC.mod_color("missing"), C["red"])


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
        from soe2.config import SETTINGS
        self.addCleanup(SETTINGS.__setitem__, "pc_view", SETTINGS.get("pc_view"))
        for v in LC.VIEWS:
            SETTINGS["pc_view"] = v
            self.app.pc_draw_list(self.app.records[1])
            self.pump()
            found = []

            def walk(w):
                for c in w.winfo_children():
                    if isinstance(c, tk.Label) and "Unidentified" in str(c.cget("text")):
                        found.append(str(c.cget("fg")).lower())
                    walk(c)
            walk(self.app.pcv.lst)
            self.assertEqual(found, [C["red"].lower()], f"{v}: one Unidentified, in red, on the unidentified row only")


if __name__ == "__main__":
    unittest.main()
