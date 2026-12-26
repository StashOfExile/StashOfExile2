"""3.4.0 owner: Setup in one window (fixed size, centered, the same place on every page), the league on its first
page (never empty, the trade site's list or a saved or built-in one), the sharing question as its last page with
nothing ticked, and the Overlay on whenever any helper is on.

    python3.12 -m unittest tests.test_setup_340"""
import os
import sys
import tkinter as tk
import unittest
from tkinter import ttk
from unittest import mock

from soe2 import engine as EN
from soe2.config import SETTINGS


class Leagues(unittest.TestCase):
    def test_unreachable_and_nothing_saved_gives_the_built_in_list(self):
        e = EN.Engine.__new__(EN.Engine)
        with mock.patch.object(EN, "call", side_effect=EN.RateLimited("slow down")), \
                mock.patch.object(EN, "load_json", lambda *a, **k: {}), \
                mock.patch.object(EN.os.path, "exists", lambda p: False):
            self.assertEqual(e._load_leagues(), list(EN.BUILTIN_LEAGUES))

    def test_one_try_only(self):
        e = EN.Engine.__new__(EN.Engine)
        calls = []

        def call(*a, **k):
            calls.append(a)
            raise EN.RateLimited("slow down")
        with mock.patch.object(EN, "call", call), mock.patch.object(EN, "load_json", lambda *a, **k: {}), \
                mock.patch.object(EN.os.path, "exists", lambda p: False):
            e._load_leagues()
        self.assertEqual(len(calls), 1, "a 429 stops after one try")

    def test_the_saved_list_comes_first(self):
        e = EN.Engine.__new__(EN.Engine)
        saved = {"result": [{"id": "Fate of the Vaal"}, {"id": "Standard"}]}
        with mock.patch.object(EN, "call", side_effect=RuntimeError("offline")), \
                mock.patch.object(EN, "load_json", lambda *a, **k: saved), \
                mock.patch.object(EN.os.path, "exists", lambda p: False):
            self.assertEqual(e._load_leagues(), ["Fate of the Vaal", "Standard"])


    def _start(self, age):
        """The start-up league list with a saved list this many seconds old -> (leagues, the requests made)."""
        e = EN.Engine.__new__(EN.Engine)
        calls = []
        saved = {"result": [{"id": "Forbidden Rites"}, {"id": "Standard"}]}
        fresh = {"result": [{"id": "Conquerors of Wraeclast"}, {"id": "Standard"}]}

        def call(*a, **k):
            calls.append(a)
            return fresh
        with mock.patch.object(EN, "call", call), mock.patch.object(EN, "load_json", lambda *a, **k: saved), \
                mock.patch.object(EN, "save_json", lambda *a, **k: None), \
                mock.patch.object(EN.os.path, "exists", lambda p: True), \
                mock.patch.object(EN.os.path, "getmtime", lambda p: EN.time.time() - age):
            return e._load_leagues(), calls

    def test_a_saved_list_over_an_hour_old_is_asked_again_at_start(self):
        leagues, calls = self._start(2 * 3600)
        self.assertEqual(len(calls), 1)
        self.assertEqual(leagues, ["Conquerors of Wraeclast", "Standard"])

    def test_a_saved_list_under_an_hour_old_is_kept(self):
        leagues, calls = self._start(30 * 60)
        self.assertEqual(calls, [])
        self.assertEqual(leagues, ["Forbidden Rites", "Standard"])

