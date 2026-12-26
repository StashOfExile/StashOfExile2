"""R-A122 step 3: Scan stash finds an open Currency tab on any screen look. The edge match is scored on the picture
as it is; under its need, on an evened-out copy at a wider range of UI scales, still from the same press's picture. Map ground stays "Couldn't find the stash" in every look.

No real screen of a stash tab is kept, so the tab is drawn from its own slot layout, stashlayouts.TABS: each slot's
frame, most with the dark-blue backing of a held stack. The stash reader reads no text, so there is no OCR to stub.

    python3.12 -m unittest tests.test_stash_gate"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-stgate-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import cv2  # noqa: F401 - the stash reader needs OpenCV
    import numpy as np
except ImportError:                    # pragma: no cover
    np = None
from PIL import ImageDraw  # noqa: E402

from soe2 import buglog, screenread as SR, stashread as S  # noqa: E402
from soe2.anytab import Pictures  # noqa: E402
from soe2.stashlayouts import PANEL, TABS  # noqa: E402
from tests import screenvariants as SV  # noqa: E402

AT = (22, 215)                         # the panel's top-left at 1440p


def frame(size, look, open_=True):
    """Map ground; with the stash: a dark panel and the Currency tab's slot frames, scaled by game height."""
    w, h = size
    k = h / 1440.0
    img = SV.ground(size)
    if open_:
        d = ImageDraw.Draw(img)
        ox, oy = AT[0] * h / 1440.0, AT[1] * h / 1440.0
        d.rectangle((ox, oy, ox + PANEL * k, oy + PANEL * k), fill=(22, 20, 18))
        for n, (_name, (x, y, sw, sh)) in enumerate(TABS["currency"]["slots"]):
            box = (ox + x * k, oy + y * k, ox + (x + sw) * k, oy + (y + sh) * k)
            d.rectangle(box, fill=(70, 34, 14) if n % 4 else (40, 38, 36), outline=(78, 72, 64), width=2)
    return SV.LOOKS[look](img)


def bgr(img):
    return np.ascontiguousarray(np.asarray(img)[:, :, ::-1])


@unittest.skipIf(np is None, "OpenCV is missing")
class Gate(unittest.TestCase):
    def setUp(self):
        self.logs = []
        p = mock.patch.object(buglog, "record", lambda kind, where, detail="", exc=None: self.logs.append(
            f"{where} {detail}"))
        p.start()
        self.addCleanup(p.stop)

    def test_grid_every_look_finds_the_tab(self):
        failed = []
        for look, size in SV.grid():
            got = S.read_tab(bgr(frame(size, look)), size[1], "currency")
            if not got["ok"]:
                failed.append((look, size, got["why"], self.logs[-1:]))
        self.assertFalse(failed, failed)

    def test_grid_map_ground_is_no_stash(self):
        wrong = []
        for look, size in SV.grid():
            got = S.read_tab(bgr(frame(size, look, open_=False)), size[1], "currency")
            if got["ok"] or got["seen"]:
                wrong.append((look, size, self.logs[-1:]))
        self.assertFalse(wrong, wrong)

    def test_a_miss_logs_its_numbers(self):
        S.read_tab(bgr(frame((1920, 1080), "cool tint", open_=False)), 1080, "currency")
        self.assertRegex(" ".join(self.logs), r"Scan stash: \d+% under 12%, evened out \d+%, miss; light \d+")

    def test_a_dim_tab_logs_its_numbers(self):
        S.read_tab(bgr(frame((3840, 2160), "brightness 0.5")), 2160, "currency")
        self.assertRegex(" ".join(self.logs), r"Scan stash: \d+% under 12%, .*read; light \d+")


@unittest.skipIf(np is None, "OpenCV is missing")
class OnePicture(unittest.TestCase):
    def test_one_capture_per_press(self):
        pic = frame((2560, 1440), "brightness 0.5")
        grabs = []
        SR.reset()
        SR.GRABBER[0] = lambda box: (grabs.append(box), pic.crop(box))[1]
        SR.AREA[0] = lambda: (0, 0, 2560, 1440)
        SR.LOGGER[0] = SR.SAID[0] = lambda *a: None
        SR.USER32[0] = None
        try:
            SR.release("Ctrl+Shift+R")
            self.assertTrue(SR.grant("Ctrl+Shift+R"))
            first = TABS["currency"]["slots"][0][0]
            with mock.patch("soe2.anytab.agrees", lambda _b, slots, _p: (9, 9) if slots and slots[0][0] == first else (0, 9)), \
                    mock.patch.object(S, "filled", lambda *_a: True):
                got = S.scan((0, 0, 2560, 1440), Pictures())
        finally:
            SR.reset()
            SR.GRABBER[0] = SR.AREA[0] = SR.LOGGER[0] = SR.SAID[0] = None
        self.assertTrue(got["ok"], got["why"])
        self.assertEqual(len(grabs), 1)


if __name__ == "__main__":
    unittest.main()
