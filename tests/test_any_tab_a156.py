"""A156 5 to 7, Scan stash, any tab: grids found, items named by their picture, stack numbers, the tab with fixed slots, and
the box and price over each item. Every picture here is drawn by the test: no game art."""
import tkinter as tk
import unittest
from unittest import mock

import cv2
import numpy as np

from soe2 import anytab as AT
from soe2 import pricetags as PT
from soe2 import stashread as SR
from soe2 import stashscan_page as SP
from soe2.stashlayouts import TABS

NAVY = (41, 5, 5)


def art(seed, w=1, h=1):
    """An item's picture: colored blobs of its own on clear."""
    rng = np.random.default_rng(seed)
    im = np.zeros((h * 78, w * 78, 4), np.uint8)
    for _ in range(9 * w * h):
        c = tuple(int(v) for v in rng.integers(30, 165, 3)) + (255,)
        cv2.circle(im, (int(rng.integers(12, w * 78 - 12)), int(rng.integers(12, h * 78 - 12))), int(rng.integers(6, 18)), c, -1)
    return im


def put(img, pic, x, y, w, h):
    x, y, w, h = (int(round(v)) for v in (x, y, w, h))
    a = cv2.resize(pic, (w - 1, h - 1), interpolation=cv2.INTER_AREA).astype(np.float32)
    k = a[..., 3:] / 255
    img[y + 1:y + h, x + 1:x + w] = np.clip(a[..., :3] * k + np.array(NAVY) * (1 - k), 0, 255)


def number(img, text, x, y, k):
    """The game's own digit shapes (stashread's), white with a black edge."""
    x = int(round(x + 7 * k))
    y = int(round(y + 3 * k))
    for d in text:
        g = SR._glyphs()[d]
        g = cv2.resize(g, (max(3, round(g.shape[1] * k)), max(5, round(g.shape[0] * k))), interpolation=cv2.INTER_AREA)
        at = img[y:y + g.shape[0], x:x + g.shape[1]].astype(np.float32)
        m = np.clip(np.abs(g), 0, 1)[..., None]
        img[y:y + g.shape[0], x:x + g.shape[1]] = at * (1 - m) + np.where(g > 0, 255, 0)[..., None] * m
        x += g.shape[1] - round(2 * k)


def lines(img, x, y, cell, cols, rows):
    for i in range(cols + 1):
        px = int(round(x - 1 + i * cell))
        img[int(y):int(y + rows * cell), px:px + 1] = 75
    for i in range(rows + 1):
        py = int(round(y - 1 + i * cell))
        img[py:py + 1, int(x):int(x + cols * cell)] = 75


def game(stash=None, bag=True, chest=False):
    img = np.full((1440, 2560, 3), 14, np.uint8)
    if stash:
        n = {"quad": 24, "tab": 12}[stash]
        lines(img, 22.5, 168.5, 841.2 / n, n, n)
    if bag:
        lines(img, 1696, 788, 70.2, 12, 5)
    if chest:
        lines(img, 1376, 786, 70.2, 4, 5)
    return img


def pictures():
    p = AT.Pictures()
    for i, n in enumerate(("Orb A", "Orb B", "Orb C", "Orb D")):
        p.add([n], art(i))
    p.add(["Coat U"], art(50, 2, 3), 2, 3, unique=True)
    p.add(["Twin X", "Twin Y"], art(51, 2, 2), 2, 2, unique=True)
    return p


class Grids(unittest.TestCase):
    def test_which_grids_show(self):
        for stash, bag, chest in (("quad", True, False), ("tab", True, True), (None, True, True), ("tab", False, False), (None, False, False)):
            want = [k for k, on in ((stash, stash), ("bag", bag), ("chest", chest)) if on]
            self.assertEqual([g.kind for g in AT.grids(game(stash, bag, chest))], want)

    def test_the_titans_extra_inventory_is_4_by_5_between_stash_and_inventory(self):
        g = AT.grids(game(None, True, True))[-1]
        self.assertEqual((g.kind, g.cols, g.rows), ("chest", 4, 5))
        self.assertTrue(abs(g.x - 1376) <= 1 and abs(g.y - 786) <= 1, g)


