"""Price check owner: clicking a section header (Base and properties, Requirements, Augments, Item flags, Mods, Pseudo
filters, Trade filters) shows or hides that section's body only. The card isn't drawn again, no widget is destroyed or
made, nothing is searched or read, and each section's open or closed state is kept.

    python3.12 -m unittest tests.test_pc_fold_in_place"""
import unittest
from unittest import mock

import test_pricecheck_layout as L
from soe2.config import SETTINGS


def all_widgets(w):
    out = [w]
    for c in w.winfo_children():
        out += all_widgets(c)
    return out


class FoldInPlace(unittest.TestCase):
    # the price check page as test_pricecheck_layout builds it (its own tests aren't run twice)
    setUpClass = classmethod(L.Layout.setUpClass.__func__)
    @classmethod
    def tearDownClass(cls):
        L.Layout.tearDownClass.__func__(cls)
        import gc
        gc.collect()          # (Tk's leftovers go here, on the main thread, not later on another one)
    setUp, size, pump, show, card = L.Layout.setUp, L.Layout.size, L.Layout.pump, L.Layout.show, L.Layout.card

    def click_head(self, cv, key):
        x0, y0, _x1, _y1 = cv.bbox(f"cardsec_{key}")
        cv.event_generate("<Button-1>", x=int(x0) + 3, y=int(y0) + 3)

    def layout(self, cv):
        """Every visible item's place, and the card's height."""
        return ({i: tuple(cv.coords(i)) for i in cv.find_all() if cv.itemcget(i, "state") != "hidden"},
                int(float(cv.cget("height"))))

    def test_each_header_folds_only_its_section_in_place(self):
        SETTINGS["pc_fold"] = {}
        rec = self.show("rare_gloves_quality_sockets")
        cv = self.card()
        keys = list(cv._secs)
        self.assertGreaterEqual(len(keys), 4, keys)
        widgets = all_widgets(self.root)
        start = self.layout(cv)
        searched = []
        with mock.patch.object(self.app, "_detail_card", side_effect=AssertionError("built again")), \
                mock.patch.object(self.app, "reprice", lambda ids: searched.append(ids)), \
                mock.patch.object(self.app, "pc_show", side_effect=AssertionError("shown again")):
            for key in keys:
                was = cv._secs[key]["open"]
                below = [k for k in keys if keys.index(k) > keys.index(key)]
                y_below = {k: cv.coords(cv._secs[k]["tid"])[1] for k in below}
                self.click_head(cv, key)
                self.assertEqual(cv._secs[key]["open"], not was, key)
                self.assertEqual(SETTINGS["pc_fold"][key], was, f"{key}: remembered")
                h = cv._secs[key]["h"]
                for k in below:                       # everything under it moved by the body's height, nothing else
                    self.assertAlmostEqual(cv.coords(cv._secs[k]["tid"])[1], y_below[k] + (h if not was else -h),
                                           delta=0.5, msg=f"{key} -> {k}")
                state = "normal" if not was else "hidden"
                for i in cv.find_withtag(f"cardbody_{key}"):
                    self.assertEqual(cv.itemcget(i, "state"), state, key)
            # fast clicks: every header twice more, back to where it started
            for key in keys:
                self.click_head(cv, key)
            for key in keys:
                self.click_head(cv, key)
                self.click_head(cv, key)
            self.pump()
        self.assertIs(self.card(), cv, "the same card")
        self.assertEqual(all_widgets(self.root), widgets, "no widget destroyed or made")
        self.assertEqual(searched, [], "nothing searched")
        del rec, start

    def test_fold_and_unfold_twice_is_the_same_card(self):
        SETTINGS["pc_fold"] = {}
        self.show("rare_gloves_quality_sockets")
        cv = self.card()
        start = self.layout(cv)
        for key in list(cv._secs):
            self.click_head(cv, key)
            self.click_head(cv, key)
        self.pump()
        self.assertEqual(self.layout(cv), start)

    def test_fold_all_in_place(self):
        SETTINGS["pc_fold"] = {}
        rec = self.show("rare_gloves_quality_sockets")
        cv = self.card()
        with mock.patch.object(self.app, "_detail_card", side_effect=AssertionError("built again")):
            self.app.card_fold_all(rec)
            self.pump()
            self.assertTrue(all(not s["open"] for s in cv._secs.values()))
            self.app.card_fold_all(rec)
            self.pump()
            self.assertTrue(all(s["open"] for s in cv._secs.values()))

    def test_a_tick_after_a_fold_lands_on_its_box(self):
        SETTINGS["pc_fold"] = {"props": False, "stats": False}
        rec = self.show("rare_gloves_quality_sockets")
        cv = self.card()
        self.click_head(cv, "props")                     # Mods moves up
        v = self.app.pcv
        idx, (m, _on, rect) = next((i, r) for i, r in sorted(v.card_rows.items()) if r[1] and r[0].get("sid")
                                   and r[0].get("kind") != "Total")
        self.app.card_toggle(rec, m, False)
        self.app.card_toggle(rec, m, True)
        self.pump()
        bx, by = cv.coords(rect)[:2]
        tx = cv.coords(cv.find_withtag(f"cardchk{idx}")[0])
        self.assertTrue(bx <= tx[0] <= bx + 20 and by <= tx[1] <= by + 20, (bx, by, tx))

    def test_a_folded_section_stays_folded_on_the_next_item(self):
        SETTINGS["pc_fold"] = {}
        self.show("rare_gloves_quality_sockets")
        self.click_head(self.card(), "stats")
        self.show("rare_gloves_quality_sockets", rid=2)
        self.assertFalse(self.card()._secs["stats"]["open"])


if __name__ == "__main__":
    unittest.main()
