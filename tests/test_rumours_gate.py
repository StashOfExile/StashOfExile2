"""R-A122 step 3: an open Uncharted Waters card reads its Island Rumors on any screen look. The parchment patch test is
a hint: under its need, the card's own heading and rumor rows, read from the same press's picture, still say it is
the card. Map ground with no card stays a miss in every look.

No real screen of the card is kept, so the card is drawn from its own known heading and rumor lines. OCR is stubbed
with those lines.

    python3.12 -m unittest tests.test_rumours_gate"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-rugate-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import remnant as RM, rumours as RU, screenread as SR  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402
from soe2.core import rumours_card as RC  # noqa: E402
from soe2.remnant_page import RemnantPage  # noqa: E402
from soe2.rumours_page import RumoursPage  # noqa: E402
from tests import screenvariants as SV  # noqa: E402

CARD = ("USE A LOGBOOK TO CHART THE AREA", "ISLAND RUMOURS", "Cold as ice...", "Sulphite!", "Almost paradise.")
ISLANDS = ["Frigid Bluffs", "Scorched Cay", "Untainted Paradise"]
MAP_TEXT = ("GAME PAUSED", "Kingsmarch", "Stash", "Waypoint", "596 Gold", "Expedition Logbook", "Divine Orb")


def card_window(h):
    """The card at this game height: light parchment, a blue-gray banner, the heading and three rumors."""
    return SV.panel((0.42 * h, 0.5 * h), (210, 195, 170), [(t, (0.08, 0.05 + 0.16 * n)) for n, t in enumerate(CARD)],
                    bands=((0.2, 0.32, (120, 150, 168)),))


def frame(size, look, card=True):
    w, h = size
    return SV.frame(size, look, card_window(h) if card else None, at=(w * 0.4, h * 0.2))


def lines_of(texts):
    def ocr(img):
        step = max(12, img.height // (len(texts) + 1))
        return [(t, (10, step * (n + 1), min(img.width - 1, 300), step * (n + 1) + 10)) for n, t in enumerate(texts)]
    return ocr


class App(RemnantPage, RumoursPage):
    ru_here = True


class Press(unittest.TestCase):
    def setUp(self):
        SR.reset()
        self.saved = SETTINGS.get("remnant")
        SETTINGS["remnant"] = {"on": True, "area": None}
        self.logs, self.grabs = [], []
        for p in (mock.patch("soe2.features.on", lambda *_a: True), mock.patch.object(RM, "ocr_available", lambda: ""),
                  mock.patch.object(RM, "log", self.logs.append),
                  mock.patch("soe2.reader.read_one", lambda pic, box, **k: ("", tuple(box), None)),
                  mock.patch("soe2.reader.read_closed", lambda *a, **k: None),
                  mock.patch.object(RumoursPage, "_ru_note", lambda *a, **k: None)):
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        SR.reset()
        SR.GRABBER[0] = SR.AREA[0] = SR.LOGGER[0] = SR.SAID[0] = None
        if self.saved is None:
            SETTINGS.pop("remnant", None)
        else:
            SETTINGS["remnant"] = self.saved

    def press(self, pic, ocr):
        w, h = pic.size
        SR.GRABBER[0] = lambda box: (self.grabs.append(box), pic.crop(box))[1]
        SR.AREA[0] = lambda: (0, 0, w, h)
        SR.LOGGER[0] = SR.SAID[0] = lambda *a: None
        SR.USER32[0] = None
        SR.release("Ctrl+Shift+R")
        self.assertTrue(SR.grant("Ctrl+Shift+R"))
        with mock.patch.object(RM, "ocr", ocr):
            job = App().ru_look_job({"rect": (0, 0, w, h), "area": "hideout", "key": "Ctrl+Shift+R"})
            self.assertIsNotNone(job)
            return job[1]()


class EveryLookReadsTheCard(Press):
    def test_grid(self):
        failed = []
        for look, size in SV.grid():
            self.grabs.clear()
            rows, _edge = self.press(frame(size, look), lines_of(CARD))
            if [i for _r, i, _b in rows] != ISLANDS:
                failed.append((look, size, rows, self.logs[-2:]))
            self.assertEqual(len(self.grabs), 1, "one picture per press")
        self.assertFalse(failed, failed)

    def test_a_dim_card_logs_its_numbers(self):
        self.press(frame((1920, 1080), "brightness 0.5"), lines_of(CARD))
        self.assertRegex(" ".join(self.logs), r"Island Rumors: \S+ under \S+, text check .*, read; light \d+")

    def test_the_tag_edge_is_on_the_rows(self):
        rows, edge = self.press(frame((2560, 1440), "cool tint"), lines_of(CARD))
        self.assertTrue(rows)
        self.assertIsNotNone(edge)


class MapGroundStaysAMiss(Press):
    def test_grid_no_text(self):
        self._grid(lines_of(()))

    def test_grid_map_text(self):
        self._grid(lines_of(MAP_TEXT))

    def _grid(self, ocr):
        wrong = []
        for look, size in SV.grid():
            self.grabs.clear()
            rows, _edge = self.press(frame(size, look, card=False), ocr)
            if rows:
                wrong.append((look, size, rows))
            self.assertEqual(len(self.grabs), 1)
        self.assertFalse(wrong, wrong)

    def test_a_miss_logs_its_numbers(self):
        self.press(frame((1920, 1080), "cool tint", card=False), lines_of(()))
        self.assertRegex(" ".join(self.logs), r"Island Rumors: \S+ under \S+, text check no, miss")


def L(*texts):
    return [(t, (0, 10 * n, 50, 10 * n + 9)) for n, t in enumerate(texts)]


class TextCard(unittest.TestCase):
    def test_heading_and_one_rumor(self):
        self.assertTrue(RC.text_card(L("ISLAND RUMOURS", "Cold as ice...")))

    def test_two_rumors_without_the_heading(self):
        self.assertTrue(RC.text_card(L("Cold as ice...", "Sulphite!")))

    def test_heading_alone_is_not_the_card(self):
        self.assertFalse(RC.text_card(L("USE A LOGBOOK TO CHART THE AREA", "ISLAND RUMOURS")))

    def test_one_rumor_alone_is_not_the_card(self):
        self.assertFalse(RC.text_card(L("Cold as ice...", "Stash")))

    def test_map_text_is_not_the_card(self):
        self.assertFalse(RC.text_card(L(*MAP_TEXT)))

    def test_patch_share_matches_find_card(self):
        img = frame((1920, 1080), "as is")
        self.assertGreaterEqual(RC.patch_share(img, 1080), RU.MIN_AREA)
        self.assertIsNotNone(RU.find_card(img, 1080))
        self.assertLess(RC.patch_share(frame((1920, 1080), "as is", card=False), 1080), RU.MIN_AREA)


if __name__ == "__main__":
    unittest.main()
