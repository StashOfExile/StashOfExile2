"""3.4.6 owner, 6 Dec: every dropdown is typeable, with no call needed where the dropdown is made."""
import tkinter as tk
import unittest
from tkinter import ttk

from soe2.ui import typeahead


class Everywhere(unittest.TestCase):
    def test_a_plain_combobox_is_typeable_once_shown(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        typeahead.everywhere(root)
        cb = ttk.Combobox(root, values=["Gold", "Greater Chaos Orb", "Divine Orb"], state="readonly")
        cb.pack()
        root.update()
        self.assertTrue(getattr(cb, "_typeahead", False), "bound when it first shows")
        top = tk.Toplevel(root)
        cb2 = ttk.Combobox(top, values=["a", "b"])
        cb2.pack()
        root.update()
        self.assertTrue(getattr(cb2, "_typeahead", False), "a dropdown in another window too")
        self.assertFalse(int(root.tk.call("winfo", "exists", f"{cb}.popdown")), "nothing made before it opens")
        cb.event_generate("<ButtonPress-1>", x=cb.winfo_width() - 6, y=4)
        root.update()
        pop = f"{cb}.popdown"
        self.assertTrue(int(root.tk.call("winfo", "ismapped", pop)), "a click opens it")
        self.assertIn("break", root.tk.call("bind", f"{pop}.f.l", "<KeyPress>"))


if __name__ == "__main__":
    unittest.main()
