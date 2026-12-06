"""3.4.1 owner: the first time the stash passes 1,000, 5,000 and 10,000 div, a one-time STONKS!!! card. Click or Esc
closes it; it never comes back for that milestone; no sound.

    python3.12 -m unittest tests.test_stonks_341"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402

from soe2 import stonks  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402


class Due(unittest.TestCase):
    def setUp(self):
        SETTINGS.pop(stonks.KEY, None)

    def test_each_milestone_once(self):
        self.assertIsNone(stonks.due(999))
        self.assertEqual(stonks.due(1000), 1000)
        stonks.mark(1000)
        self.assertIsNone(stonks.due(4000), "1,000 never comes back")
        self.assertEqual(stonks.due(5200), 5000)

    def test_several_at_once_shows_the_highest_and_marks_all(self):
        self.assertEqual(stonks.due(12000), 10000)
        stonks.mark(12000)
        self.assertEqual(SETTINGS[stonks.KEY], [1000, 5000, 10000])
        self.assertIsNone(stonks.due(50000))

    def test_no_sound(self):
        src = open(stonks.__file__, encoding="utf-8").read()
        for word in ("bell(", "winsound", "PlaySound", "playsound"):
            self.assertNotIn(word, src)


class Card(unittest.TestCase):
    def test_click_and_esc_close_it(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        root.withdraw()
        try:
            for ev in ("<Button-1>", "<Escape>"):
                w = stonks.show(root, 5000)
                root.update()
                self.assertTrue(w.winfo_exists())
                w.event_generate(ev) if ev == "<Escape>" else w.winfo_children()[0].event_generate(ev, x=5, y=5)
                root.update()
                self.assertFalse(w.winfo_exists(), ev)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
