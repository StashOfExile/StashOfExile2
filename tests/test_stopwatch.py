"""Roadmap nmx66vgci: a Stopwatch on the Overlay beside Notes and Calc. One press of its key starts or stops it."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2.core import stopwatch as SW  # noqa: E402


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class Watch(unittest.TestCase):
    def setUp(self):
        self.c = Clock()
        self.w = SW.Stopwatch(self.c)

    def test_new_is_stopped_at_zero(self):
        self.assertFalse(self.w.running)
        self.assertEqual(self.w.elapsed(), 0)

    def test_one_toggle_starts_the_next_stops(self):
        self.assertTrue(self.w.toggle())
        self.c.t += 12.5
        self.assertEqual(self.w.elapsed(), 12.5)
        self.assertFalse(self.w.toggle())
        self.c.t += 100
        self.assertEqual(self.w.elapsed(), 12.5, "stopped: the time holds")

    def test_start_again_carries_on(self):
        self.w.toggle()
        self.c.t += 5
        self.w.toggle()
        self.c.t += 60
        self.w.toggle()
        self.c.t += 3
        self.assertEqual(self.w.elapsed(), 8)

    def test_reset_goes_to_zero_and_stops(self):
        self.w.toggle()
        self.c.t += 5
        self.w.reset()
        self.assertFalse(self.w.running)
        self.assertEqual(self.w.elapsed(), 0)

    def test_a_clock_going_back_never_makes_it_negative(self):
        self.w.toggle()
        self.c.t -= 50
        self.assertEqual(self.w.elapsed(), 0)


class Text(unittest.TestCase):
    def test_minutes_seconds_tenths(self):
        self.assertEqual(SW.fmt(0), "0:00.0")
        self.assertEqual(SW.fmt(12.56), "0:12.5")
        self.assertEqual(SW.fmt(75.04), "1:15.0")

    def test_hours_when_past_one(self):
        self.assertEqual(SW.fmt(3600 + 62.3), "1:01:02.3")

    def test_bad_values_read_zero(self):
        self.assertEqual(SW.fmt(None), "0:00.0")
        self.assertEqual(SW.fmt(-3), "0:00.0")


class Window(unittest.TestCase):
    """The window on the Overlay: built once, the time and Start or Stop change in place."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import test_split_layout as T  # noqa: F401  sets HOME first
        import tkinter as tk
        try:
            cls.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        cls.root.withdraw()
        cls.T = T

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def app(self):
        from soe2.helpers.stopwatch_ov import StopwatchOverlay
        T = self.T

        class App(StopwatchOverlay, T.FakeApp):
            def ov_font(self, n):
                return n

            def ov_px(self, n):
                return n

            def ov_btn(self, style="TButton"):
                return style

            def overlay_lock(self, on):
                pass

            def ov_enabled(self):
                return True

            def bar_cfg(self):
                return self.cfg.setdefault("bar", {})

            def sw_save(self):
                pass

            def log_error(self, what):
                raise AssertionError(what)
        a = App(self.root)
        a.sw_cfg().update(shown=False, x=10, y=10)
        a._sw = SW.Stopwatch(Clock())
        return a

    def test_key_starts_shows_and_stops_in_place(self):
        a = self.app()
        try:
            self.assertTrue(a.sw_key())                       # one press: running, and the window shows
            self.assertTrue(a.sw_shown())
            win, label, go = a.sw_win, a.sw_time, a.sw_go
            self.assertEqual(go.cget("text"), "Stop")
            a._sw.clock.t += 61.2
            a.sw_paint()
            self.assertEqual(label.cget("text"), "1:01.2")
            self.assertFalse(a.sw_key())                      # the next press stops it
            self.assertEqual(go.cget("text"), "Start")
            self.assertIs(a.sw_win, win, "the same window: nothing rebuilt")
            self.assertIs(a.sw_time, label)
            a.sw_reset()
            self.assertEqual(label.cget("text"), "0:00.0")
        finally:
            a.sw_close(remember=False)

    def test_off_on_the_bar_the_key_does_nothing(self):
        a = self.app()
        a.bar_cfg()["stopwatch"] = False
        self.assertIsNone(a.sw_key())
        self.assertFalse(a.sw_shown())
        self.assertFalse(a._sw.running)

    def test_on_the_bar_beside_calc(self):
        from soe2.merged_page import MergedOverlay
        self.assertEqual(MergedOverlay.TOOL_NAMES["stopwatch"], "Stopwatch")
        from soe2 import ovquick, names
        self.assertIn(("Stopwatch", "stopwatch"), ovquick.QUICK_BAR)
        self.assertIn("Stopwatch", names.FEATURES)

    def test_the_key_is_set_in_keybinds_with_its_default(self):
        from soe2 import tracker_page as TP
        self.assertEqual(TP.DEFAULT_HOTKEYS["tracker:key_stopwatch"], "Ctrl+Shift+S")
        self.assertEqual(TP.DEFAULTS["key_stopwatch"], "Ctrl+Shift+S")
        self.assertNotIn("Ctrl+Shift+S", [v for k, v in TP.DEFAULT_HOTKEYS.items() if k != "tracker:key_stopwatch"])
        self.assertIn("stopwatch", TP.TrackerPage.OV_KEYS)


if __name__ == "__main__":
    unittest.main()
