"""d11 (owner, 2026-11-30): Leave and delete my data - one dialog that says what happens, the "Also delete everything
I posted" box not ticked, shown with or without a community account."""
import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("HOME", tempfile.mkdtemp(prefix="soe2-d11l-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import tkinter as tk

from soe2 import board as B
from soe2 import communitymods as CM
from soe2 import moneymakers_page as MP


class Host(MP.MoneyMakersPage if hasattr(MP, "MoneyMakersPage") else object):
    pass


class Words(unittest.TestCase):
    def test_lines_with_an_account(self):
        lines = MP.leave_lines(True)
        self.assertEqual(lines[0], "Deleted: your name, leaderboard times, Count me ID and the error reports only "
                                   "your install sent.")
        self.assertEqual(lines[1], "Stay as 'Former member': your strats and suggestions.")
        self.assertEqual(lines[2], "Stay without your name: your votes and reviews on strats.")   # n20261201f owner
        self.assertEqual(lines[3], "Stay, without your install ID: Mod Book ratings, map ranks, campaign "
                                   "zones and unrecognized mod lines.")
        self.assertEqual(lines[-1], "This can't be undone.")
        self.assertFalse(any("vote" in x.lower() for x in lines[3:]), "Mod Book ratings and ranks, never votes")

    def test_lines_without_an_account(self):
        lines = MP.leave_lines(False)
        self.assertFalse(any("Former member" in x or "leaderboard" in x for x in lines))
        self.assertEqual(lines[0], "Deleted: your Count me ID and the error reports only your install sent.")
        self.assertEqual(lines[-1], "This can't be undone.")

    def test_done_messages(self):
        self.assertIn("Your strats stay as 'Former member'.", MP.leave_done(True, False))
        self.assertEqual(MP.leave_done(True, True), "Done. Deleted: your name, times, Count me ID, error reports "
                         "and everything you posted. What you shared no longer carries your install ID.")
        self.assertEqual(MP.leave_done(False, False), "Done. Deleted: your Count me ID and error reports. What you "
                         "shared no longer carries your install ID.")
        self.assertNotIn("strats", MP.leave_done(False, False))

    def test_box_and_note(self):
        self.assertEqual(MP.LEAVE_ALL_BOX, "Also delete everything I posted: strats and suggestions")
        self.assertEqual(MP.LEAVE_ALL_NOTE, "This also deletes your votes and reviews on strats.")


class Dialog(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        self.said = []
        self.h = types_host(self.root, self.said)

    def tearDown(self):
        self.root.destroy()

    def test_box_not_ticked_and_default_keeps_strats(self):
        calls = []
        with mock.patch.object(B, "signed_in", lambda: {"name": "P1"}), \
                mock.patch.object(B, "delete_me", lambda everything=False: calls.append(("me", everything)) or (True, {})), \
                mock.patch.object(CM, "leave", lambda: calls.append(("install",)) or (True, {})):
            w = self.h.mm_leave()
            _w, everything, go = self.h.leave_dialog
            self.assertFalse(everything.get(), "not ticked")
            go()
        self.assertEqual(calls, [("me", False), ("install",)])
        self.assertIn("Former member", self.said[-1])

    def test_without_an_account_only_the_install_leaves(self):
        calls = []
        with mock.patch.object(B, "signed_in", lambda: None), \
                mock.patch.object(B, "delete_me", lambda everything=False: calls.append("me") or (True, {})), \
                mock.patch.object(CM, "leave", lambda: calls.append("install") or (True, {})):
            self.h.mm_leave()
            self.h.leave_dialog[2]()
        self.assertEqual(calls, ["install"])


def types_host(root, said):
    h = MP.MoneyMakersPage.__new__(MP.MoneyMakersPage) if hasattr(MP, "MoneyMakersPage") else None
    if h is None:
        cls = next(v for v in vars(MP).values() if isinstance(v, type) and hasattr(v, "mm_leave"))
        h = cls.__new__(cls)
    h.root = root
    h._say = lambda text, secs=0: said.append(text)
    h.mm_account_paint = lambda: None
    return h


if __name__ == "__main__":
    unittest.main()
