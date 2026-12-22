"""R-A122 step 3: Top Up and Map profit find an open inventory on any screen look, and the press logs its numbers.
The learned title is a hint: under its need, the Inventory title word read from the same press's picture, at the
right or anywhere along the top, still finds it. Map ground stays a miss in every look.

The inventory is a real 2560x1440 screen of the owner's, 7f423456-image.png in the screenshots folder that
tests/test_resolutions.py uses. It is game art: outside git, and these tests skip without it. OCR is stubbed with the
title word at its real place.

    python3.12 -m unittest tests.test_topup_gate"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-tugate-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image  # noqa: E402

from soe2 import buglog, gameart as GA, screenread as SR, topup as TU  # noqa: E402
from soe2.topup_page import TopUpPage  # noqa: E402
from tests import screenvariants as SV  # noqa: E402

SHOTS = os.environ.get("SOE2_SHOTS") or "/mnt/user-data/uploads"
SHOT = "7f423456-image.png"
HALF_W, HALF_H = 0.056, 0.011          # the title word's half size, in game heights
MAP_TEXT = ("GAME PAUSED", "Hideout", "Stash", "Waypoint", "596 Gold", "Divine Orb")


def shot():
    p = os.path.join(SHOTS, SHOT)
    if not os.path.isfile(p):
        raise unittest.SkipTest("no inventory screenshot here (%s)" % p)
    return Image.open(p).convert("RGB")


def frame(size, look, open_=True, shift=0.0, pic=None):
    """Map ground; with the inventory: the screenshot at the game's height, kept to the right edge, moved left by
    shift game heights."""
    w, h = size
    out = SV.ground(size)
    if open_:
        s = pic.resize((round(pic.width * h / 1440.0), h), Image.LANCZOS)
        out.paste(s, (w - s.width - int(shift * h), 0))
    return SV.LOOKS[look](out)


def words(texts=(), title=True, shift=0.0):
    """OCR of find_word's picture, the banner at the right or the whole top: the title word where it is in it."""
    def ocr(pic):
        H = pic.height / (TU.BANNER[2] - TU.BANNER[1])
        banner = abs(pic.width / float(pic.height) - TU.BANNER[0] / (TU.BANNER[2] - TU.BANNER[1])) < 0.2
        right = TU.BANNER[0] * H if banner else pic.width
        out = [(t, (10, 4 + 12 * n, 120, 14 + 12 * n)) for n, t in enumerate(texts)]
        cx, cy = right - (TU.TITLE_MID[0] + shift) * H, (TU.TITLE_MID[1] - TU.BANNER[1]) * H
        if title and cx - HALF_W * H >= 0:
            out.append(("INVENTORY", (int(cx - HALF_W * H), int(cy - HALF_H * H), int(cx + HALF_W * H),
                                      int(cy + HALF_H * H))))
        return out
    return ocr


class App(TopUpPage):
    def topup_looking(self):
        return True

    def topup_on(self):
        return True


class Press(unittest.TestCase):
    def setUp(self):
        self.pic = shot()
        SR.reset()
        self.logs, self.grabs = [], []
        p = mock.patch.object(buglog, "record", lambda kind, where, detail="", exc=None: self.logs.append(
            f"{where} {detail}"))
        p.start()
        self.addCleanup(p.stop)

    def tearDown(self):
        SR.reset()
        SR.GRABBER[0] = SR.AREA[0] = SR.LOGGER[0] = SR.SAID[0] = None
        GA.OCR[0] = None

    def press(self, pic, ocr):
        w, h = pic.size
        GA.OCR[0] = ocr
        SR.GRABBER[0] = lambda box: (self.grabs.append(box), pic.crop(box))[1]
        SR.AREA[0] = lambda: (0, 0, w, h)
        SR.LOGGER[0] = SR.SAID[0] = lambda *a: None
        SR.USER32[0] = None
        SR.release("Ctrl+Shift+R")
        self.assertTrue(SR.grant("Ctrl+Shift+R"))
        with mock.patch("soe2.topup_page._atlas_open", lambda *a: False):
            job = App().topup_look_job({"g": (0, 0, w, h), "area": "hideout", "key": "Ctrl+Shift+R"})
            self.assertIsNotNone(job)
            return job[1]()


class EveryLookFindsTheInventory(Press):
    def test_grid(self):
        self._grid(0.0)

    def test_grid_a_panel_off_the_right_edge(self):
        self._grid(0.2)

    def _grid(self, shift):
        failed = []
        for look, size in SV.grid():
            self.grabs.clear()
            res = self.press(frame(size, look, shift=shift, pic=self.pic), words(shift=shift))
            want = TU.shifted(TU.grid_rect((0, 0) + size), (-int(shift * size[1]), 0))
            if not (res and res.get("open")) or abs(res["rect"][0] - want[0]) > 4 or abs(res["rect"][1] - want[1]) > 4:
                failed.append((look, size, res and res.get("rect"), want, self.logs[-2:]))
            self.assertEqual(len(self.grabs), 1, "one picture per press")
        self.assertFalse(failed, failed)

    def test_a_title_off_the_right_logs_its_numbers(self):
        self.press(frame((2560, 1440), "brightness 0.5", shift=0.2, pic=self.pic), words(shift=0.2))
        self.assertRegex(" ".join(self.logs), r"Top Up: \d+% under 60%, text check title along the top, read; "
                                              r"light \d+")


class MapGroundStaysAMiss(Press):
    def test_grid_no_text(self):
        self._grid(words(title=False))

    def test_grid_map_text(self):
        self._grid(words(MAP_TEXT, title=False))

    def _grid(self, ocr):
        wrong = []
        for look, size in SV.grid():
            self.grabs.clear()
            res = self.press(frame(size, look, open_=False), ocr)
            if res is None or res.get("open"):
                wrong.append((look, size, res))
            self.assertEqual(len(self.grabs), 1)
        self.assertFalse(wrong, wrong)

    def test_a_miss_logs_its_numbers(self):
        self.press(frame((1920, 1080), "cool tint", open_=False), words(title=False))
        self.assertRegex(" ".join(self.logs), r"Top Up: \d+% under 60%, text check no, miss; light \d+")


if __name__ == "__main__":
    unittest.main()