def make_app(root):
    from soe2.app import App
    from soe2.features_page import FeaturesPage

    class A(FeaturesPage):
        HELPER_GROUPS = [("In maps", ["breach", "ritual"]), ("Misc", ["music"])]
        from soe2.tracker_page import TrackerPage as _TP
        _ov_rows = _TP._ov_rows                # Setup lists pages on the shared switch rows
        HELPER_NAMES = {"breach": "Breach", "ritual": "Ritual", "music": "Music"}
        league_combo = App.league_combo
        _alive, newest_league = staticmethod(App._alive), staticmethod(App.newest_league)
        on_league = lambda self, e=None: self.picked.append(self.league_var.get())     # noqa: E731
        helper_switch_on = lambda self, k: True                                         # noqa: E731
        merged_layout, ov_look = (lambda self: "panel"), (lambda self: "bloodsteel")
        drawer_cfg = lambda self: {}                                                    # noqa: E731
        pcpop_beside = lambda self, on=None: False                                      # noqa: E731
        look_key = look_key_text = lambda self: "Ctrl+Shift+R"                          # noqa: E731
        look_key_others = lambda self, *a, **k: []                                      # noqa: E731
        popup_over_app = lambda self, w: None                                           # noqa: E731
        drawer_key_label = lambda self: "F3"                                            # noqa: E731
    from soe2 import lineicons
    lineicons._CACHE.clear()                         # (icons belong to the last test's window)
    a = A()
    a.root, a.picked = root, []
    a.league_var = tk.StringVar(root, value="")
    return a


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class OneWindow(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("200x100+0+0")
        import gc
        self.addCleanup(gc.collect)
        self.addCleanup(self.root.destroy)
        from soe2 import style
        style.apply_look()
        p = mock.patch.dict(SETTINGS, {"league": "", "usage_ping": False, "usage_stats": False, "share_prices": False,
                                       "error_reports": False})      # (a new install: nothing shared)
        p.start()
        self.addCleanup(p.stop)
        SETTINGS.pop("lb_share", None)
        self.app = make_app(self.root)
        self.app.league_list = []                     # (the trade site didn't answer, nothing saved)
        q = mock.patch("soe2.config.load_json", lambda *a, **k: {})
        q.start()
        self.addCleanup(q.stop)
        with mock.patch("soe2.features.on", lambda k: True), \
                mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "", create=True):
            self.w = self.app.features_picker(first=True)
        self.root.update()

    def place(self):
        self.root.update()
        return self.w.winfo_width(), self.w.winfo_height(), self.w.winfo_x(), self.w.winfo_y()

    def test_the_same_size_and_place_on_every_page_centered(self):
        first = self.place()
        self.assertEqual(first[:2], self.w.setup_state["size"])
        sw, sh = self.w.winfo_screenwidth(), self.w.winfo_screenheight()
        self.assertLessEqual(abs(first[2] - (sw - first[0]) // 2), 12)
        self.assertLessEqual(abs(first[3] - (sh - first[1]) // 2), 40)
        for i in range(7):
            self.w.setup_go(i)
            self.assertEqual(self.place(), first, f"page {i + 1}")

    def test_every_page_fits_without_a_scroll_bar(self):
        """Owner: most people won't scroll - the window is as tall as its tallest page."""
        st = self.w.setup_state
        self.assertFalse(st["scroll"])
        self.assertEqual(st["size"][1], max(st["heights"]))
        for i in range(7):
            self.w.setup_go(i)
            self.root.update()
            inner = self.w.winfo_children()[0]
            self.assertLessEqual(inner.winfo_reqheight(), self.w.winfo_height(), f"page {i + 1}")
            foot = self.w.setup_next
            self.assertTrue(foot.winfo_ismapped(), f"page {i + 1}: Next / Done stays in view")
            self.assertLessEqual(foot.winfo_rooty() + foot.winfo_height(), self.w.winfo_rooty() + self.w.winfo_height() + 1)

    def test_back_is_left_of_next_and_the_orange_button_in_the_corner(self):
        for i in range(1, 7):
            self.w.setup_go(i)
            self.root.update()
            nxt, back = self.w.setup_next, self.w.setup_back
            self.assertTrue(back.winfo_ismapped(), f"page {i + 1}")
            self.assertLess(back.winfo_rootx(), nxt.winfo_rootx(), f"page {i + 1}: Back | {nxt.cget('text')}")
            right = max(c.winfo_rootx() + c.winfo_width() for c in nxt.master.winfo_children() if c.winfo_ismapped())
            self.assertEqual(nxt.winfo_rootx() + nxt.winfo_width(), right, f"page {i + 1}")

    def test_the_league_is_on_the_first_page_never_empty(self):
        cb = self.w.setup_league
        self.assertIsInstance(cb, ttk.Combobox)
        self.assertEqual(list(cb.cget("values")), ["Standard", "Hardcore"], "built-in list: never empty")
        self.assertTrue(cb.get(), "a league is picked")
        cb.set("Hardcore")
        cb.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertEqual(self.app.picked, ["Hardcore"])
        self.assertTrue(self.w.winfo_exists(), "picking doesn't close Setup")

    def test_the_last_page_is_sharing_with_nothing_ticked(self):
        """A new install: nothing ticked. A115: one Share info switch, today's 5 rows folded under it."""
        self.w.setup_go(7)
        self.root.update()
        boxes = []

        def walk(x):
            for c in x.winfo_children():
                if isinstance(c, ttk.Checkbutton):
                    boxes.append(c)
                walk(c)
        walk(self.w)
        self.assertEqual([str(b.cget("text")) for b in boxes],
                         ["Automatic updates", "Share info", "Count me as a user", "Usage Statistics", "Community data sharing", "Leaderboard times",
                          "Help improve Stash of Exile"])
        self.assertEqual({k: v.get() for k, v in self.w.setup_state["share"].items()},
                         {"usage": False, "stats": False, "share": False, "lb": False, "errors": False},
                         "nothing ticked")
        self.assertEqual(str(self.w.setup_next.cget("text")), "Done")

    def test_done_applies_only_what_was_ticked(self):
        got = {}
        self.app.setup_share_apply = lambda picks: got.update(picks)
        self.app.features_apply = lambda: None
        self.app.alerts_toggle = lambda k, v: None
        self.app.ov_enabled, self.app.ov_enable = (lambda: True), (lambda on: None)
        self.app.drawer_setup_pick = lambda shape: None
        self.app.setup_then_ask = lambda: None
        self.app._say = lambda *a, **k: None
        self.w.setup_state["share"]["usage"].set(True)
        with mock.patch("soe2.features_page.save_json", lambda *a: True):
            self.w.setup_done()
        self.assertEqual(got, {"usage": True, "stats": False, "share": False, "lb": False, "errors": False, "name": ""})

    def test_the_name_box_shows_only_while_sharing_is_ticked(self):
        from soe2 import board as BRD
        with mock.patch.object(BRD, "configured", lambda: True), mock.patch.object(BRD, "signed_in", lambda: None):
            self.w.setup_go(7)
            self.root.update()
            box = self.w.setup_name_box
            self.assertFalse(box.winfo_manager(), "hidden while sharing is off")
            self.w.setup_state["share"]["share"].set(True)
            self.root.update()
            self.assertTrue(box.winfo_manager(), "shown once sharing is ticked")
            texts = [str(c.cget("text")) for c in box.winfo_children() if c.winfo_class() == "Label"]
            self.assertTrue(any(t.startswith("Choose a name that is not") for t in texts), "the tip shows without hovering")


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class ShortScreen(unittest.TestCase):
    """A small screen (1366 x 768 at 125 %: 1093 x 576 px of work area to Tk): the compact layout, no scroll bar."""

    def test_the_compact_layout_fits_a_short_screen(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        root.tk.call("tk", "scaling", 96 / 72)              # (Windows at 100 %: the app's windows are DPI-unaware)
        from soe2 import style
        style.apply_look()
        app = make_app(root)
        app.league_list = []
        with mock.patch.dict(SETTINGS, {"league": ""}), mock.patch("soe2.config.load_json", lambda *a, **k: {}), \
                mock.patch.object(style, "monitor_rect", lambda r, x, y, full=False: (0, 0, 1093, 576)), \
                mock.patch("soe2.features.on", lambda k: True), \
                mock.patch("soe2.alerts_page.helper_blurb", lambda k, key: "Shows what this helper does, in one line.",
                           create=True):
            w = app.features_picker(first=True)
            root.update()
            st = w.setup_state
            from soe2.features_page import SETUP_EDGE
            self.assertLessEqual(w.winfo_height(), 576 - SETUP_EDGE)
            self.assertLessEqual(w.winfo_width(), 1093)
            if st["compact"]:
                self.assertFalse(st["scroll"], st["heights"])
            self.assertLessEqual(max(st["heights"]), 576 - SETUP_EDGE)


class OverlayDefault(unittest.TestCase):
    def test_a_new_install_with_helpers_on_starts_with_the_overlay_on(self):
        from soe2.merged_page import MergedOverlay

        class A(MergedOverlay):
            HELPER_GROUPS = [("In maps", ["breach"])]
            _fresh_install = True
            cfg = {}
            tracker_cfg = lambda self: self.cfg                                          # noqa: E731
            helper_switch_on = lambda self, k: True                                       # noqa: E731
        with mock.patch("soe2.features.on", lambda k: True):
            self.assertTrue(A().ov_enabled())

    def test_a_new_install_with_every_helper_off_starts_off(self):
        from soe2.merged_page import MergedOverlay

        class A(MergedOverlay):
            HELPER_GROUPS = [("In maps", ["breach"])]
            _fresh_install = True
            cfg = {}
            tracker_cfg = lambda self: self.cfg                                          # noqa: E731
            helper_switch_on = lambda self, k: False                                      # noqa: E731
        with mock.patch("soe2.features.on", lambda k: True):
            self.assertFalse(A().ov_enabled())


if __name__ == "__main__":
    unittest.main()
