"""3.4.0 test: a changed Item flag's pill stays on its row when a section folds, and hides with Item Flags (a stray
brown box was left next to the Fractured row). Nothing is searched.

    python3.12 -m unittest tests.test_flag_pill_fold"""
import unittest

import test_pricecheck_layout as L
from soe2.config import SETTINGS


class PillFold(unittest.TestCase):
    setUpClass = classmethod(L.Layout.setUpClass.__func__)
    @classmethod
    def tearDownClass(cls):
        L.Layout.tearDownClass.__func__(cls)
        import gc
        gc.collect()
    setUp, size, pump, show, card = L.Layout.setUp, L.Layout.size, L.Layout.pump, L.Layout.show, L.Layout.card

    def click_flag(self, cv, key):
        hit = [i for i in cv.find_withtag(f"cardtri_{key}") if "cardtri_hit" in cv.gettags(i)][0]
        bb = cv.bbox(hit)
        cv.event_generate("<Button-1>", x=bb[0] + 5, y=bb[1] + 5)
        self.pump()
        return hit

    def test_the_pill_follows_its_row(self):
        SETTINGS["pc_fold"] = {}
        rec = self.show("rare_amulet_fractured")
        cv = self.card()
        hit = self.click_flag(cv, "corrupted")
        pill = cv.find_withtag("cardtri_corrupted_pill")
        self.assertTrue(pill, "Corrupted set: its pill")
        for key in ("stats", "props"):                   # (a fold below Item Flags, then one above)
            for _n in range(2):
                self.app.card_fold(rec, key, cv._secs[key]["open"])
                self.pump()
                self.assertIs(self.card(), cv, "folded in place")
                row, pb = cv.bbox(hit), cv.bbox(pill[0])
                self.assertTrue(row[1] <= pb[1] and pb[3] <= row[3], f"{key}: the pill on its row")
        self.app.card_fold(rec, "misc", True)
        self.pump()
        self.assertEqual(cv.itemcget(pill[0], "state"), "hidden", "Item Flags folded: the pill goes with it")
        self.app.card_fold(rec, "misc", False)
        self.pump()
        self.assertIn("1 set", cv.itemcget(cv._secs["misc"]["tid"], "text"), "the count it has now")
        SETTINGS["pc_fold"] = {}


if __name__ == "__main__":
    unittest.main()
