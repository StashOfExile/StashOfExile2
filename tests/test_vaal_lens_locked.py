"""3.4.0 owner: Vaal Lens is "Off and locked" - it planned rooms touching the outer reward rooms, didn't read
medallions and never pointed to the Architect or Atziri's chamber. Its switch is off for everyone and can't be turned
on (grayed on Overlay › Helpers, with why); a one-time migration turns it off; the Read Key shows no Vaal Lens card
or marks. The rest of Temple - the crystal count - keeps working.

    DISPLAY=:99 python3.12 -m unittest tests.test_vaal_lens_locked"""
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-lens-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
os.environ.setdefault("SOE2_NO_BOARD", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import offline                                          # noqa: E402
offline.on()                                            # the whole app starts here: as on a PC with no internet

from PIL import Image                                   # noqa: E402

from soe2 import migrations as MG                       # noqa: E402
from soe2 import temple as TM                           # noqa: E402
from soe2 import temple_page as TP                      # noqa: E402
from soe2.config import SETTINGS                        # noqa: E402
from soe2.hover_page import HoverPage                   # noqa: E402


class App(TP.TemplePage, HoverPage):
    """Temple's parts of the App, Temple on, in Vaal Ruins."""
    tm_in_temple = True
    tm_area = "IncursionHubEndgame"

    def __init__(self):
        self.seen = []

    def temple_on(self):
        return True

    def overlay_capture_sync(self):
        pass

    def temple_pad_show(self):
        self.seen.append("card")

    def temple_board_seen(self, board, covered=()):
        self.seen.append("board")

    def temple_medal_seen(self, medal):
        self.seen.append("medallions")

    def temple_count_card(self):
        self.seen.append(("count", TM.count_line(TM.state())))


class Locked(unittest.TestCase):
    def setUp(self):
        TM.cfg()["on"] = True

    def test_locked_for_340(self):
        self.assertTrue(TM.LENS_LOCKED)
        self.assertFalse(TM.DEFAULTS["lens"], "when it comes back, it comes back off")

    def test_the_switch_cant_be_turned_on(self):
        a = App()
        with mock.patch.object(TP, "save_json"):
            self.assertFalse(a.vaal_lens_set(True))
        self.assertFalse(TM.cfg()["lens"])
        TM.cfg()["lens"] = True                          # (an old or edited settings file says on)
        try:
            self.assertFalse(a.vaal_lens_on())
            self.assertFalse(a.hover_medals(), "no medallion read")
        finally:
            TM.cfg()["lens"] = False

    def test_temple_on_keeps_temple_but_no_card(self):
        a = App()
        a._tm_con_job = None
        a.temple_area("IncursionHubEndgame")
        self.assertEqual(a.seen, [], "no Vaal Lens card in Vaal Ruins")
        self.assertIsNone(a._tm_con_job, "no marks job")
        self.assertTrue(a.temple_on())


class Crystals(unittest.TestCase):
    """The Read Key with the Temple Console open: the count is read and shown; nothing of Vaal Lens."""

    def press(self, read):
        a = App()
        TM.cfg()["on"] = True
        caps = []

        def capture(box, purpose):
            caps.append(purpose)
            return Image.new("RGB", (max(1, box[2] - box[0]), max(1, box[3] - box[1])))
        ctx = {"g": (0, 0, 2560, 1440), "ptr": (1280, 720)}
        with mock.patch("soe2.screenread.capture", capture), \
                mock.patch("soe2.reader.read_one", lambda *r, **k: (read, (0, 0, 10, 10), "test")), \
                mock.patch("soe2.remnant.ocr", lambda *r, **k: []):
            name, work, done = a.temple_console_job(ctx)
            done(work())
        return a, name, caps

    def test_the_count_is_read_and_shown(self):
        a, name, caps = self.press("18/60")
        self.assertEqual(name, "Temple")
        self.assertEqual(caps, ["Temple"], "only the count's box: no picture for Vaal Lens")
        self.assertEqual((TM.state()["have"], TM.state()["most"]), (18, 60))
        self.assertEqual(a.seen, [("count", "Crystals 18/60, 3 runs")], "no card, board, marks or medallions")

    def test_nothing_read_nothing_shown(self):
        TM.state_set(30, 60)
        a, _name, _caps = self.press("")
        self.assertEqual(a.seen, [])
        self.assertEqual(TM.state()["have"], 30)

    def test_count_line(self):
        self.assertEqual(TM.count_line({"have": 42, "most": 60, "old": False}), "Crystals 42/60, 7 runs")
        self.assertEqual(TM.count_line(None), "Crystals ?")

    def test_test_button_shows_the_count(self):
        a = App()
        TM.state_set(12, 60)
        a.temple_pad_test()
        self.assertEqual(a.seen, [("count", "Crystals 12/60, 2 runs")])


class Migration(unittest.TestCase):
    def test_on_is_turned_off_once(self):
        for before in ({"temple": {"on": True, "lens": True, "notes": "x"}}, {"temple": {"on": False}}, {}):
            S = {k: dict(v) for k, v in before.items()}
            MG._vaal_lens_off_340(S)
            self.assertIs(S["temple"]["lens"], False)
            self.assertEqual(S["temple"].get("on"), before.get("temple", {}).get("on"), "Temple stays as it was")
            self.assertEqual(S["temple"].get("notes"), before.get("temple", {}).get("notes"))

    def test_runs_once(self):
        ids = [s[0] for s in MG.STEPS]
        self.assertIn("vaal_lens_off_340", ids)
        self.assertLess(ids.index("vaal_lens_follows_temple_340"), ids.index("vaal_lens_off_340"))
        S = {"temple": {"on": True, "lens": True},
             "migrations_done": [i for i in ids if i != "vaal_lens_off_340"]}
        self.assertEqual(MG.run(S, "settings"), ["vaal_lens_off_340"])
        self.assertFalse(S["temple"]["lens"])
        S["temple"]["lens"] = True                       # (fixed one day and turned on: not turned off again)
        self.assertEqual(MG.run(S, "settings"), [])
        self.assertTrue(S["temple"]["lens"])


class HelpersRow(unittest.TestCase):
    """The real app's Overlay › Helpers: Vaal Lens grayed under Temple, with one line saying why."""

    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        from soe2.app import App as RealApp
        cls.app = RealApp(cls.root)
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

    def test_grayed_and_cant_be_turned_on(self):
        from soe2.alerts_page import LENS_LOCKED_LINE
        c = self.app.al_chips["Vaal Lens"]
        self.assertTrue(c.locked)
        self.assertEqual(c.cget("text"), "○ Vaal Lens")
        self.assertEqual(c.cget("cursor"), "arrow")
        c.event_generate("<Button-1>")
        self.root.update()
        self.assertFalse(c.var.get())
        self.assertFalse(SETTINGS["temple"].get("lens"))
        self.assertEqual(c.cget("text"), "○ Vaal Lens")
        self.assertEqual(self.app.al_lens_note.cget("text"), LENS_LOCKED_LINE)
        self.assertEqual(LENS_LOCKED_LINE, "Not available yet.")
        self.assertIs(self.app.al_lens_note.master, c.master)           # (beside the switch)

    def test_the_count_card_over_the_game(self):
        TM.state_set(18, 60)
        row = self.app.temple_count_card()
        self.root.update()
        self.assertIsNotNone(row)
        self.assertFalse(self.app.temple_pad_shown(), "no Vaal Lens card")

    def test_temple_still_switches(self):
        self.assertTrue(self.app.al_rows["temple"]["switch"].winfo_exists())
        locked = "disabled" in self.app.al_rows["temple"]["switch"].state()
        self.assertEqual(locked, TM.TEMPLE_LOCKED, "3.4.8 owner: the whole Temple Helper locked off for now")


if __name__ == "__main__":
    unittest.main()
