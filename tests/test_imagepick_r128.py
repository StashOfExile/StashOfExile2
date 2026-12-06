"""r128 owner: Top Up Reminders' item list could not be picked from in the Drawer: the list opened behind the
dialog, which the Drawer makes topmost. The list is one of the app's pop-ups, so it goes on top with it.

    python3.12 -m unittest tests.test_imagepick_r128"""
import os
import sys
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import drawer_page as DP  # noqa: E402
from soe2.imagepick import ImagePick  # noqa: E402


class ListOnTop(unittest.TestCase):
    def test_the_list_counts_as_an_app_popup(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        dlg = tk.Toplevel(root)
        pick = ImagePick(dlg, ["Chaos Orb", "Divine Orb"], lambda n: None)
        pick.pack()
        root.update()
        pick.open(everything=True)
        root.update()
        self.assertIsNotNone(pick.pop)
        self.assertTrue(getattr(pick.pop, "_app_popup", False))
        page = DP.DrawerHost.__new__(DP.DrawerHost)
        page.root = root
        self.assertTrue(DP.DrawerHost._drawer_ours(page, pick.pop), "the Drawer puts it on top with the dialog")


if __name__ == "__main__":
    unittest.main()
