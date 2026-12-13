"""3.4.8 owner: the Temple Helper is off and can't be switched on: Overlay › Helpers' switch is grayed with a short
tip, Quick settings' chip does nothing, Setup's box is grayed, Turn all on and the Dashboard leave it off, and nothing
of it runs over the game. Its saved switch is kept, so it comes back as it was once temple.TEMPLE_LOCKED is False.

    DISPLAY=:88 python3.12 -m unittest tests.test_temple_locked_348"""
import os
import sys
import tempfile
import tkinter as tk
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-tlock-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()

from soe2 import features as FEAT                       # noqa: E402
from soe2 import temple as TM                           # noqa: E402
from soe2 import temple_page as TP                      # noqa: E402
from soe2.config import SETTINGS                        # noqa: E402


class Rules(unittest.TestCase):
    def test_locked_with_the_tip(self):
        self.assertTrue(TM.TEMPLE_LOCKED)
        self.assertEqual(TM.OFF_TIP, "Temple Helper is off for now.")

    def test_never_on(self):
        TM.cfg()["on"] = True                           # (saved on from before: kept, but nothing runs)
        page = TP.TemplePage.__new__(TP.TemplePage)
        self.assertFalse(page.temple_on())
        self.assertFalse(FEAT.helper_on("temple"))

    def test_quick_settings_locked(self):
        from soe2.ovquick import quick_locked
        self.assertTrue(quick_locked("temple"))
        self.assertFalse(quick_locked("breach"))

    def test_dashboard_asks_nothing(self):
        from soe2 import dashboard_page as D
        self.assertTrue(D._temple_locked())


class RealApp(unittest.TestCase):
    """The real app: Overlay › Helpers' Temple switch grayed; switching it on, by any route, leaves it off."""

    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.root.geometry("1500x1000+0+0")
        box = tk.Frame(cls.root)
        box.pack(fill="both", expand=True)
        cls.app.build_alerts_panel(box).pack(fill="both", expand=True)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except tk.TclError:
            pass

    def test_switch_grayed(self):
        sw = self.app.al_rows["temple"]["switch"]
        self.assertTrue(sw.instate(["disabled"]))
        self.assertFalse(self.app.al_rows["temple"]["on"].get())

    def test_every_route_leaves_it_off(self):
        self.app.alerts_toggle("temple", True)
        self.assertFalse(self.app.al_rows["temple"]["on"].get())
        self.app.temple_set(True)
        self.assertFalse(TM.cfg()["on"])
        self.app.helpers_all(True)
        self.assertFalse(self.app.temple_on())
        self.assertEqual(self.app.alert_states().get("temple"), "off")
        self.app.quick_bar_set("temple", True)
        self.assertFalse(self.app.quick_bar_on("temple"))


if __name__ == "__main__":
    unittest.main()
