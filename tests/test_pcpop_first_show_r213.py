"""r213 owner: "Price check card: draw AND redraw flicker and blink still happening." A card that opens had no width
yet, so its rows wrapped narrow and wrapped again after it showed. It now lays out unseen and shows once: the rows
wrap at the card's real width when it shows, and nothing is left to lay out after.

Canvas card: each mod row's text wraps through its canvas text item's width option, at the room the layout gives it
for the canvas's real width."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_pcpop_compact_341 as CC                    # noqa: E402  (its harness: fixture items, no network)
from soe2.core import cardlayout as L                  # noqa: E402


class FirstShow(CC.CardFrame):
    for _n in [n for n in dir(CC.CardFrame) if n.startswith("test_")]:
        locals()[_n] = None

    def check_wraps(self, p):
        cv, card = p.pp_cv, p.pp_card
        width = cv.winfo_width()
        self.assertGreater(width, 300)
        self.assertEqual(card._width, width, "laid out at the canvas's real width")
        out, _end = L.layout(card.root, 0, width, card.measure)
        rows = [t["key"] + ".tl" for t in card.shown_ticks() if "mod" in t]
        self.assertTrue(rows)
        for key in rows:
            x0, _y0, x1, _y1 = out[key]
            want = x1 - x0                                  # the text's room in its row
            self.assertEqual(int(cv.itemcget(card.it[key], "width")), want, key)
        self.assertIsNone(card._job, "nothing waits to lay out")

    def test_rows_wrap_at_the_real_width_when_shown(self):
        p, rec, _t = self.card("rare_ring")
        self.check_wraps(p)

    def test_opened_again_wraps_again(self):
        p, rec, _t = self.card("rare_ring")
        p.pcpop_close()
        self.root.update()
        p.pcpop_show(rec)
        self.root.update()
        self.check_wraps(p)


if __name__ == "__main__":
    unittest.main()