class Names(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pics = pictures()

    def test_items_numbers_and_sizes(self):
        for stash, n in (("tab", 12), ("quad", 24)):
            img, cell = game(stash), 841.2 / n
            k = 1.0 if n == 12 else .8
            for i, count in ((0, "20"), (1, "7"), (2, "30")):
                x, y = 22.5 + i * cell, 168.5 + cell
                put(img, art(i), x, y, cell, cell)
                number(img, count, x, y, k)
            put(img, art(50, 2, 3), 22.5 + 5 * cell, 168.5 + 2 * cell, 2 * cell, 3 * cell)
            put(img, art(51, 2, 2), 22.5 + 8 * cell, 168.5 + 2 * cell, 2 * cell, 2 * cell)
            put(img, art(99, 2, 2), 22.5 + 8 * cell, 168.5 + 6 * cell, 2 * cell, 2 * cell)        # a rare: no picture of it
            g = AT.grids(img)[0]
            got = {(f.col, f.row): f for f in AT.read(img, g, self.pics)}
            self.assertEqual([(got[i, 1].name, got[i, 1].count) for i in range(3)], [("Orb A", 20), ("Orb B", 7), ("Orb C", 30)], stash)
            coat = got[5, 2]
            self.assertEqual((coat.name, coat.w, coat.h, coat.unique, coat.count), ("Coat U", 2, 3, True, None))
            self.assertIsNone(got[8, 2].name, "two uniques with one picture: ?, never a guess")
            self.assertNotIn((8, 6), got, "a rare shows nothing")
            self.assertEqual(len(got), 5)

    def test_a_number_it_cannot_read_is_never_a_one(self):
        img = game("tab")
        put(img, art(0), 22.5, 168.5, 70, 70)
        number(img, "17", 22.5, 168.5, 1.0)
        with mock.patch.object(AT, "count", lambda *a: None):
            self.assertEqual([f.count for f in AT.read(img, AT.grids(img)[0], self.pics)], [0])

    def test_no_pictures_yet(self):
        img = game("tab")
        put(img, art(0), 22.5, 168.5, 70, 70)
        self.assertEqual(AT.read(img, AT.grids(img)[0], AT.Pictures()), [])


class WhichTab(unittest.TestCase):
    """The tabs with fixed slots look alike by their frames, so what lies in the slots decides."""

    def draw(self, tab, seed_of):
        img = np.full((1440, 2560, 3), 14, np.uint8)
        for n, (x, y, w, h) in TABS[tab]["slots"]:
            cv2.rectangle(img, (20 + x, 168 + y), (20 + x + w, 168 + y + h), (90, 90, 90), 1)
            if w == h:
                put(img, art(seed_of(n)), 20 + x, 168 + y, w, h)
        return img

    def test_the_slots_decide(self):
        names = sorted({n for t in ("currency", "ritual", "breach") for n, _b in TABS[t]["slots"]})
        pics = AT.Pictures()
        for i, n in enumerate(names):
            pics.add([n], art(100 + i))
        for tab in ("currency", "ritual"):
            spot = SR._which_tab(self.draw(tab, lambda n: 100 + names.index(n)), pics)[1]
            self.assertEqual(spot and spot["tab"], tab)
        self.assertIsNone(SR._which_tab(self.draw("currency", lambda n: 5000 + names.index(n)), pics)[1], "other items: not sure")

    def test_nothing_open(self):
        res = SR.read_any(np.full((1440, 2560, 3), 14, np.uint8), pictures())
        self.assertEqual((res["ok"], res["why"]), (False, SR.NOT_FOUND))


class Looks(unittest.TestCase):
    def test_colors_by_item(self):
        ex = .003
        for name, each, unique, want in (
                ("Divine Orb", 1, False, "top"), ("Exalted Orb", ex, False, "orange"), ("Chaos Orb", .05, False, "chaos"),
                ("Orb of Augmentation", 1e-5, False, "common"), ("Breach Splinter", .001, False, "splinter"),
                ("Uncut Skill Gem (Level 19)", .1, False, "gem"), ("Breach Tablet", .1, False, "tablet"),
                ("Waystone (Tier 15)", None, False, "waystone"), ("Some Omen", 3, False, "top"), ("A Coat", 5, True, "top"),
                ("A Coat", .1, True, "unique"), ("A Coat", .001, True, "unique_low"), ("Some Omen", None, False, "unsure")):
            self.assertEqual(PT.look(name, each, unique, ex), want, name)

    def test_words_are_readable_on_every_color(self):
        def lum(c):
            v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
            return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
        for kind, (fill, ink, _line) in PT.LOOKS.items():
            a, b = sorted((lum(fill), lum(ink)), reverse=True)
            self.assertGreaterEqual((a + .05) / (b + .05), 4.5, kind)


class Page(SP.StashScanPage):
    def __init__(self, root):
        self.root, self.ss, self.said = root, None, []

    def look_key_set(self):
        return True

    def look_key_label(self):
        return "Ctrl+Shift+R"

    def look_key_vk(self):
        return 0x52

    def _w_tell(self, text, kind="error"):
        self.told = text

    def update_mouse_watch(self):
        pass

    def on_ui(self, fn):
        fn()

    def run_bg(self, work, done):
        done(work())


class Flow(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(str(e))
        self.addCleanup(self.root.destroy)
        from soe2 import wealth
        from soe2.core import uniqueprice
        price = {"Orb A": 1.0, "Orb B": .5}
        for p in (mock.patch.object(wealth.WPRICES, "named", lambda n, league=None: price.get(n)),
                  mock.patch.object(wealth.WPRICES, "parts", None, create=True),
                  mock.patch.object(uniqueprice, "lookup", lambda _w, n: {"div": 2.0} if n == "Coat U" else None),
                  mock.patch("soe2.alerts_page.game_rect", lambda *a: (0, 0, 1280, 720)),
                  mock.patch.object(SP, "save_json", lambda *a: None)):
            p.start()
            self.addCleanup(p.stop)
        self.p = Page(self.root)
        self.p.stash_scan_start()
        self.addCleanup(self.p.stash_scan_cancel)

    def found(self, kind, *items):
        return kind, [AT.Found(kind, i, 0, 1, 1, n, q, u, (i * 40, 10, 38, 38)) for i, (n, q, u) in enumerate(items)]

    def test_a_click_only_gets_it_ready(self):
        self.assertTrue(self.p.ss["armed"])
        self.assertEqual(self.p.stash_scan_words(), ("Open any tab, then press Ctrl+Shift+R", "", "0 tabs read"))

    def test_tabs_in_any_order_add_up_and_a_second_read_replaces(self):
        read = self.p.ev_stash_scan_done
        one = self.found("quad", ("Orb A", 3, False), ("Orb B", 0, False), ("Coat U", None, True), (None, None, False))
        read({"ok": True, "grids": [one, self.found("bag", ("Orb B", 2, False))], "tab": None})
        main, detail, right = self.p.stash_scan_words()
        self.assertTrue(main.startswith("This tab ≈ 5"), main)
        self.assertIn("2 of 4 items have a price", detail)
        self.assertTrue(right.startswith("1 tab read, ≈ 5"), right)
        self.assertEqual(self.p.ss["got"], {"quad 1": [("Orb A", 3)], "bag": [("Orb B", 2)]})
        self.assertEqual(self.p.ss["unread"]["quad 1"], ["Orb B"], "a number it can't read is yours to type")
        read({"ok": True, "grids": [one], "tab": None})
        self.assertTrue(self.p.stash_scan_words()[2].startswith("1 tab read"), "the same tab again")
        read({"ok": True, "grids": [self.found("tab", ("Orb B", 4, False))], "tab": None})
        self.assertTrue(self.p.stash_scan_words()[2].startswith("2 tabs read, ≈ 7"))

    def test_prices_go_on_the_next_key_or_click(self):
        self.p.ev_stash_scan_done({"ok": True, "grids": [self.found("tab", ("Orb A", 1, False))], "tab": None})
        self.assertTrue(self.p.ss_tags)
        self.p.stash_scan_moved()
        self.assertIsNone(self.p.ss_tags)

    def test_a_few_in_the_inventory_never_replace_the_count_of_their_own_tab(self):
        from soe2.wealth import WEALTH
        a, b = (TABS["currency"]["slots"][i][0] for i in (0, 1))
        ss = {"got": {"bag": [(a, 5), (b, 50), ("Orb A", 1)]}, "unread": {}}
        with mock.patch.object(WEALTH, "holdings", {a: {"qty": 3000}, b: {"qty": 20}, "Orb A": {"qty": 9}}):
            self.assertEqual(SP.own_tab_unread(ss), {a})
            ss["got"]["currency"] = [(a, 100)]
            self.assertEqual(SP.own_tab_unread(ss), set(), "its own tab was read: the new sum counts")

    def test_not_found_and_pictures_still_loading(self):
        self.p.ev_stash_scan_done({"ok": False, "why": SR.NOT_FOUND})
        self.assertEqual(self.p.stash_scan_words()[0], SP.LOADING)
        self.p.ss_pics = (pictures(), None, [])
        self.p.ev_stash_scan_done({"ok": False, "why": SR.NOT_FOUND})
        self.assertEqual(self.p.stash_scan_words()[0], SR.NOT_FOUND)


if __name__ == "__main__":
    unittest.main()
