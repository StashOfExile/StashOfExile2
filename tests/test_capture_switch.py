"""3.0.6 (owner): one switch - Hide all overlay information from screen captures - for every window over the game,
in Overlay › Options and, owner 3 Dec, the same switch in Quick settings; off by default, everything shows on captures."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soe2 import names, remnant_page as RP  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402
from soe2.ovquick import HIDECAP  # noqa: E402


class Switch(unittest.TestCase):
    def test_one_name(self):
        self.assertEqual(HIDECAP, "Hide from Windows Screen Capture")
        self.assertIn(HIDECAP, names.FEATURES)
        self.assertEqual(names.OLD["Hide the overlay from screen captures"], HIDECAP)

    def test_off_by_default_and_follows_setting(self):
        t = SETTINGS.setdefault("tracker", {})
        was = t.get("hide_capture")
        try:
            t.pop("hide_capture", None)
            self.assertFalse(RP.capture_hidden(), "everything shows on captures unless switched on")
            t["hide_capture"] = True
            self.assertTrue(RP.capture_hidden())
        finally:
            if was is None:
                t.pop("hide_capture", None)
            else:
                t["hide_capture"] = was


class OneHome(unittest.TestCase):
    def test_one_setting_two_switches_no_readouts(self):
        # (owner: the read-outs in Helpers and Quick settings were poor UI. Owner, 3 Dec: the same switch in Quick
        # settings, beside Click-through; one setting, hide_capture)
        import inspect
        from soe2 import alerts_page, ovquick, tracker_page
        self.assertIn("self.tk_hidecap = var(self.click_through_on()), var(cfg.get(\"hide_capture\", False))",
                      inspect.getsource(tracker_page))
        self.assertNotIn("al_hidecap", inspect.getsource(alerts_page))
        self.assertIn("_ovq_row(body, HIDECAP, self.overlay_hide_capture(), self.ov_hidecap_set)", inspect.getsource(ovquick))
        tip = ovquick.QUICK_TIPS[HIDECAP]
        self.assertLessEqual(len(tip.split()), 15)

    def test_grayed_off_windows(self):
        from unittest import mock
        import tkinter as tk
        from soe2 import ovquick
        with mock.patch("soe2.remnant_page.sys.platform", "linux"):
            self.assertEqual(ovquick.hidecap_tip("x"), ovquick.HIDECAP_ONLY_WIN)
            try:
                root = tk.Tk()
            except tk.TclError:
                self.skipTest("no display")
            root.withdraw()
            try:
                cb = tk.Checkbutton(root, text=HIDECAP)
                ovquick.hidecap_gray(cb)
                self.assertEqual(str(cb.cget("state")), "disabled")
            finally:
                root.destroy()
        with mock.patch("soe2.remnant_page.sys.platform", "win32"):
            self.assertEqual(ovquick.hidecap_tip("x"), "x")

    def test_the_two_boxes_agree(self):
        import tkinter as tk
        from soe2.tracker_page import TrackerPage
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        root.withdraw()
        try:
            cfg = {}

            class A:
                ov_hidecap_set = TrackerPage.ov_hidecap_set
                tracker_cfg = staticmethod(lambda: cfg)
                tracker_save = overlay_click_through = staticmethod(lambda: None)
            a = A()
            a.tk_hidecap = tk.BooleanVar(master=root, value=False)
            a.ovq_hidecap = tk.BooleanVar(master=root, value=False)
            a.ov_hidecap_set(True)                          # (from Quick settings)
            self.assertTrue(cfg["hide_capture"])
            self.assertTrue(a.tk_hidecap.get())
            self.assertTrue(a.ovq_hidecap.get())
            a.ov_hidecap_set(False)                         # (from Overlay › Options)
            self.assertFalse(a.ovq_hidecap.get())
        finally:
            root.destroy()


class MedallionSlots(unittest.TestCase):
    def test_filled_slot_by_picture(self):
        from PIL import Image
        from soe2 import medallions as M
        self.assertFalse(M.slot_filled(Image.new("RGB", (56, 60), (6, 6, 6))))
        im = Image.new("RGB", (56, 60), (60, 50, 30))
        im.paste((220, 190, 120), (10, 10, 40, 50))
        self.assertTrue(M.slot_filled(im))


if __name__ == "__main__":
    unittest.main()


class MedallionAlign(unittest.TestCase):
    """3.0.6 (medallions still failed to be identified): a 6/6 panel read 1 of 6 - the title's
    box was off and the slots followed it. The grid now follows the pictures."""

    def test_a_shifted_title_still_finds_the_slots(self):
        import numpy as np
        from PIL import Image, ImageFilter
        from soe2 import medallions as M
        rng = np.random.default_rng(3)
        img = Image.new("RGB", (2560, 1440))
        head = (2335, 628, 2505, 656)
        icons = {}
        for k, sl in enumerate(M.slots(head, 1.0, 6)):
            ib = M.icon_box(sl)
            pic = Image.fromarray(rng.integers(0, 255, (ib[3] - ib[1], ib[2] - ib[0], 3), dtype=np.uint8)).filter(
                ImageFilter.GaussianBlur(4))                  # (smooth, like a medallion's art)
            img.paste(pic, ib[:2])
            icons[f"Hayoxi's Medallion {k}"] = [M.feat(pic)]
        dx, dy = M.align(lambda b: img.crop(b), (head[0] + 24, head[1] - 18, head[2] + 24, head[3] - 18), icons, 1.0)
        self.assertLessEqual(abs(dx + 24), M.ALIGN_STEP)   # (identify_at looks round it)
        self.assertLessEqual(abs(dy - 18), M.ALIGN_STEP)

    def test_no_seeds_ship(self):
        # 3.1 (GGG ToS 7a): no medallion pictures ship - each is learned on this PC the first time it's hovered
        import json
        import tempfile
        from soe2 import medallions as M
        self.assertEqual(M.known_icons(), {})
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "medallion_icons_v2.json")
            M.learn(p, "Zantipi's Medallion", [0.5, 0.5])
            self.assertIn("Zantipi's Medallion", M.known_icons(p))
            self.assertEqual(list(json.load(open(p))), ["Zantipi's Medallion"])
