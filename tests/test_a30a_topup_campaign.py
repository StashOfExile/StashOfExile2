"""Top Up Reminders' "Remind me when I'm" and the Campaign Helper's act picker are the one dropdown; the act picker
keeps the overlay Style."""
import inspect
import os
import re
import tempfile
import tkinter as tk
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-topup-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME

from soe2 import campaign_ui, topup as TU  # noqa: E402  the test home is set first
from soe2.config import SETTINGS  # noqa: E402  the test home is set first


def boxes(w):
    out = []
    for c in w.winfo_children():
        if c.winfo_class() == "TCombobox":
            out.append(c)
        out += boxes(c)
    return out


class TopUp(unittest.TestCase):
    def test_below_picks(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        root.withdraw()
        from soe2 import style as S, themes as TH
        S.apply_look(TH.DEFAULT, root)
        from soe2.app import App
        SETTINGS["topup"] = {"on": True, "items": [], "below": 0.3}
        a = App.__new__(App)
        a.root, a.status_text, a.status_until = root, "", 0
        a.look_key_text = lambda: "Ctrl+Shift+R"
        a.tu_last = None
        w = a.topup_items()
        self.addCleanup(w.destroy)
        root.update()
        cb = next(b for b in boxes(w) if str(b.cget("textvariable")) == str(a.tu_below_var))
        self.assertEqual((str(cb.cget("state")), int(cb.cget("width"))), ("readonly", 10))
        cb.set(TU.below_text(TU.BELOW_STEPS[-1]))
        cb.event_generate("<<ComboboxSelected>>")
        root.update()
        self.assertEqual(TU.cfg()["below"], TU.BELOW_STEPS[-1])


class Campaign(unittest.TestCase):
    def test_act_picker_keeps_the_overlay_style(self):
        src = inspect.getsource(campaign_ui)
        self.assertNotIn("ttk.Combobox(", src)
        self.assertIsNotNone(re.search(r"self\.ov_combo\(dropdown\(top, self\.camp_act_var, names, width=12,", src))


if __name__ == "__main__":
    unittest.main()
