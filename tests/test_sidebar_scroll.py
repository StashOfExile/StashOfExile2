"""The full sidebar in a short window (owner, 8 Dec 2026): its rows scroll with the wheel and Settings stays in reach.

    DISPLAY=:99 python3.12 -m unittest tests.test_sidebar_scroll"""
import os
import sys
import tempfile
import types
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402

from soe2 import sidebar as SB, style as S, themes as TH  # noqa: E402


class Short(unittest.TestCase):
    def build(self, height):
        try:
            root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        self.addCleanup(root.destroy)
        S.apply_look(TH.DEFAULT, root)
        S.setup_style(root)
        keys = [k for _g, ks in SB.GROUPS for k in ks]
        mods = {k: types.SimpleNamespace(key=k, title=k.title(), icon="•", kind="module", parent=None, labs=False,
                                         beta=False) for k in keys + ["settings"]}
        shell = types.SimpleNamespace(active="dashboard", modules=mods,
                                      app=types.SimpleNamespace(drawer_look_on=lambda: False),
                                      listed=lambda m: m.key != "settings", children=lambda k: [],
                                      tab_titles=lambda k: [], tab_current=lambda k: None, tab_home=lambda k: None)
        sb = SB.Sidebar(shell, root)
        sb.update_tag = lambda: ""
        sb.pack(fill="y", expand=True)
        root.geometry("240x%d" % height)
        root.update()
        sb.redraw()
        return root, sb

    def rows(self, sb):
        return {k: (y0, y1) for k, y0, y1 in sb._rows}

    def test_a_tall_window_needs_no_scroll(self):
        _root, sb = self.build(1200)
        self.assertEqual(sb._full_more, 0)
        self.assertIn("library", self.rows(sb))

    def test_a_short_window_scrolls_and_keeps_settings(self):
        _root, sb = self.build(420)
        h = sb.winfo_height()
        self.assertGreater(sb._full_more, 0)
        rows = self.rows(sb)
        self.assertIn("settings", rows)
        self.assertLessEqual(rows["settings"][1], h, "Settings stays inside the window")
        self.assertNotIn("library", rows, "the last page is out of view before scrolling")
        for _ in range(40):
            sb.rail_wheel(types.SimpleNamespace(delta=-120, num=0))
        rows = self.rows(sb)
        self.assertEqual(sb._full_top, sb._full_more, "it stops at the end")
        self.assertIn("library", rows)
        self.assertLess(rows["library"][1], rows["settings"][0], "the last page ends above Settings")
        for _ in range(40):
            sb.rail_wheel(types.SimpleNamespace(delta=120, num=0))
        self.assertEqual(sb._full_top, 0)
        self.assertIn("dashboard", self.rows(sb))


if __name__ == "__main__":
    unittest.main()
