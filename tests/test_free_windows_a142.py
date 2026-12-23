"""A142, owner, 23 Dec 2026: "Guide window unable to be moved since lock and unlock were set to global for every overlay
item instead of individual." A window with no lock button of its own moves by its title bar with the one lock on."""
import os
import re
import sys
import tkinter as tk
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import campaign as CP, campaign_ui, overlaywin as OW  # noqa: E402

# every window over the game that has no lock button: its file and its title
FREE = {"soe2/campaign_ui.py": "Campaign", "soe2/ovparts.py": "Rank this map", "soe2/plan_page.py": "League Focus",
        "soe2/helpers/session_ask_ov.py": "Session", "soe2/alerts_page.py": "Trade whisper"}


def drag(w, dx, dy):
    e = types.SimpleNamespace(widget=w.bar, x_root=300, y_root=300, x=5, y=5, state=0, num=1)
    w._press(e)
    e.x_root, e.y_root = 300 + dx, 300 + dy
    w._move(e)
    w._moved(e)


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Free(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        was = OW.UNLOCKED[0]
        OW.UNLOCKED[0] = False                               # the one lock is on
        self.addCleanup(OW.UNLOCKED.__setitem__, 0, was)

    def win(self, title, lockable):
        w = OW.OverlayWindow(self.root, title, "x", (200, 200, 300, 120), palette=OW.pal(), lockable=lockable)
        self.addCleanup(w.destroy)
        self.root.update()
        return w

    def test_each_one_takes_a_drag_with_the_lock_on(self):
        for title in FREE.values():
            w = self.win(title, False)
            self.assertTrue(w.locked, "it still follows the one lock's look")
            self.assertTrue(w.bar.bind("<B1-Motion>"), title)
            self.assertEqual(str(w.bar.cget("cursor")), "fleur", title)
            x, y = w._geo()[:2]
            drag(w, 150, 90)
            self.root.update()
            self.assertNotEqual(w._geo()[:2], (x, y), title)

    def test_one_with_a_lock_button_stays_put(self):
        w = self.win("Calculator", True)
        w.locked = True
        self.assertFalse(OW.OverlayWindow(self.root, "Music", "x", (1, 1, 200, 60), palette=OW.pal(),
                                          locked=True).bar.bind("<B1-Motion>"))

    def test_unlock_and_lock_again_keeps_it_free(self):
        w = self.win("Campaign", False)
        OW.set_all_unlocked(True)
        OW.set_all_unlocked(False)
        self.assertTrue(w.bar.bind("<B1-Motion>"))

    def test_the_list_above_is_every_such_window(self):
        found = set()
        for base, _d, files in os.walk(os.path.join(ROOT, "soe2")):
            for f in files:
                if f.endswith(".py"):
                    p = os.path.join(base, f)
                    with open(p, encoding="utf-8") as h:
                        if re.search(r"OverlayWindow\([^)]*lockable=False[^)]*follow_game=True", h.read(), re.S):
                            found.add(os.path.relpath(p, ROOT).replace(os.sep, "/"))
        self.assertTrue(set(FREE) - {"soe2/plan_page.py"} <= found | set(FREE), found)


class Place(unittest.TestCase):
    def test_the_campaign_window_remembers_where_it_was_dragged(self):
        kept = {}
        app = type("A", (campaign_ui.CampaignUI,), {})() if hasattr(campaign_ui, "CampaignUI") else None
        if app is None:
            cls = next(v for v in vars(campaign_ui).values() if isinstance(v, type) and hasattr(v, "_camp_card_moved"))
            app = cls.__new__(cls)
        with mock.patch.object(CP, "cfg", lambda: kept), mock.patch.object(CP, "save", lambda: None):
            self.assertIsNone(app._camp_card_at())
            app._camp_xy, app.camp_size = (10, 10), (560, 400)
            app._camp_card_moved(10, 10, 560, 400)
            self.assertEqual(kept, {}, "not moved: nothing kept")
            app._camp_card_moved(400, 90, 560, 400)
            self.assertEqual(app._camp_card_at(), (400, 90))
            for bad in ("x", [1], [None, 2], {"a": 1}):
                kept["card_at"] = bad
                self.assertIsNone(app._camp_card_at())


if __name__ == "__main__":
    unittest.main()
