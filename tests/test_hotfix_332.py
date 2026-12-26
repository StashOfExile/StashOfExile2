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


class SetupLog(unittest.TestCase):
    def page(self):
        from soe2 import features_page as FP
        cls = next(c for c in vars(FP).values() if isinstance(c, type) and hasattr(c, "setup_log"))
        p = cls.__new__(cls)
        p.HELPER_GROUPS = [("Maps", ("breach", "remnant"))]
        p.helper_switch_on = lambda k: k == "breach"
        p.feat_win = None
        return p

    def lines(self, fn):
        got = []
        with mock.patch("soe2.buglog.record", lambda kind, where, detail="", exc=None: got.append((where, detail))):
            fn()
        return got

    def test_names_and_on_off_only(self):
        p = self.page()
        got = self.lines(lambda: p.setup_log("Done"))
        self.assertEqual(len(got), 1)
        where, detail = got[0]
        self.assertEqual(where, "Setup closed")
        self.assertIn("by Done", detail)
        self.assertIn("breach on", detail)
        self.assertIn("remnant off", detail)
        self.assertIn("price ", detail)

    def test_x_or_esc_is_logged_once(self):
        p = self.page()

        class W:
            def winfo_exists(self):
                return False
        self.assertEqual([w for w, _d in self.lines(lambda: p.features_close(W()))], ["Setup closed"])
        self.assertIn("X or Esc", self.lines(lambda: p.features_close(W()))[0][1])
        self.assertEqual(self.lines(lambda: p.features_close(W(), answered=True)), [])

    def test_first_start_flag(self):
        from soe2 import config
        self.assertIsInstance(config.SETTINGS_NEW, bool)


class SetupCounts(unittest.TestCase):
    """3.3.2 owner: Setup says everything is on, and a line above each list counts the ticks as they change."""

    def test_count_words(self):
        from soe2.features_page import setup_count_text
        self.assertEqual(setup_count_text(9, 9, "features"), "✓ 9 of 9 features on")
        self.assertEqual(setup_count_text(5, 9, "features"), "✓ 5 of 9 features on")
        self.assertEqual(setup_count_text(0, 9, "features"), "✖ 0 of 9 features on")
        self.assertEqual(setup_count_text(13, 13, "helpers"), "✓ 13 of 13 helpers on")

    def _setup(self):
        import tkinter as tk
        from soe2.features_page import FeaturesPage
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        root.withdraw()

        class App(FeaturesPage):
            HELPER_GROUPS = [("In maps", ["breach", "ritual"]), ("Misc", ["music"])]
            from soe2.tracker_page import TrackerPage as _TP
            _ov_rows = _TP._ov_rows                # Setup lists pages on the shared switch rows
            HELPER_NAMES = {"breach": "Breach", "ritual": "Ritual", "music": "Music"}

            def helper_switch_on(self, k):
                return True

            def merged_layout(self):
                return "panel"

            def ov_look(self):
                return "bloodsteel"

            def drawer_cfg(self):
                return {}

            def look_key(self):
                return "Ctrl+Shift+R"

            def look_key_text(self):
                return "Ctrl+Shift+R"

            def look_key_others(self, *a, **k):
                return []

            def popup_over_app(self, w):
                pass

            def drawer_key_label(self):                       # (Setup builds every page once to size itself)
                return "F3"

            def league_combo(self, parent, width=24):         # (3.4.0: Setup's first page has the league box)
                from tkinter import ttk
                return ttk.Combobox(parent, values=["Standard"], width=width)
        app = App()
        app.root = root
        with mock.patch("soe2.features.on", lambda k: True), mock.patch("soe2.features.shown", lambda k: True), \
                mock.patch("soe2.features.page_on", lambda k: True), \
                mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            w = app.features_picker(first=True)     # A103: Mod Lab starts off; these tests cover every page on
        return w, root

    def _count_line(self, w):
        import tkinter as tk
        out = []

        def walk(x):
            for c in x.winfo_children():
                if isinstance(c, tk.Label) and " of " in str(c.cget("text")) and str(c.cget("text"))[:1] in "✓✖":
                    out.append(c.cget("text"))
                walk(c)
        walk(w)
        return out

    def test_features_count_follows_the_ticks(self):
        w, root = self._setup()
        vars_ = w.setup_state["feats"]
        n = len(vars_)
        root.update_idletasks()
        self.assertEqual(self._count_line(w), [f"✓ {n} of {n} pages on"])
        keys = list(vars_)
        vars_[keys[0]].set(False)
        vars_[keys[1]].set(False)
        self.assertEqual(self._count_line(w), [f"✓ {n - 2} of {n} pages on"])
        for v in vars_.values():
            v.set(False)
        self.assertEqual(self._count_line(w), [f"✖ 0 of {n} pages on"])

    def test_helpers_count_follows_the_ticks(self):
        w, root = self._setup()
        with mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            w.setup_go(4)
        hv = w.setup_state["helpers"]
        self.assertEqual(self._count_line(w), ["✓ 3 of 3 helpers on"])
        hv["ritual"].set(False)
        self.assertEqual(self._count_line(w), ["✓ 2 of 3 helpers on"])
        w.setup_go(0)                                   # back to step 1 and on again: one line, the same ticks
        with mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            w.setup_go(4)
        self.assertEqual(self._count_line(w), ["✓ 2 of 3 helpers on"])

    def test_titles(self):
        w, root = self._setup()
        texts = []

        def walk(x):
            for c in x.winfo_children():
                if hasattr(c, "cget"):
                    try:
                        texts.append(str(c.cget("text")))
                    except Exception:
                        pass
                walk(c)
        walk(w)
        self.assertIn("Everything is on. Untick what you don't need.", texts)
        self.assertIn("An unticked page leaves the menu. The Overlay is next.", texts)


