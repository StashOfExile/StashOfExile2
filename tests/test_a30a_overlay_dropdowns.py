"""Quick settings' Style and Place, and the rates picker's Show rates in, are the one dropdown; Quick settings keeps the
overlay Style on its boxes."""
import inspect
import os
import re
import tempfile
import tkinter as tk
import types
import unittest

HOME = tempfile.mkdtemp(prefix="soe2-test-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME

from soe2 import ovquick, ovrates as OR, ovrates_pick as PK  # noqa: E402  the test home is set first
from soe2.config import SETTINGS  # noqa: E402  the test home is set first
from soe2.rates import RATES  # noqa: E402  the test home is set first

TABLE = {"exalted": 0.01, "chaos": 0.02, "divine": 1.0, "mirror": 900.0, "regal": 0.002}
PAL = {"bg": "#000000", "fg": "#ffffff", "text": "#ffffff", "muted": "#888888", "font": "Segoe UI",
       "head": "#d4af5f"}


class QuickSettings(unittest.TestCase):
    def test_style_and_place_keep_the_overlay_style(self):
        src = inspect.getsource(ovquick.OverlayQuick)
        self.assertNotIn("ttk.Combobox(", src)
        for var, box in (("self.ovq_style", "cb"), ("self.ovq_place", "pc")):
            m = re.search(rf"{box} = dropdown\(\w+, {re.escape(var)},.*?self\.ov_combo\({box}\)", src, re.S)
            self.assertIsNotNone(m, f"{var}: dropdown, then ov_combo")
            self.assertIn("width=24", m.group(0))


class RatesPicker(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        from soe2 import style as S, themes as TH
        S.apply_look(TH.DEFAULT, self.root)
        S.setup_style(self.root)
        SETTINGS.pop("rates_ov", None)
        self.addCleanup(setattr, RATES, "table", RATES.table)
        RATES.table = dict(TABLE)

    def test_show_rates_in_picks(self):
        body = tk.Frame(self.root)
        win = types.SimpleNamespace(locked=False, draggable=lambda w: None)
        a = types.SimpleNamespace(ovr_body=body, ovr_P=PAL, ovr_win=win, root=self.root, ovr_picker=None)
        a.ov_font = lambda n: n
        a.ovr_cfg = lambda: SETTINGS.setdefault("rates_ov", {})
        for fn in ("ovr_fill", "ovr_pick", "_ovr_reorder"):
            setattr(a, fn, types.MethodType(getattr(OR.OverlayRates, fn), a))
        a.ovr_refresh = lambda: None
        p = PK.RatesPicker(a)
        self.addCleanup(p.close)
        p.win.update()
        box = p.vs_box
        self.assertEqual((str(box.cget("state")), int(box.cget("width"))), ("readonly", 24))
        box.set("Exalted Orb")
        box.event_generate("<<ComboboxSelected>>")
        p.win.update()
        self.assertEqual(PK.against(), "exalted")


if __name__ == "__main__":
    unittest.main()
