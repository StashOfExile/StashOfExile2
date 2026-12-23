"""A30: League Plan's boxes are the one dropdown, typeable as before, with the widths they had.

    DISPLAY=:93 python3.12 -m unittest tests.test_a30c_plan"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-a30c-plan-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tkinter as tk  # noqa: E402
from soe2 import focus as F  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402


def boxes(w):
    for c in w.winfo_children():
        if c.winfo_class() == "TCombobox":
            yield c
        yield from boxes(c)


class Boxes(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(self.root.destroy)
        old = SETTINGS.get("focus")
        SETTINGS["focus"] = {}
        self.addCleanup(lambda: SETTINGS.__setitem__("focus", old) if old is not None else SETTINGS.pop("focus", None))
        p = mock.patch.object(F, "save", lambda: None)
        p.start()
        self.addCleanup(p.stop)
        from soe2.plan_page import GamePlanPage

        class Host(GamePlanPage):
            pass
        h = self.h = Host()
        h.root = self.root
        h.gp_overlay = mock.Mock()
        h.focus_test = h.focus_history = lambda: None
        h.shell = mock.Mock()
        h.build_game_plan(self.root).pack()

    def one(self, width):
        cb = list(boxes(self.h.gp_form))
        self.assertEqual(len(cb), 1)
        cb = cb[0]
        self.assertTrue(getattr(cb, "_typeahead", False))
        self.assertEqual(str(cb.cget("state")), "readonly")
        self.assertEqual(int(cb.cget("width")), width)
        return cb

    def test_goal_boxes(self):
        h = self.h
        h.gp_add_open()
        h.gp_kind_pick("act")
        self.assertEqual(self.one(24).cget("values")[0], h.WHOLE)
        h.gp_kind_pick("maps")
        self.one(24)
        with mock.patch.object(h, "gp_boss_names", return_value={"Arbiter": "a1", "Xesht": "x1"}):
            h.gp_kind_pick("boss")
        self.assertEqual(list(self.one(38).cget("values")), ["Arbiter", "Xesht"])
        with mock.patch.object(h, "gp_strat_names", return_value={"Breach": "b1"}):
            h.gp_kind_pick("farm")
        self.one(38)

    def test_stockpile_and_quiet_hours(self):
        h = self.h
        f = tk.Frame(self.root)
        h._gp_stock(f)
        self.assertTrue(getattr(h.gp_s_catbox, "_typeahead", False))
        self.assertEqual(int(h.gp_s_catbox.cget("width")), 14)
        h.gp_s_pick.set("Divine Orb")
        h.gp_s_catbox.event_generate("<<ComboboxSelected>>")
        self.assertEqual(h.gp_s_pick.get(), "", "a new category empties the item")
        unit = next(c for c in boxes(f) if str(c.cget("textvariable")) == str(h.gp_s_unit))
        self.assertEqual(int(unit.cget("width")), 6)
        g = tk.Frame(self.root)
        h._gp_pokes(g)
        quiet = [c for c in boxes(g) if str(c.cget("textvariable")) in (str(h.gp_quiet[0]), str(h.gp_quiet[1]))]
        self.assertEqual(len(quiet), 2)
        self.assertIs(h.gp_quiet_to, quiet[1])
        for c in quiet:
            self.assertTrue(getattr(c, "_typeahead", False))
            self.assertEqual(int(c.cget("width")), 6)

    def test_quiet_hours_off_hides_its_hours(self):
        """A146: a switch that is off doesn't leave its own fields on screen."""
        h = self.h
        h._gp_pokes(tk.Frame(self.root))
        on = h.gp_poke_vars["quiet_on"]
        for want in (False, True, False):
            on.set(want)
            self.assertEqual(bool(h.gp_quiet_hours.winfo_manager()), want)


if __name__ == "__main__":
    unittest.main()
