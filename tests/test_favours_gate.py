"""R-A122 step 3: an open Ritual Favours window is found on any screen look, even when the learned title no longer
matches. The grid's cell borders are a hint: under their need, the window's title word and its grid at the word's
place, read from the same press's picture, still say it is the window. Map ground stays a miss in every look, also
with the word "Favours" on it.

No real screen of the window is kept, so it is drawn: a dark window, its title word and its 12 x 10 grid of cell
borders at their 1440p places. OCR is stubbed with the title word.

    python3.12 -m unittest tests.test_favours_gate"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-fvgate-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
from PIL import ImageDraw  # noqa: E402

from soe2 import favours as FV, favours_page as FP, gameart as GA, screenread as SR  # noqa: E402
from soe2.core import favours_gate as FG  # noqa: E402
from tests import screenvariants as SV  # noqa: E402

TITLE_AT = (FV.GRID_AT[0] - FV.GRID_DX, FV.GRID_AT[1] - FV.GRID_DY)     # the title word's top-left, 1440p px
MAP_TEXT = ("GAME PAUSED", "Ritual Altar", "Tribute", "596 Gold", "Divine Orb", "Checkpoint")


def frame(size, look, open_=True, shift=0):
    """Map ground; with the window: a dark panel, its title word and its grid, scaled with the game height. shift:
    the window moved right and down by this many 1440p px."""
    w, h = size
    s = h / float(FV.BASE_H)
    img = SV.ground(size)
    if open_:
        d = ImageDraw.Draw(img)
        x0, y0 = (FV.GRID_AT[0] + shift) * s, (FV.GRID_AT[1] + shift) * s
        cs = FV.CELL * s
        d.rectangle((x0 - 40 * s, y0 - (FV.GRID_AT[1] - TITLE_AT[1]) * s - 30 * s, x0 + FV.COLS * cs + 40 * s, y0 + FV.ROWS * cs + 40 * s),
                    fill=(24, 20, 18))
        d.text(((TITLE_AT[0] + shift) * s, (TITLE_AT[1] + shift) * s), "FAVOURS", fill=(200, 180, 140))
        for c in range(FV.COLS + 1):
            x = int(round(x0 + c * cs))
            d.rectangle((x - 1, y0, x, y0 + FV.ROWS * cs), fill=(62, 58, 54))
        for r in range(FV.ROWS + 1):
            y = int(round(y0 + r * cs))
            d.rectangle((x0, y - 1, x0 + FV.COLS * cs, y), fill=(62, 58, 54))
    return SV.LOOKS[look](img)


def words(texts, title=False, shift=0):
    """OCR of find_word's area: map texts, and the title word at its place when title is set."""
    def ocr(pic):
        k = pic.height / (FV.TITLE_SEARCH[3] * FV.BASE_H)
        out = [(t, (20, 30 + 40 * n, 200, 60 + 40 * n)) for n, t in enumerate(texts)]
        if title:
            x, y = (TITLE_AT[0] + shift) * k, (TITLE_AT[1] + shift) * k
            out.append(("FAVOURS", (int(x), int(y), int(x + 130 * k), int(y + 30 * k))))
        return out
    return ocr


class App(FP.FavoursPage):
    fv_refs = FV.Refs()
    fv_belts, fv_stars = [], []

    def favours_on(self):
        return True

    def favours_prices_start(self):
        return False

    def mp_art_fetch(self):
        return None


class Press(unittest.TestCase):
    def setUp(self):
        SR.reset()
        self.logs, self.grabs = [], []
        stale = (np.random.RandomState(1).rand(30, 160) * 255).astype(np.uint8)     # r106: a title that never matches
        GA.keep_screen_look(FV.TITLE_KEY, stale, 1440, {"gdx": 1, "gdy": 1})
        FV.SEEN[0], FV.SEEN[1] = True, 0.0
        for p in (mock.patch.object(FP, "fv_log", self.logs.append),
                  mock.patch.object(FV, "find_belts", lambda *a: []), mock.patch.object(FV, "find_stars", lambda *a: [])):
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
        job = App().favours_look_job({"g": (0, 0, w, h), "area": "map", "key": "Ctrl+Shift+R"})
        self.assertIsNotNone(job)
        return job[1]()


class EveryLookFindsTheWindow(Press):
    def test_grid(self):
        self._grid(0)

    def test_grid_a_window_off_its_place_is_found_by_its_title(self):
        self._grid(30)

    def _grid(self, shift):
        failed = []
        for look, size in SV.grid():
            self.grabs.clear()
            res = self.press(frame(size, look, shift=shift), words((), title=True, shift=shift))
            if not (res and "last" in res):
                failed.append((look, size, self.logs[-2:]))
            else:
                gx, gy, _cs = res["last"][2]
                s = size[1] / float(FV.BASE_H)
                if abs(gx - (FV.GRID_AT[0] + shift) * s) + abs(gy - (FV.GRID_AT[1] + shift) * s) > 4 * s + 2:
                    failed.append((look, size, "grid off", res["last"][2]))
            self.assertEqual(len(self.grabs), 1, "one picture per press")
        self.assertFalse(failed, failed)

    def test_a_dim_window_logs_its_numbers(self):
        self.press(frame((1920, 1080), "brightness 0.5"), words((), title=True))
        self.assertTrue(any(l_.startswith("Favours: ") and "light" in l_ for l_ in self.logs), self.logs)


class MapGroundStaysAMiss(Press):
    def test_grid_no_text(self):
        self._grid(words(()))

    def test_grid_map_text(self):
        self._grid(words(MAP_TEXT))

    def test_grid_the_word_without_the_window(self):
        self._grid(words(MAP_TEXT, title=True))

    def _grid(self, ocr):
        wrong = []
        for look, size in SV.grid():
            self.grabs.clear()
            res = self.press(frame(size, look, open_=False), ocr)
            if res and "last" in res:
                wrong.append((look, size))
            self.assertEqual(len(self.grabs), 1)
        self.assertFalse(wrong, wrong)

    def test_a_miss_logs_its_numbers(self):
        self.press(frame((1920, 1080), "cool tint", open_=False), words(()))
        self.assertTrue(any(l_.startswith("Favours: ") and "text check no, miss" in l_ for l_ in self.logs), self.logs)

    def test_the_rescue_never_learns_a_title(self):
        before = GA.screen_look(FV.TITLE_KEY)[0].tobytes()
        self.press(frame((2560, 1440), "brightness 0.5"), words((), title=True))
        self.assertEqual(GA.screen_look(FV.TITLE_KEY)[0].tobytes(), before)


if __name__ == "__main__":
    unittest.main()
