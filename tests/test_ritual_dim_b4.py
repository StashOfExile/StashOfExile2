"""B-4, a player on 3.4.12, 23 Dec 2026: the Ritual window left items without a price, among them an Omen of Sinistral
Annulment. In the player's picture that omen was already deferred, which the game draws gray, and the color compare
missed it. The color check also took a dim reward for an empty cell. Neither said anything.

No game picture is here: the items are drawn shapes, in a drawn window, as in tests/test_favours_gate.py.

    python3.12 -m unittest tests.test_ritual_dim_b4"""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
import test_favours_gate as TG  # noqa: E402

from soe2 import favours as FV, favours_page as FP, gameart as GA, wealth  # noqa: E402

NAMES = [f"Omen {i}" for i in range(12)]
AT = {(i % 4, i // 4): n for i, n in enumerate(NAMES)}                  # (row, column) -> the reward


def art(i):
    """A 70 px cell with its own shapes and colors on a dark blue backing, BGR."""
    rnd = np.random.RandomState(100 + i)
    im = Image.new("RGB", (70, 70), (6, 8, 40))
    d = ImageDraw.Draw(im)
    for _ in range(7):
        x, y = rnd.randint(12, 40, 2)
        w, h = rnd.randint(9, 24, 2)
        col = tuple(int(v) for v in rnd.randint(60, 255, 3))
        (d.ellipse if rnd.rand() < .5 else d.rectangle)((x, y, x + w, y + h), fill=col)
    return np.asarray(im)[:, :, ::-1].copy()


def refs(skip=()):
    r = FV.Refs()
    r.looks = GA.Looks(top=FV.TOP)
    for i, n in enumerate(NAMES):
        if n not in skip:
            r.looks.add(n, art(i))
    return r


def window(light, number=False):
    pic = TG.frame((2560, 1440), "plain" if "plain" in TG.SV.LOOKS else next(iter(TG.SV.LOOKS)))
    for (r, c), n in AT.items():
        cell = Image.fromarray(np.clip(art(NAMES.index(n)) * light, 0, 255).astype(np.uint8)[:, :, ::-1])
        if number:
            ImageDraw.Draw(cell).rectangle((9, 8, 13, 21), fill=(255, 255, 255))         # a stack number's "1"
        pic.paste(cell.crop((2, 2, 68, 68)), (FV.GRID_AT[0] + c * 70 + 2, FV.GRID_AT[1] + r * 70 + 2))
    return pic


class Reading(TG.Press):
    def read(self, light, refs_=None, number=False):
        TG.App.fv_refs = refs_ or refs()
        self.addCleanup(setattr, TG.App, "fv_refs", FV.Refs())
        return self.press(window(light, number), TG.words((), title=True))

    def named(self, res):
        return {(x["r"], x["c"]): x["name"] for x in res["rows"] if x.get("name")}

    def test_every_reward_is_named_bright_or_dim(self):
        for light in (1.0, 0.6, 0.45, 0.35, 0.25):
            self.assertEqual(self.named(self.read(light)), AT, light)

    def test_the_color_check_alone_misses_dim_ones(self):
        """The cause, so the test fails again if the second look goes."""
        img = np.asarray(window(0.3).convert("RGB"))[:, :, ::-1]
        self.assertLess(len(FV.occupied(img, (*FV.GRID_AT, 70.0))), len(AT))

    def test_an_empty_window_names_nothing(self):
        TG.App.fv_refs = refs()
        self.addCleanup(setattr, TG.App, "fv_refs", FV.Refs())
        for look in TG.SV.LOOKS:
            res = self.press(TG.frame((2560, 1440), look), TG.words((), title=True))
            self.assertEqual(self.named(res), {}, look)

    def test_a_reward_no_picture_names_is_said(self):
        res = self.read(1.0, refs(skip=("Omen 3",)), number=True)
        self.assertEqual([(x["r"], x["c"]) for x in res["rows"] if x.get("unread")], [(3, 0)])

    def gray(self, pairs=()):
        """The window with every reward deferred. pairs: pictures that differ in color only."""
        real = art
        def deferred(i):
            a = real(i).astype(np.float32)
            m = (np.abs(a - a[0, 0]).sum(-1, keepdims=True) > 0)
            return np.where(m, a.mean(-1, keepdims=True) * 0.6, a * 0.7).astype(np.uint8)
        with mock.patch(__name__ + ".art", deferred):
            pic = window(1.0)
        TG.App.fv_refs = refs()
        for a, b in pairs:                                                  # b looks like a, in other colors
            TG.App.fv_refs.looks.pictures[b] = TG.App.fv_refs.looks.pictures[a][:, :, ::-1].copy()
        self.addCleanup(setattr, TG.App, "fv_refs", FV.Refs())
        return self.press(pic, TG.words((), title=True))

    def test_a_deferred_reward_is_named_by_its_shape(self):
        self.assertEqual(self.named(self.gray()), AT)

    def test_two_that_differ_only_in_color_are_never_guessed(self):
        """Omen of Sinistral Erasure, 22 divines, and Omen of Resurgence are one shape."""
        res = self.gray(pairs=(("Omen 1", "Omen 2"),))
        got = next(x for x in res["rows"] if (x["r"], x["c"]) == (1, 0))
        self.assertIsNone(got["name"])
        self.assertEqual(sorted(got["maybe"]), ["Omen 1", "Omen 2"])

    def test_the_log_says_how_many_were_dim(self):
        self.read(0.3)
        self.assertTrue(any(" dim) - " in x for x in self.logs), self.logs[-1:])


class Tags(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def tags(self, rows, dear=()):
        page = FP.FavoursPage()
        page.root = self.root

        class Prices:
            def named(self, n):
                return {"Omen 1": 4.0}.get(n)
        with mock.patch.object(wealth, "WPRICES", Prices()), mock.patch.object(FV, "expensive", lambda *a: dict.fromkeys(dear)), \
                mock.patch("soe2.core.uniqueprice.lookup", lambda *a: None):
            page.ev_favours((0, 0, 2560, 1440), [dict(x, box=(100 + 90 * i, 100, 200, 70), score=.9) for i, x in enumerate(rows)])
        out = [w.winfo_children()[0].cget("text") for w in page.fv_wins or ()]
        page.favours_hide()
        return out

    def test_nothing_read_is_skipped(self):
        got = self.tags([{"name": "Omen 1"}, {"name": "Omen 2"}, {"name": None, "unread": True},
                         {"name": None, "maybe": ["Omen 1", "Omen 2"]}, {"name": None, "maybe": ["Omen 2"]}])
        self.assertTrue(got[0].startswith("★ "), got)
        self.assertEqual(got[1:3], ["no price", "? not read"])
        self.assertTrue(got[3].startswith("? check"), got)
        self.assertEqual(got[4], "no price")

    def test_only_a_dear_unique_keeps_its_star_without_a_price(self):
        rows = [{"name": "Headhunter", "belt": True}, {"name": "Bluetongue", "belt": True}]
        self.assertEqual(self.tags(rows, dear=("Headhunter",)), ["★ Headhunter", "no price"])


if __name__ == "__main__":
    unittest.main()
