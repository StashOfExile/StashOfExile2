"""A121, R-A122 step 1: an open Runeshape Combinations book reads on any screen look. The parchment color test is a
hint: under its need, the reward rows or the book's title, read from the same picture, still say it is a book. Map
ground with no book stays "Nothing found here." in every look.

The book is the owner's screen, testdata/screens/expedition_book_1221.png, a 1920x1080 game's top-left. It is game
art: outside git, and these tests skip without it. Tesseract cannot read this parchment through the app's Linux OCR
path, so OCR is stubbed with the fixture's real row text at its real place.

    python3.12 -m unittest tests.test_remnant_gate"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-rmgate-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageEnhance  # noqa: E402

from soe2 import gameart as GA, remnant as RM, screenread as SR  # noqa: E402
from soe2.config import SETTINGS  # noqa: E402
from soe2.core import expedition_book as EB  # noqa: E402
from soe2.remnant_page import RemnantPage  # noqa: E402
from soe2.rumours_page import RumoursPage  # noqa: E402
from tests import artfixture  # noqa: E402

BOOK = "expedition_book_1221.png"
BASE_H = 1080                                  # the fixture's game height
GROUND = (600, 280, 1286, 762)                 # map ground right of the book, in the fixture
ROWS = (("1x Vorana's Saga", (388, 172, 530, 195)), ("3x Greater Exalted Orb", (338, 254, 532, 277)))
MAP_TEXT = ("GAME PAUSED", "Detonator", "Chest", "Checkpoint", "596 Gold", "Exalted Orb")
NAMES = ("Vorana's Saga", "Greater Exalted Orb", "Exalted Orb", "Chaos Orb")
FRAMES = ((1920, 1080), (2560, 1440), (3840, 2160), (3440, 1440), (5120, 1440))


def _gamma(img, g):
    return img.point([min(255, int(255 * (v / 255.0) ** g)) for v in range(256)] * 3)


def _tint(img, k):
    return Image.merge("RGB", [c.point(lambda v, m=m: min(255, int(v * m))) for c, m in zip(img.split(), k)])


LOOKS = {
    "as is": lambda i: i,
    "brightness 0.5": lambda i: ImageEnhance.Brightness(i).enhance(0.5),
    "brightness 0.7": lambda i: ImageEnhance.Brightness(i).enhance(0.7),
    "brightness 1.3": lambda i: ImageEnhance.Brightness(i).enhance(1.3),
    "gamma 0.7": lambda i: _gamma(i, 0.7),
    "gamma 1.4": lambda i: _gamma(i, 1.4),
    "cool tint": lambda i: _tint(i, (0.9, 1.0, 1.12)),
    "warm tint": lambda i: _tint(i, (1.12, 1.0, 0.88)),
    "color 0.4": lambda i: ImageEnhance.Color(i).enhance(0.4),
    "HDR wash": lambda i: ImageEnhance.Brightness(ImageEnhance.Contrast(i).enhance(0.6)).enhance(1.2),
}


def fixture():
    return Image.open(artfixture.screen(BOOK)).convert("RGB")


def frame(size, look, book=True, shot=None):
    """A game frame of this size: map ground, the book at its place top-left scaled with the frame's height, then
    the whole frame given the screen look."""
    shot = shot or fixture()
    w, h = size
    k = h / float(BASE_H)
    ground = shot.crop(GROUND)
    ground = ground.resize((max(1, int(ground.width * k)), max(1, int(ground.height * k))))
    out = Image.new("RGB", size)
    for x in range(0, w, ground.width):
        for y in range(0, h, ground.height):
            out.paste(ground, (x, y))
    if book:
        out.paste(shot.resize((int(shot.width * k), int(shot.height * k))), (0, 0))
    return LOOKS[look](out)


class App(RemnantPage, RumoursPage):
    """The Expedition Read Key job, without windows; prices are a stand-in for poe.ninja's."""
    rm_zone = "map"
    rm_map_exp = True

    def remnant_names_now(self, league):
        return (league, 0), RM.Names(NAMES), (lambda n: 1.0), 0

    def remnant_price(self, lines, league):
        cache = self.remnant_names_now(league)
        return RM.price_lines(lines, cache[1], cache[2])


class Press(unittest.TestCase):
    def setUp(self):
        self.shot = fixture()
        SR.reset()
        self.saved = SETTINGS.get("remnant")
        SETTINGS["remnant"] = {"on": True, "area": None}
        self.logs, self.grabs = [], []
        for p in (mock.patch("soe2.features.on", lambda *_a: True), mock.patch.object(RM, "ocr_available", lambda: ""),
                  mock.patch.object(RM, "log", self.logs.append),
                  mock.patch("soe2.reader.read_one", lambda pic, box, **k: ("", tuple(box), None))):
            p.start()
            self.addCleanup(p.stop)
        GA.OCR[0] = lambda pic: []                 # the title's word is not read: rows alone must prove the book

    def tearDown(self):
        SR.reset()
        SR.GRABBER[0] = SR.AREA[0] = SR.LOGGER[0] = SR.SAID[0] = None
        GA.OCR[0] = None
        if self.saved is None:
            SETTINGS.pop("remnant", None)
        else:
            SETTINGS["remnant"] = self.saved

    def press(self, pic, text):
        """One Read Key press on this picture; text(area_img, k, area_origin) is what OCR reads. -> rows."""
        w, h = pic.size
        SR.GRABBER[0] = lambda box: (self.grabs.append(box), pic.crop(box))[1]
        SR.AREA[0] = lambda: (0, 0, w, h)
        SR.LOGGER[0] = SR.SAID[0] = lambda *a: None
        SR.USER32[0] = None
        SR.release("Ctrl+Shift+R")
        self.assertTrue(SR.grant("Ctrl+Shift+R"))
        ar = RM.area_rect(RM.reading_area(None), (0, 0, w, h))
        k = h / float(BASE_H)
        with mock.patch.object(RM, "ocr", lambda img: text(img, k, ar)):
            job = App().remnant_look_job({"rect": (0, 0, w, h), "area": "map", "key": "Ctrl+Shift+R"})
            self.assertIsNotNone(job)
            return job[1]()


