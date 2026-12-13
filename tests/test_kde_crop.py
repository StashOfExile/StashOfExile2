"""3.4.8, a Linux player's report: on KDE with display scaling, spectacle's full-screen picture is bigger than the X
screen a window's place is measured on, so the cut missed. The box is scaled to the picture and the cut is the box's
own size, at 100% and 125% alike.      python3 -m unittest tests.test_kde_crop"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw  # noqa: E402
from soe2 import screenread as S  # noqa: E402

SCREEN = (1920, 1080)
BOX = (400, 300, 600, 380)                  # a helper's box, in X screen pixels


def fake_spectacle(scale):
    """subprocess.run for spectacle: a full-screen picture at that scale, with a red block where BOX is."""
    def run(args, **_k):
        out = args[args.index("-o") + 1]
        w, h = round(SCREEN[0] * scale), round(SCREEN[1] * scale)
        im = Image.new("RGB", (w, h), "black")
        l_, t, r, b = (round(v * scale) for v in BOX)
        ImageDraw.Draw(im).rectangle((l_, t, r - 1, b - 1), fill="red")
        im.save(out)
        return mock.Mock(returncode=0)
    return run


class Scaled(unittest.TestCase):
    def test_box_math(self):
        self.assertEqual(S.scaled_box(BOX, SCREEN, SCREEN), BOX)
        self.assertEqual(S.scaled_box(BOX, (2400, 1350), SCREEN), (500, 375, 750, 475))
        self.assertEqual(S.scaled_box(BOX, (2400, 1350), None), BOX)

    def check(self, scale):
        with mock.patch.object(S, "capture_tool", return_value=("spectacle", "KDE on Wayland")), \
                mock.patch.object(S, "_x_screen_size", return_value=SCREEN), \
                mock.patch("subprocess.run", fake_spectacle(scale)):
            pic = S._grab_linux(BOX)
        self.assertEqual(pic.size, (BOX[2] - BOX[0], BOX[3] - BOX[1]))
        red = sum(1 for p in pic.getdata() if p[0] > 200 and p[1] < 60)
        self.assertGreater(red / (pic.size[0] * pic.size[1]), 0.97, f"{scale}: the cut missed the block")

    def test_100(self):
        self.check(1.0)

    def test_125(self):
        self.check(1.25)


if __name__ == "__main__":
    unittest.main()