class SetupTitleOnlyWhenAllOn(SetupCounts):
    """3.3.2 owner: "Everything is on" only while every box on the page is ticked; else "Untick what you don't need."."""

    def _title(self, w):
        import tkinter as tk
        out = []

        def walk(x):
            for c in x.winfo_children():
                if isinstance(c, tk.Label) and "Untick what you don't need." in str(c.cget("text")) \
                        and str(c.cget("text")).endswith("need."):
                    out.append(c.cget("text"))
                walk(c)
        walk(w)
        return out

    def test_words(self):
        from soe2.features_page import setup_title
        self.assertEqual(setup_title(9, 9), "Everything is on. Untick what you don't need.")
        self.assertEqual(setup_title(8, 9), "Untick what you don't need.")
        self.assertEqual(setup_title(0, 9), "Untick what you don't need.")

    def test_features_page(self):
        w, root = self._setup()
        self.assertEqual(self._title(w), ["Everything is on. Untick what you don't need."])
        next(iter(w.setup_state["feats"].values())).set(False)
        self.assertEqual(self._title(w), ["Untick what you don't need."])

    def test_helpers_page_all_on_and_some_off(self):
        w, root = self._setup()
        with mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            w.setup_go(4)
        self.assertEqual(self._title(w), ["Everything is on. Untick what you don't need."])
        w.setup_state["helpers"]["music"].set(False)
        self.assertEqual(self._title(w), ["Untick what you don't need."])
        w.setup_go(0)                                   # a re-run with a helper already off: no "Everything is on"
        with mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            w.setup_go(4)
        self.assertEqual(self._title(w), ["Untick what you don't need."])


class PriceCheckTiming(unittest.TestCase):
    """3.3.2: one log line per price check from our own key: ms to each step, focus yes or no, limit yes or no."""

    def _tm(self):
        tm = PCP.PcTiming(100.0, 0x44, "g1")
        self.lines = []
        self._p = mock.patch.object(PCP.buglog, "record", lambda kind, where, detail="", exc=None:
                                    self.lines.append((kind, where, detail)))
        self._p.start()
        self.addCleanup(self._p.stop)
        return tm

    def test_line_when_shown_and_up(self):
        tm = self._tm()
        tm.mark("read", 100.062)
        tm.mark("item", 100.41)
        tm.focus = True
        self.assertIsNone(tm.mark("shown", 101.03))            # not yet: the key is still down
        line = tm.mark("up", 101.45)
        self.assertEqual(line, "read +62 ms · item +410 ms · shown +1030 ms · key up +1450 ms · "
                               "game kept focus: yes · limit: no")
        self.assertEqual(self.lines, [("debug", "price check timing", line)])
        self.assertIsNone(tm.mark("up", 102))                  # one line only

    def test_forced_after_the_wait_says_not_seen(self):
        tm = self._tm()
        tm.mark("read", 100.05)
        tm.limit, tm.focus = True, False
        tm.mark("shown", 101.5)
        line = tm.finish(force=True)
        self.assertIn("key up not seen", line)
        self.assertIn("item not seen", line)
        self.assertTrue(line.endswith("game kept focus: no · limit: yes"))

    def test_no_titles_or_key_names(self):
        tm = self._tm()
        for k, t in (("read", 100.1), ("item", 100.2), ("shown", 100.3), ("up", 100.4)):
            tm.mark(k, t)
        text = self.lines[0][2]
        for bad in ("Path of Exile", "Ctrl", "D ", "0x44", "68"):
            self.assertNotIn(bad, text)

    def test_only_our_key_release_counts(self):
        from soe2.utilities_page import UtilitiesPage
        page = UtilitiesPage.__new__(UtilitiesPage)
        page.pc_timing = tm = self._tm()
        page.pc_key_held = 0x44
        with mock.patch("soe2.screenread.release"), mock.patch("soe2.clipread.release"):
            page.on_any_key_up(0x57)                       # W: not ours
            self.assertNotIn("up", tm.at)
            page.on_any_key_up(0x44)
        self.assertIn("up", tm.at)

    def test_show_marks_shown_with_focus(self):
        page = PCP.PriceCheckPage.__new__(PCP.PriceCheckPage)
        page.pc_timing = tm = self._tm()
        page.pc_key_held = None
        page.app_show = lambda *a, **k: None
        with mock.patch("soe2.overlay.game_active", lambda title=None: True):
            page.pc_show_when_released()
        self.assertIn("shown", tm.at)
        self.assertIs(tm.focus, True)