def book_rows(img, k, ar):
    return [(t, (int(b[0] * k) - ar[0], int(b[1] * k) - ar[1], int(b[2] * k) - ar[0], int(b[3] * k) - ar[1]))
            for t, b in ROWS]


def no_text(img, k, ar):
    return []


def map_text(img, k, ar):
    step = max(30, img.height // (len(MAP_TEXT) + 1))
    return [(t, (20 + 7 * n, step * (n + 1), 220 + 7 * n, step * (n + 1) + 24)) for n, t in enumerate(MAP_TEXT)]


class EveryLookReadsTheBook(Press):
    def test_grid(self):
        failed = []
        for look in LOOKS:
            for size in FRAMES:
                self.grabs.clear()
                rows = self.press(frame(size, look, shot=self.shot), book_rows)
                if sorted(r["name"] for r in rows or []) != ["Greater Exalted Orb", "Vorana's Saga"]:
                    failed.append((look, size, self.logs[-3:]))
                self.assertEqual(len(self.grabs), 1, "one picture per press")
        self.assertFalse(failed, failed)

    def test_dark_book_logs_its_numbers(self):
        self.press(frame((1920, 1080), "brightness 0.7", shot=self.shot), book_rows)
        said = " ".join(self.logs)
        self.assertRegex(said, r"Expedition: \d+% under 35%, text check .*, read")
        self.assertIn("light", said)

    def test_one_row_under_the_need_reads_with_the_title(self):
        def one_row(img, k, ar):
            return book_rows(img, k, ar)[:1]
        pic = frame((2560, 1440), "cool tint", shot=self.shot)
        with mock.patch.object(RM, "has_title", return_value=True) as ht:
            rows = self.press(pic, one_row)
        self.assertEqual([r["name"] for r in rows], ["Vorana's Saga"])
        self.assertEqual(len(self.grabs), 1)
        tg = ht.call_args[0][0]
        want = RM.area_rect(RM.TITLE_AREA, (0, 0, 2560, 1440))
        self.assertEqual(tg.size, (want[2] - want[0], want[3] - want[1]), "the title cut from this press's picture")

    def test_one_row_under_the_need_without_a_title_is_not_a_book(self):
        def one_row(img, k, ar):
            return book_rows(img, k, ar)[:1]
        with mock.patch.object(RM, "has_title", return_value=False):
            self.assertEqual(self.press(frame((2560, 1440), "cool tint", shot=self.shot), one_row), [])


class MapGroundStaysNothing(Press):
    def test_grid_no_text(self):
        self._grid(no_text)

    def test_grid_map_text(self):
        self._grid(map_text)

    def _grid(self, text):
        wrong = []
        for look in LOOKS:
            for size in FRAMES:
                self.grabs.clear()
                rows = self.press(frame(size, look, book=False, shot=self.shot), text)
                if rows != []:
                    wrong.append((look, size, rows, self.logs[-3:]))
                self.assertEqual(len(self.grabs), 1)
        self.assertFalse(wrong, wrong)

    def test_a_miss_logs_its_numbers(self):
        self.press(frame((1920, 1080), "cool tint", book=False, shot=self.shot), no_text)
        self.assertRegex(" ".join(self.logs), r"Expedition: \d+% under 35%, text check no, miss")


class TextBook(unittest.TestCase):
    """The text check alone, no fixture needed."""

    @staticmethod
    def rows(*texts):
        return [{"text": t, "total": 1.0} for t in texts]

    def test_two_amount_rows(self):
        self.assertTrue(EB.text_book(self.rows("1x Vorana's Saga", "3x Greater Exalted Orb"), [], False))
        self.assertTrue(EB.text_book(self.rows("lx Vorana's Saga", "3X Greater Exalted Orb"), [], False))

    def test_one_amount_row_needs_the_title(self):
        one = self.rows("1x Divine Orb")
        self.assertFalse(EB.text_book(one, [], False))
        self.assertTrue(EB.text_book(one, [], True))
        self.assertTrue(EB.text_book(one, [("Ruweshape Cobbimüou", (0, 0, 9, 9))], False))

    def test_names_without_amounts_are_not_a_book(self):
        self.assertFalse(EB.text_book(self.rows("Exalted Orb", "Chaos Orb", "Divine Orb"), [], False))

    def test_a_title_with_no_rows_shows_nothing(self):
        self.assertFalse(EB.text_book([], [("Runeshape Combinations", (0, 0, 9, 9))], True))


if __name__ == "__main__":
    unittest.main()
