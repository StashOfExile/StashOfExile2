"""R-A122 step 3: an open Well of Souls window shows its option tiers on any screen look. The title plate's color is
a hint: under its need, the window's option rows, read from the same press's picture, still say it is the window.
Map ground with no window stays a miss in every look.

No real screen of the window is kept, so it is drawn: a dark window with the light title plate and three known
desecration options. OCR is stubbed with those option lines.

    python3.12 -m unittest tests.test_wellsouls_gate"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-wsgate-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import buglog, remnant as RM, screenread as SR, wellsouls as W  # noqa: E402
from soe2.core import well_window as WW  # noqa: E402
from soe2.wellsouls_page import WellSoulsPage  # noqa: E402
from tests import screenvariants as SV  # noqa: E402

OPTIONS = ("+17% to Cold and Chaos Resistances", "35% increased Movement Speed", "+42 to maximum Life")
MAP_TEXT = ("GAME PAUSED", "The Well of Souls", "Stash", "Waypoint", "596 Gold", "Divine Orb", "Item Level: 80")
TOOLTIP = ("Item Level: 80", "+42 to maximum Life", "35% increased Movement Speed", "Quality: +20%",
           "+17% to Cold and Chaos Resistances", "Corrupted")


def window(h):
    """The window around its center, from the title plate's top to the option box's bottom."""
    w, top = 0.5 * h, 0.17 * h
    img = SV.panel((w, 0.53 * h), (32, 26, 22), [(t, (0.06, (0.452 - 0.17 + 0.077 * n) / 0.53))
                                                  for n, t in enumerate(OPTIONS)], ink=(200, 190, 175))
    plate = SV.panel((0.19 * h, 0.034 * h), (205, 172, 118), [("THE WELL OF SOULS", (0.1, 0.2))])
    img.paste(plate, (int((0.25 - 0.095) * h), int(0.188 * h - top)))
    return img


def frame(size, look, open_=True):
    w, h = size
    return SV.frame(size, look, window(h) if open_ else None, at=(w / 2 - 0.25 * h, 0.17 * h))


def lines_of(texts):
    def ocr(img):
        step = img.height / float(len(texts) or 1)
        return [(t, (10, int(step * n + step * 0.3), min(img.width - 1, 400), int(step * n + step * 0.6)))
                for n, t in enumerate(texts)]
    return ocr


class App(WellSoulsPage):
    ws_here = True

    def ws_status(self):
        return "on"


class Press(unittest.TestCase):
    def setUp(self):
        SR.reset()
        self.logs, self.grabs = [], []
        p = mock.patch.object(buglog, "record", lambda kind, where, detail="", exc=None: self.logs.append(
            f"{where} {detail}"))
        p.start()
        self.addCleanup(p.stop)

    def tearDown(self):
        SR.reset()
        SR.GRABBER[0] = SR.AREA[0] = SR.LOGGER[0] = SR.SAID[0] = None

    def press(self, pic, ocr):
        w, h = pic.size
        SR.GRABBER[0] = lambda box: (self.grabs.append(box), pic.crop(box))[1]
        SR.AREA[0] = lambda: (0, 0, w, h)
        SR.LOGGER[0] = SR.SAID[0] = lambda *a: None
        SR.USER32[0] = None
        SR.release("Ctrl+Shift+R")
        self.assertTrue(SR.grant("Ctrl+Shift+R"))
        with mock.patch.object(RM, "ocr", ocr):
            job = App().ws_look_job({"rect": (0, 0, w, h), "area": "Abyss_Hub", "key": "Ctrl+Shift+R"})
            self.assertIsNotNone(job)
            return job[1]()


class EveryLookReadsTheWindow(Press):
    def test_grid(self):
        failed = []
        for look, size in SV.grid():
            self.grabs.clear()
            rows = self.press(frame(size, look), lines_of(OPTIONS))
            if [W.resolve(t)[0] for t, _r, _b in rows] != [W.resolve(t)[0] for t in OPTIONS]:
                failed.append((look, size, rows, self.logs[-2:]))
            self.assertEqual(len(self.grabs), 1, "one picture per press")
        self.assertFalse(failed, failed)

    def test_the_plain_window_reads_on_its_color(self):
        self.press(frame((2560, 1440), "as is"), lines_of(OPTIONS))
        self.assertFalse(any("text check" in s for s in self.logs), self.logs)

    def test_a_dim_window_logs_its_numbers(self):
        self.press(frame((1920, 1080), "brightness 0.5"), lines_of(OPTIONS))
        self.assertRegex(" ".join(self.logs), r"Desecration: \d+% under 45%, text check .*, read; light \d+")


class MapGroundStaysAMiss(Press):
    def test_grid_no_text(self):
        self._grid(lines_of(()))

    def test_grid_map_text(self):
        self._grid(lines_of(MAP_TEXT))

    def test_grid_an_item_tooltip(self):
        self._grid(lines_of(TOOLTIP))

    def _grid(self, ocr):
        wrong = []
        for look, size in SV.grid():
            self.grabs.clear()
            rows = self.press(frame(size, look, open_=False), ocr)
            if rows:
                wrong.append((look, size, rows))
            self.assertEqual(len(self.grabs), 1)
        self.assertFalse(wrong, wrong)

    def test_a_miss_logs_its_numbers(self):
        self.press(frame((1920, 1080), "cool tint", open_=False), lines_of(()))
        self.assertRegex(" ".join(self.logs), r"Desecration: \d+% under 45%, text check no, miss")


class TextWindow(unittest.TestCase):
    def test_two_known_options(self):
        self.assertTrue(WW.text_window(["+42 to maximum Life", "35% increased Movement Speed", ""]))

    def test_one_known_option_is_not_enough(self):
        self.assertFalse(WW.text_window(["+42 to maximum Life", "", ""]))

    def test_unknown_text_among_the_options_is_not_the_window(self):
        self.assertFalse(WW.text_window(["+42 to maximum Life", "35% increased Movement Speed", "Item Level: 80"]))


if __name__ == "__main__":
    unittest.main()
