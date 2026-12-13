"""Owner dump, 28 Nov: the map rank card never covers an alert. It sits under the alert card and under any trade
whisper card at the top of the game, moves the moment one shows or goes, and goes back when they are gone."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import alertcard as AC  # noqa: E402


def overlap(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


class BelowAll(unittest.TestCase):
    def test_nothing_up_keeps_its_spot(self):
        self.assertEqual(AC.below_all([], 100, 80, 400), 80)
        self.assertEqual(AC.below_all([None], 100, 80, 400), 80)

    def test_under_every_card_it_would_meet(self):
        alert, whisper = (100, 40, 400, 120), (120, 168, 400, 90)       # the whisper under the alert
        y = AC.below_all([whisper, alert], 100, 80, 400)                 # (any order)
        self.assertEqual(y, 168 + 90 + 8)
        for s in (alert, whisper):
            self.assertFalse(overlap((100, y, 400, 100), s))

    def test_a_card_off_to_the_side_is_left_alone(self):
        self.assertEqual(AC.below_all([(900, 40, 300, 300)], 100, 80, 400), 80)

    def test_the_old_one_spot_form_still_works(self):
        self.assertEqual(AC.below((100, 40, 400, 120), 100, 80, 400), 168)


class Listeners(unittest.TestCase):
    def test_a_change_tells_every_listener_once(self):
        root = object()
        seen = []
        AC.on_change(root, lambda: seen.append(1))
        AC.on_change(root, lambda: seen.append(2))
        AC.changed(root)
        self.assertEqual(sorted(seen), [1, 2])

    def test_a_listener_that_breaks_does_not_stop_the_rest(self):
        root = object()
        seen = []
        AC.on_change(root, lambda: 1 / 0)
        AC.on_change(root, lambda: seen.append(1))
        AC.changed(root)
        self.assertEqual(seen, [1])

    def test_the_same_listener_is_kept_once(self):
        root = object()
        seen = []

        def f():
            seen.append(1)
        AC.on_change(root, f)
        AC.on_change(root, f)
        AC.changed(root)
        self.assertEqual(seen, [1])


class RankCardMoves(unittest.TestCase):
    """A real alert card and a stand-in rank card: it moves under the alert when it shows, back when it goes."""

    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        AC.cfg()["where"] = "top"

    def tearDown(self):
        AC.card(self.root).end()
        self.root.destroy()

    def test_under_the_alert_then_back(self):
        import tkinter as tk
        from soe2.ovparts import OverlayParts

        class App(OverlayParts):
            pass
        a = App()
        a.root = self.root
        game = (0, 0, 1920, 1080)
        rank = tk.Toplevel(self.root)
        rank.overrideredirect(True)
        y0 = int(1080 * AC.TOP_GAP)
        rank.geometry(f"420x120+750+{y0}")
        rank.update()
        a.maprank_win, a._maprank_y0 = rank, y0
        AC.on_change(self.root, a.maprank_fit)
        row = AC.show(self.root, "Delirium", "End it now", game=game)
        self.root.update()
        spot = AC.taken(self.root)
        self.assertIsNotNone(spot)
        self.assertFalse(overlap((rank.winfo_x(), rank.winfo_y(), 420, 120), spot), (spot, rank.winfo_y()))
        row.card_close()
        self.root.update()
        self.assertEqual(rank.winfo_y(), y0, "back in its own spot")

    def test_a_withdrawn_alert_frees_its_spot(self):
        AC.show(self.root, "Breach", "", game=(0, 0, 1920, 1080))
        self.root.update()
        self.assertIsNotNone(AC.taken(self.root))
        AC.card(self.root).win.withdraw()
        self.root.update()
        self.assertIsNone(AC.taken(self.root))


if __name__ == "__main__":
    unittest.main()
