"""A146, owner 23 Dec 2026: "It has an end" was off and its day and time stayed. A switch's own fields go while it is
off and come back in the same place.

    DISPLAY=:88 python3.12 -m unittest tests.test_switch_fields"""
import os
import re
import sys
import tkinter as tk
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2.style import shown_while  # noqa: E402


class ShownWhile(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        self.addCleanup(self.root.destroy)

    def test_fields_go_and_come_back_in_place(self):
        on = tk.BooleanVar(self.root, value=False)
        w = [tk.Label(self.root, text=t) for t in ("switch", "one", "two", "after")]
        for i, x in enumerate(w):
            x.pack(anchor="w", pady=i)
        shown_while(on, w[1], w[2])
        self.assertEqual(self.root.pack_slaves(), [w[0], w[3]], "off from the start")
        on.set(True)
        self.assertEqual(self.root.pack_slaves(), w)
        self.assertEqual((w[1].pack_info()["pady"], w[2].pack_info()["pady"]), (1, 2))
        on.set(True)
        self.assertEqual(self.root.pack_slaves(), w, "on twice changes nothing")
        on.set(False)
        self.assertEqual(self.root.pack_slaves(), [w[0], w[3]])
        w[3].destroy()
        on.set(True)
        self.assertEqual(self.root.pack_slaves(), w[:3], "the one after it is gone: the end")

    def test_a_closed_window_is_no_error(self):
        on = tk.BooleanVar(self.root, value=True)
        f = tk.Frame(self.root)
        f.pack()
        x = tk.Label(f, text="x")
        x.pack()
        shown_while(on, x)
        f.destroy()
        on.set(False)

    def test_every_switch_with_fields_of_its_own_uses_it(self):
        for page, switch in (("calendar_page", "has_end, ends"), ("plan_page", "v, qf"),
                             ("settings_page", "self.mark_var, mf"), ("utilities_page", "self.chat_on, more")):
            text = open(os.path.join(ROOT, "soe2", page + ".py"), encoding="utf-8").read()
            self.assertTrue(re.search(r"^\s+shown_while\(" + re.escape(switch) + r"\)", text, re.M), page)


if __name__ == "__main__":
    unittest.main()
