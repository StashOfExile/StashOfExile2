"""3.3.2: In the app shows Price Checks once the price check key is up (players who move with WASD), with a 1 s
limit; the keyboard hook's slow answers are logged with the price check mode's name only."""
import time
import unittest
from unittest import mock

from soe2 import pricecheck_page as PCP


class _Root:
    def __init__(self):
        self.later = []

    def after(self, ms, fn):
        self.later.append((ms, fn))


class WaitForRelease(unittest.TestCase):
    def app(self):
        cls = next(c for c in vars(PCP).values() if isinstance(c, type) and hasattr(c, "pc_show_when_released"))
        a = cls.__new__(cls)
        a.root = _Root()
        a.shown = []
        a.app_show = lambda page, focus=True, why="": a.shown.append((page, focus, why))
        a.log_error = lambda where: None
        return a

    def test_waits_while_the_key_is_held(self):
        a = self.app()
        a.pc_key_held = 0x44
        self.assertFalse(a.pc_show_when_released())
        self.assertEqual(a.shown, [])
        self.assertEqual(len(a.root.later), 1)              # (looks again soon - a flag, no read)
        a.pc_key_held = None                                 # the key went up
        a.root.later.pop()[1]()
        self.assertEqual(a.shown, [("pricecheck", False, "price")])

    def test_shown_at_once_when_already_up(self):
        a = self.app()
        a.pc_key_held = None
        self.assertTrue(a.pc_show_when_released())
        self.assertEqual(a.shown, [("pricecheck", False, "price")])

    def test_time_limit_shows_anyway_and_logs(self):
        a = self.app()
        a.pc_key_held = 0x44
        lines = []
        with mock.patch("soe2.buglog.record", lambda kind, where, detail="", exc=None: lines.append((where, detail))):
            self.assertTrue(a.pc_show_when_released(t0=time.time() - 1.5))
        self.assertEqual(a.shown, [("pricecheck", False, "price")])
        self.assertIsNone(a.pc_key_held)
        self.assertEqual(lines, [("price check showing", "no key release within 1 s, shown anyway")])


class SlowHook(unittest.TestCase):
    def test_slow_answer_calls_the_note(self):
        from soe2.winsys import KeyWatch
        k = KeyWatch()
        got = []
        k.on_slow = got.append
        k.slow_check(time.perf_counter() - 0.5)
        time.sleep(0.1)
        self.assertEqual(len(got), 1)
        self.assertGreater(got[0], 0.2)

    def test_fast_answer_says_nothing(self):
        from soe2.winsys import KeyWatch
        k = KeyWatch()
        got = []
        k.on_slow = got.append
        k.slow_check(time.perf_counter())
        time.sleep(0.05)
        self.assertEqual(got, [])

    def test_mode_name_only(self):
        from soe2 import app
        import inspect
        src = inspect.getsource(app.App.hook_slow_note) + inspect.getsource(app.App.pc_mode_name)
        self.assertIn("In the app", src)
        self.assertIn("Price check overlay", src)
        self.assertNotIn("key_label", src)


if __name__ == "__main__":
    unittest.main()
