"""3.4.6 owner, 8 Dec: ten themes are gone; a saved one moves to the default; a wait window covers a theme swap. A30: two new packs make sixteen."""
import os
import unittest

from soe2 import migrations as M
from soe2 import themes as T

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Gone(unittest.TestCase):
    def test_the_ten_are_gone_and_sixteen_ship(self):
        packs = T.load_packs([os.path.join(ROOT, "themes")])
        self.assertEqual(sorted(set(packs) & set(M.THEMES_GONE_346)), [])
        self.assertEqual(len(packs), 16)
        self.assertIn(T.DEFAULT, packs)

    def test_no_theme_leans_on_a_removed_one(self):
        for tid, t in T.load_packs([os.path.join(ROOT, "themes")]).items():
            self.assertNotIn(t.data.get("extends"), M.THEMES_GONE_346, tid)

    def test_a_saved_removed_theme_moves_to_the_default_once(self):
        for tid in M.THEMES_GONE_346:
            S = {"theme": tid}
            M._themes_removed_346(S)
            self.assertEqual(S["theme"], T.DEFAULT, tid)
        S = {"theme": "gruvbox"}
        M._themes_removed_346(S)
        self.assertEqual(S["theme"], "gruvbox", "a kept theme stays")
        self.assertIn("themes_removed_346", [s[0] for s in M.STEPS])


class WaitWindow(unittest.TestCase):
    def test_shown_during_the_swap_and_gone_after(self):
        import tkinter as tk
        from soe2 import settings_page as SP
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        seen = []

        class Host(SP.SettingsPage):
            def __init__(self):
                self.root = root

            def dlg_parent(self):
                return root

            def relook(self):
                w = self._theme_wait
                seen.append((w is not None and bool(w.winfo_ismapped()), root.grab_current() is w))

            def _paint_look_cards(self):
                pass

            def _theme_cursor(self, cur):
                pass
        h = Host()
        h.THEME_REST = 1
        h.pick_theme(T.DEFAULT, wait=True)
        for _ in range(60):
            root.update()
            root.after(10)
            if seen and getattr(h, "_theme_wait", 1) is None and not h._theme_busy:
                break
        self.assertEqual(seen, [(True, True)], "the window is up and holds every click while the theme is applied")
        self.assertIsNone(h._theme_wait)
        self.assertIsNone(h._theme_dim, "the dimmed cover goes with it")
        self.assertEqual(root.grab_current(), None)
        labels = SP.SettingsPage.THEME_WAIT_TEXT
        self.assertEqual(labels, "Please wait while the theme is applied.")


class WaitOverSetup(unittest.TestCase):
    def test_no_dark_box_over_setup(self):
        """r236 owner: "a transparent giant black box surrounding it"."""
        import tkinter as tk
        from soe2 import settings_page as SP
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        h = SP.SettingsPage.__new__(SP.SettingsPage)
        h.root, h.dlg_parent = root, lambda: root
        root.update()
        h._theme_wait_show()
        self.assertIsNotNone(h._theme_dim, "Settings keeps the app dimmed")
        h._theme_wait_hide()
        h.feat_win = tk.Toplevel(root)
        h.feat_win.geometry("400x300+500+300")
        root.update()
        h._theme_wait_show()
        self.assertIsNone(h._theme_dim)
        w = h._theme_wait
        x = w.winfo_rootx() + w.winfo_width() // 2
        self.assertTrue(500 <= x <= 900, "the wait box sits on Setup")
        h._theme_wait_hide()


if __name__ == "__main__":
    unittest.main()
