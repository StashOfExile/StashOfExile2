"""A153, 24 Dec 2026, owner: what fixed Expedition on dim, tinted and very bright screens is in every screen read: a
color, light or edge test only hints, and a second look at the same press's picture decides. Expedition, Island
Rumors, Desecration, Favours and Top Up have their own test files; this one holds Scan stash's Kalguuran Runes page,
Vaal Lens' board, the tooltips under the mouse and the Trial of the Sekhemas. The screens are drawn, no game art.

    python3 tests/run_each.py test_a153_gates"""
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-a153g-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
try:
    import cv2  # noqa: F401 - the stash reader needs OpenCV
    import numpy as np
except ImportError:                    # pragma: no cover
    np = None
from PIL import Image, ImageDraw, ImageEnhance  # noqa: E402

from soe2 import hover_page as HP, sekhemas as SK, stashread as S  # noqa: E402
from soe2.core import board_gate, sekhemas_gate, stash_gate, tip_gate  # noqa: E402
from soe2.stashlayouts import PANEL, TABS  # noqa: E402
from tests import screenvariants as SV  # noqa: E402

HD, WIDE = (1920, 1080), (3440, 1440)
MORE = "socketables_more"
HARD = dict(SV.LOOKS, **{"brightness 0.3": lambda i: ImageEnhance.Brightness(i).enhance(0.3),
                         "gamma 2": lambda i: SV._gamma(i, 2.0),
                         "strong tint": lambda i: SV._tint(i, (0.75, 1.0, 1.25))})


def bgr(img):
    return np.ascontiguousarray(np.asarray(img)[:, :, ::-1])


def grain(img, seed=5):
    a = np.asarray(img).astype(np.int16)
    return Image.fromarray(np.clip(a + np.random.default_rng(seed).integers(-9, 10, a.shape[:2] + (1,)), 0, 255)
                           .astype(np.uint8))


@unittest.skipIf(np is None, "OpenCV is missing")
class KalguuranRunes(unittest.TestCase):
    """The player's screen: 15 held slots on 1.0's page, called the Runes page."""
    HELD = (3, 8, 16, 17, 18, 20, 21, 22, 24, 25, 28, 37, 38, 48, 58)

    def page(self, look):
        img = SV.ground(HD)
        k = HD[1] / 1440.0
        d = ImageDraw.Draw(img)
        ox, oy = 22 * k, 215 * k
        d.rectangle((ox, oy, ox + PANEL * k, oy + PANEL * k), fill=(52, 56, 58))
        for x, y, w, h in TABS[MORE]["marks"]:
            d.rectangle((ox + x * k, oy + y * k, ox + (x + w) * k, oy + (y + h) * k), fill=(60, 52, 38), outline=(120, 100, 70))
        for i, (_n, (x, y, w, h)) in enumerate(TABS[MORE]["slots"]):
            d.rectangle((ox + x * k, oy + y * k, ox + (x + w) * k, oy + (y + h) * k),
                        fill=(16, 16, 74) if i in self.HELD else (20, 19, 18), outline=(120, 96, 60), width=2)
        return bgr(SV.LOOKS[look](img))

    def test_its_page_and_its_held_slots_on_every_look(self):
        for look in SV.LOOKS:
            with self.subTest(look):
                pic = self.page(look)
                spot = S.locate(pic, HD[1])
                self.assertEqual(spot["tab"], MORE)
                self.assertGreater(spot["weighed"] - spot["scores"]["socketables_runes"], .03, "never a close call")
                pic, k = stash_gate.even(pic, spot), spot["k"]
                held = [i for i, (_n, (x, y, w, h)) in enumerate(TABS[MORE]["slots"]) if S.filled(
                    pic, (spot["x"] + round(x * k), spot["y"] + round(y * k), round(w * k), round(h * k)))]
                self.assertEqual(held, list(self.HELD))

    def test_1_0s_rows(self):
        rows = {}
        for n, (_x, y, _w, _h) in TABS[MORE]["slots"]:
            rows.setdefault(y, []).append(n)
        self.assertEqual([len(r) for _y, r in sorted(rows.items())], [9, 8, 9, 7, 9, 4, 7, 8])


class Names(unittest.TestCase):
    # pages nobody has shown us on 1.0 yet
    WAITING = re.compile(r"^(Legacy of |Perfect |Blank |(Lesser |Greater )?Tempered Rune$|Soul Core of Vizoma$)")

    def test_every_slots_item_is_in_the_game_and_no_new_one_is_missed(self):
        with open(os.path.join(ROOT, "data", "gamedb.json"), encoding="utf-8") as f:
            rows = json.load(f)["rows"]
        game = {r["name"] for r in rows}
        for tab in (t for t in TABS if t.startswith("socketables")):
            self.assertEqual([n for n, _r in TABS[tab]["slots"] if n not in game], [], tab)
        have = {n for t in TABS.values() for n, _r in t["slots"]}
        new = [r["name"] for r in rows if r.get("class") == "Rune" and r["name"] not in have and not self.WAITING.match(r["name"])
               and "Vision Rune" not in r["name"]]             # (no slot on the page since 1.0: A157 picture 04)
        self.assertEqual(new, [], "a rune with no slot: a stash page changed, its layout needs a new look")


