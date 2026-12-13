"""3.4.0 owner: Vaal Lens is the Temple helper. The Temple switch is its only switch (no Vaal Lens chip), and the
Helpers screen shows no crystal or run count (Vaal Lens over the game still does).
Later in 3.4.0 the owner locked Vaal Lens off (tests/test_vaal_lens_locked.py): its switch is back, grayed; the card
and the medallion read follow it, not the Temple switch."""
import os
import sys
import tempfile
import tkinter as tk
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-temple-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()                                            # the whole app starts here: as on a PC with no internet

from soe2 import migrations as MG                       # noqa: E402
from soe2 import temple as TM                           # noqa: E402
from soe2 import temple_page as TP                      # noqa: E402
from soe2.hover_page import HoverPage                   # noqa: E402


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)


def texts(w):
    out = []
    for x in walk(w):
        try:
            out.append(str(x.cget("text")))
        except tk.TclError:
            pass
    return out


class OneSwitch(unittest.TestCase):
    def test_no_vaal_lens_setting(self):
        self.assertNotIn("notepad", TM.DEFAULTS)
        for gone in ("temple_pad_on", "temple_pad_set"):
            self.assertFalse(hasattr(TP.TemplePage, gone), f"{gone} is gone (removed)")

    def test_medallion_read_follows_vaal_lens(self):
        for on in (True, False):
            class App(HoverPage):
                tm_in_temple = True

                def vaal_lens_on(self, _on=on):
                    return _on
            self.assertEqual(App().hover_medals(), on, "the medallion read follows Vaal Lens")

    def test_temple_area_shows_the_card_when_vaal_lens_is_on(self):
        for on in (True, False):
            seen = []

            class App(TP.TemplePage):
                tm_area = "IncursionHubEndgame"
                _tm_con_job = "job"

                def vaal_lens_on(self, _on=on):
                    return _on

                def overlay_capture_sync(self):
                    pass

                def temple_pad_show(self):
                    seen.append("show")

                def temple_pad_close(self):
                    seen.append("close")
            App().temple_area("IncursionHubEndgame")
            self.assertEqual(seen, ["show"] if on else [], f"Vaal Lens {'on' if on else 'off'}")

    def test_old_switch_off_is_dropped_and_temple_kept(self):
        S = {"temple": {"on": True, "notepad": False, "notes": "x"}}      # (old setting: removed)
        MG._vaal_lens_follows_temple_340(S)
        self.assertEqual(S["temple"], {"on": True, "notes": "x"}, "notepad removed; Temple on keeps Vaal Lens on")
        MG._vaal_lens_follows_temple_340({})                 # (no temple settings: nothing to do)
        self.assertIn("vaal_lens_follows_temple_340", [s[0] for s in MG.STEPS])


class HelpersRow(unittest.TestCase):
    """The real app's Overlay › Helpers Temple row."""

    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App
        cls.app = App(cls.root)
        cls.root.geometry("1500x1000+0+0")
        cls.box = tk.Frame(cls.root)
        cls.box.pack(fill="both", expand=True)
        cls.panel = cls.app.build_alerts_panel(cls.box)
        cls.panel.pack(fill="both", expand=True)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except tk.TclError:
            pass

    def test_temple_switch_and_the_locked_vaal_lens(self):
        chips = self.app.al_rows["temple"]["chips"]
        self.assertEqual([c.locked for c in chips], [True], "Vaal Lens' switch: grayed, it can't be turned on")
        self.assertIs(self.app.al_chips["Vaal Lens"], chips[0])
        self.assertFalse(hasattr(self.app, "al_tpad"))

    def test_no_crystal_or_run_count(self):
        if TM.TEMPLE_LOCKED:
            self.skipTest("3.4.8 owner: the Temple Helper is locked off: tests/test_temple_locked_348.py")
        TM.cfg()["on"] = True
        TM.state_set(42, 60)
        from soe2 import features as FEAT
        orig = FEAT.on
        FEAT.on = lambda *_a, **_k: True
        try:
            self.app.alerts_refresh()
            self.root.update()
            st = self.app.al_rows["temple"]["status"].cget("text")
            self.assertIn("Temple Console open", st)
            for gone in ("Crystals", "42/60", "run"):
                self.assertNotIn(gone, st)
        finally:
            FEAT.on = orig
        self.assertEqual(TM.count_text(TM.state()), "Crystals 42/60 (7 runs)", "Vaal Lens over the game keeps it")


if __name__ == "__main__":
    unittest.main()
