"""r216 owner: live resize was "not entirely" right: parts of the card lagged a step behind and old pixels stayed.
Each resize step now lays the card out and draws it in the same pass, before the next mouse move."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_pcpop_compact_341 as CC                    # noqa: E402  (its harness: fixture items, no network)


class ResizeSync(CC.CardFrame):
    for _n in [n for n in dir(CC.CardFrame) if n.startswith("test_")]:
        locals()[_n] = None

    def test_one_step_lays_out_the_card_before_the_next_move(self):
        p, rec, _t = self.card("rare_ring")
        w = p.pp_win
        self.assertTrue(w.resize_sync)
        self.root.update()
        x, y, ww, hh = w.winfo_x(), w.winfo_y(), w.winfo_width(), w.winfo_height()
        card = p.pp_card
        w.resize_mode, w.resize_step = "sync", 0
        w._size.update(x0=500, y0=500, g=(x, y, ww, hh), sd="e")
        with mock.patch.object(w, "after_idle", side_effect=lambda fn: fn()):
            w._resize(mock.Mock(x_root=560, y_root=500))
        self.assertEqual(w.winfo_width(), ww + 60, "the window took the size in this step")
        self.assertEqual(card._width, p.pp_cv.winfo_width(), "the card is laid out at the new width already")

    def test_the_card_uses_his_pick_and_steps(self):
        p, rec, _t = self.card("rare_ring")
        w = p.pp_win
        self.assertEqual((w.resize_mode, w.resize_step), ("sync30", 24), "r218 owner: D, with steps")
        self.root.update()
        x, y, ww, hh = w.winfo_x(), w.winfo_y(), w.winfo_width(), w.winfo_height()
        w._size.update(x0=500, y0=500, g=(x, y, ww, hh), sd="e")
        with mock.patch.object(w, "after") as after:
            w._resize(mock.Mock(x_root=537, y_root=500))
        self.assertEqual(after.call_args.args[0], 33, "one step per 33 ms at most")
        self.assertEqual(w._size["next"].split("x")[0], str(ww + 48), "37 px of drag is 2 steps of 24")


if __name__ == "__main__":
    unittest.main()
