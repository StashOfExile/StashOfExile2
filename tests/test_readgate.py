"""A121, R-A122 step 1: the shared screen read gate. A color test is a hint, never a veto: a low score asks a text
check on the same picture before a reader says no. No fixture needed.

    python3.12 -m unittest tests.test_readgate"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageStat  # noqa: E402

from soe2.core import readgate as RG  # noqa: E402


def stripes(lo, hi, tint=(1.0, 1.0, 1.0), size=(64, 48)):
    """A gray ramp from lo to hi, each channel scaled by tint."""
    img = Image.new("RGB", size)
    px = img.load()
    for x in range(size[0]):
        v = lo + (hi - lo) * x / float(size[0] - 1)
        for y in range(size[1]):
            px[x, y] = tuple(max(0, min(255, int(v * k))) for k in tint)
    return img


class Normalize(unittest.TestCase):
    def test_new_picture_same_size_input_kept(self):
        img = stripes(60, 120, (0.8, 1.0, 1.25))
        before = img.tobytes()
        out = RG.normalize(img)
        self.assertIsNot(out, img)
        self.assertEqual(out.size, img.size)
        self.assertEqual(out.mode, "RGB")
        self.assertEqual(img.tobytes(), before)

    def test_a_color_cast_goes_gray(self):
        means = ImageStat.Stat(RG.normalize(stripes(40, 200, (0.7, 1.0, 1.3)))).mean
        self.assertLess(max(means) - min(means), 8, means)

    def test_low_contrast_is_stretched(self):
        g = RG.normalize(stripes(100, 140)).convert("L")
        lo, hi = g.getextrema()
        self.assertLessEqual(lo, 10)
        self.assertGreaterEqual(hi, 245)

    def test_a_dark_picture_moves_to_mid_gray(self):
        dark = stripes(0, 255).point(lambda v: int(255 * (v / 255.0) ** 2.5))
        before = ImageStat.Stat(dark.convert("L")).median[0]
        after = ImageStat.Stat(RG.normalize(dark).convert("L")).median[0]
        self.assertLess(before, 60)
        self.assertLess(abs(after - 128), abs(before - 128))
        self.assertGreater(after, 90)

    def test_a_flat_picture_does_not_fail(self):
        out = RG.normalize(Image.new("RGB", (20, 20), (90, 80, 70)))
        self.assertEqual(out.size, (20, 20))

    def test_gray_and_rgba_pictures(self):
        self.assertEqual(RG.normalize(stripes(30, 90).convert("L")).mode, "RGB")
        self.assertEqual(RG.normalize(stripes(30, 90).convert("RGBA")).size, (64, 48))


class Hint(unittest.TestCase):
    def test_the_higher_of_raw_and_normalized(self):
        img = stripes(20, 60)

        def light(p):
            return ImageStat.Stat(p.convert("L")).mean[0] / 255.0
        self.assertAlmostEqual(RG.hint(light, img), max(light(img), light(RG.normalize(img))))
        self.assertGreater(RG.hint(light, img), light(img))

    def test_raw_wins_when_higher(self):
        seen = []

        def test(p):
            seen.append(p)
            return 0.9 if len(seen) == 1 else 0.1
        self.assertEqual(RG.hint(test, stripes(0, 255)), 0.9)
        self.assertEqual(len(seen), 2)

    def test_a_failed_normalize_keeps_the_raw_score(self):
        with mock.patch.object(RG, "normalize", side_effect=ValueError), mock.patch.object(RG.buglog, "caught") as c:
            self.assertEqual(RG.hint(lambda p: 0.3, stripes(0, 255)), 0.3)
        c.assert_called_once()


class Decide(unittest.TestCase):
    def test_score_over_the_need_reads_without_the_text_check(self):
        anchor = mock.Mock(return_value=False)
        verdict, why = RG.decide("Expedition", 0.78, 0.35, anchor)
        self.assertEqual(verdict, "read")
        anchor.assert_not_called()
        self.assertIn("Expedition", why)
        self.assertIn("78%", why)
        self.assertIn("35%", why)

    def test_under_the_need_the_text_says_yes(self):
        verdict, why = RG.decide("Expedition", 0.24, 0.35, lambda: "2 reward rows")
        self.assertEqual(verdict, "read")
        self.assertIn("24%", why)
        self.assertIn("2 reward rows", why)

    def test_under_the_need_the_text_says_no(self):
        verdict, why = RG.decide("Expedition", 0.11, 0.35, lambda: False)
        self.assertEqual(verdict, "miss")
        self.assertIn("11%", why)

    def test_no_text_check_is_a_miss(self):
        self.assertEqual(RG.decide("Favours", 0.4, 0.62)[0], "miss")

    def test_a_failed_text_check_is_a_miss_and_logged(self):
        def boom():
            raise RuntimeError("x")
        with mock.patch.object(RG.buglog, "caught") as c:
            verdict, why = RG.decide("Expedition", 0.1, 0.35, boom)
        self.assertEqual(verdict, "miss")
        c.assert_called_once()

    def test_numbers_over_one_stay_numbers(self):
        _v, why = RG.decide("Scan stash", 0.08, 0.12)
        self.assertIn("8%", why)
        _v, why = RG.decide("Edges", 3.5, 40)
        self.assertIn("3.50", why)
        self.assertIn("40.00", why)


class Light(unittest.TestCase):
    def test_mean_light(self):
        self.assertEqual(RG.light(Image.new("RGB", (4, 4), (100, 100, 100))), 100)


class NoTk(unittest.TestCase):
    def test_no_tkinter(self):
        import inspect
        src = inspect.getsource(RG)
        imports = [ln for ln in src.splitlines() if ln.strip().startswith(("import ", "from "))]
        self.assertFalse([ln for ln in imports if "tkinter" in ln], imports)
        self.assertLess(len(src.splitlines()), 600)


if __name__ == "__main__":
    unittest.main()