@unittest.skipIf(np is None, "numpy is missing")
class VaalLensBoard(unittest.TestCase):
    def board(self, size=HD):
        from soe2 import vaallens as V
        img = SV.ground((2560, 1440))
        d = ImageDraw.Draw(img)
        for n, c in enumerate(V.CELLS):
            if n % 3 == 0 or c == V.ATZIRI:
                x, y = V.xy(*c)
                p = [(x, y - 48), (x + 56, y), (x, y + 48), (x - 56, y)]
                d.polygon(p, fill=(24, 22, 24))
                d.line(p + p[:1], fill=(176, 132, 78), width=5)
        img = grain(img).resize((round(size[1] * 16 / 9), size[1]))
        out = SV.ground(size)
        out.paste(img, ((size[0] - img.width) // 2, 0))
        return out

    def test_every_look(self):
        from soe2 import vaallens as V
        open_, none = self.board(), grain(SV.ground(HD))
        for look, f in HARD.items():
            with self.subTest(look):
                self.assertTrue(V.seen(board_gate.read(f(open_))))
                self.assertFalse(V.seen(board_gate.read(f(none))))


@unittest.skipIf(np is None, "numpy is missing")
class Tooltip(unittest.TestCase):
    def cut(self, tip=True, size=(900, 700), game_h=1080):
        img = SV.ground(size)
        if tip:
            d = ImageDraw.Draw(img)
            x, y, w, h = 200, 200, int(game_h * .42), int(game_h * .12)
            d.rectangle((x, y, x + w, y + h), fill=(8, 8, 8))
            for yy in (y, y + int(h * .35), y + h - 3):
                d.rectangle((x, yy, x + w, yy + 2), fill=(96, 80, 52))
        return img

    def test_every_look(self):
        for look, f in dict(HARD, faint=lambda i: i.point(lambda v: 90 + int(v * .12))).items():
            with self.subTest(look):
                self.assertTrue(tip_gate.tooltip(f(self.cut()), 1080, "Map Boss"))
                self.assertIsNone(tip_gate.tooltip(f(self.cut(tip=False)), 1080, "Map Boss"))

    def test_a_faint_one_needs_the_second_look(self):
        faint = self.cut().point(lambda v: 90 + int(v * .12))
        self.assertIsNone(HP.find_tooltip(np.asarray(faint), 1080))
        self.assertTrue(tip_gate.tooltip(faint, 1080, "Map Boss"))


@unittest.skipIf(np is None, "numpy is missing")
class Sekhemas(unittest.TestCase):
    def trial(self, size):
        img = SV.ground(size)
        w, h = size
        for p in SK.data()["frame"]["parts"].values():
            box = SK.part_box(p["box"], w, h)
            tpl = np.asarray(p["tpl"], np.float32).reshape(p["size"][1], p["size"][0])
            part = Image.fromarray(np.clip(tpl, 0, 255).astype(np.uint8)).convert("RGB")
            img.paste(part.resize((box[2] - box[0], box[3] - box[1]), Image.BICUBIC), box[:2])
        return img

    def test_every_look(self):
        for size in (HD, WIDE):
            open_, none = self.trial(size), SV.ground(size)
            for look, f in HARD.items():
                with self.subTest(look, size=size):
                    self.assertTrue(sekhemas_gate.look(f(open_), (), lambda: [])[0]["open"])
                    self.assertFalse(sekhemas_gate.look(f(none), (), lambda: [])[0]["open"])

    def test_a_hovered_name_counts_without_the_frame(self):
        name = [("affliction", SK.data()["afflictions"][0])]
        seen, names = sekhemas_gate.look(SV.ground(HD), (), lambda: name)
        self.assertFalse(seen["open"])
        self.assertEqual(names, name)


class SekhemasNames(unittest.TestCase):
    def test_whole_words_only(self):
        got = lambda t: [e["name"] for _k, e in SK.hover_names([(t, None)])]  # noqa: E731
        self.assertEqual(got("Sandsworn Sandals"), [])
        for t in ("Worn Sandals", "WornSandals", "Affliction: Worn Sandals"):
            self.assertEqual(got(t), ["Worn Sandals"], t)


class EveryReader(unittest.TestCase):
    """Each file that takes the press's picture, and the gate it goes through. A new reader has to be named here."""
    GATE = {"remnant_page.py": "readgate.decide", "rumours_page.py": "rumours_card", "favours_page.py": "favours_gate",
            "topup_page.py": "topup_gate", "wellsouls_page.py": "well_window", "stashread.py": "stash_gate",
            "temple_page.py": "board_gate", "hover_page.py": "tip_gate", "mapboss_page.py": "tip_gate",
            "sekhemas_page.py": "sekhemas_gate", "look_page.py": None}      # (the press itself: it reads nothing)

    def test_named_and_gated(self):
        got = {}
        for base, _dirs, files in os.walk(os.path.join(ROOT, "soe2")):
            for name in files:
                if name.endswith(".py") and name != "screenread.py":
                    with open(os.path.join(base, name), encoding="utf-8") as f:
                        src = f.read()
                    if re.search(r"\bSR\.capture\(", src):
                        got[name] = src
        self.assertEqual(set(got), set(self.GATE))
        for name, gate in self.GATE.items():
            if gate:
                self.assertIn(gate, got[name], name)

    def test_no_gate_takes_a_picture(self):
        core = os.path.join(ROOT, "soe2", "core")
        for name in os.listdir(core):
            if name.endswith("_gate.py") or name in ("readgate.py", "well_window.py", "rumours_card.py"):
                with open(os.path.join(core, name), encoding="utf-8") as f:
                    self.assertNotRegex(f.read(), r"SR\.capture\(|ImageGrab|mss", name)


if __name__ == "__main__":
    unittest.main()
