"""A30 D: the AI Slop Dark and AI Slop Light packs. Each stands alone, sits in its own Dark or Light group, sets every
key the default pack sets, and keeps text, muted text, the accent and the borders readable on every surface."""
import json
import os
import unittest

from soe2 import themes as T

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKS = {"ai_slop_dark": ("AI Slop Dark", False), "ai_slop_light": ("AI Slop Light", True)}
SURFACES = ("chassis", "surface", "surface_raised", "surface_sunken", "surface_high", "stripe", "hover")
TEXT = ("text", "text_muted", "text_strong", "accent", "accent_2", "link")


def _raw(tid):
    with open(os.path.join(ROOT, "themes", tid + ".json"), encoding="utf-8") as f:
        return json.load(f)


def _lum(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class SlopPacks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packs = T.load_packs([os.path.join(ROOT, "themes")])

    def test_names_and_group(self):
        for tid, (name, light) in PACKS.items():
            t = self.packs[tid]
            self.assertEqual(t.name, name)
            self.assertIs(t.light, light, tid)

    def test_standalone_with_every_default_key(self):
        base = _raw(T.DEFAULT)
        for tid in PACKS:
            d = _raw(tid)
            self.assertNotIn("extends", d, tid)
            self.assertEqual(d["id"], tid)
            for k in base:
                self.assertIn(k, d, f"{tid}: {k}")
            for k in base["colors"]:
                self.assertTrue(T.is_hex(d["colors"].get(k)), f"{tid}: colors.{k}")
            for kind in base["bars"]:
                self.assertIn(kind, d["bars"], f"{tid}: bars.{kind}")
            for kind in base["buttons"]:
                self.assertIn(kind, d["buttons"], f"{tid}: buttons.{kind}")
            self.assertEqual(T.box_look(self.packs[tid])["shape"], "round", tid)

    def test_text_on_every_surface(self):
        for tid in PACKS:
            t = self.packs[tid]
            for s in SURFACES:
                for fg in TEXT:
                    r = ratio(t.c(fg), t.c(s))
                    self.assertGreaterEqual(r, 4.5, f"{tid}: {fg} on {s} is {r:.2f}")
            r = ratio(t.c("selection_text"), t.c("selection"))
            self.assertGreaterEqual(r, 4.5, f"{tid}: selected row {r:.2f}")
            for kind in ("title", "title_off", "section"):
                spec = t.part("bars", kind)
                for at in (0.0, 1.0):
                    r = ratio(t.c(spec["text"]), T.grad_at(t.grad(spec["fill"]), at))
                    self.assertGreaterEqual(r, 4.5, f"{tid}: {kind} bar text {r:.2f}")

    def test_borders_show(self):
        for tid in PACKS:
            t = self.packs[tid]
            for s in ("surface", "surface_raised", "surface_sunken"):
                for b in ("border", "border_light"):
                    r = ratio(t.c(b), t.c(s))
                    self.assertGreaterEqual(r, 1.5, f"{tid}: {b} on {s} is {r:.2f}")

    def test_status_and_tier_roles_read(self):
        for tid in PACKS:
            t = self.packs[tid]
            for fg in ("good", "warn", "bad", "money", "purple", "orange", "magic", "rare"):
                for s in ("surface", "surface_raised"):
                    r = ratio(t.c(fg), t.c(s))
                    self.assertGreaterEqual(r, 4.5, f"{tid}: {fg} on {s} is {r:.2f}")
            tiers = [t.c(k) for k in ("money", "orange", "link", "text", "text_muted")]
            self.assertEqual(len(set(tiers)), len(tiers), tid)


if __name__ == "__main__":
    unittest.main()
