"""A157 6 to 9, the price check card: a unique's lore is never a mod."""
import unittest

import test_pcpop_typing as TY

from soe2 import gear
from soe2.ovcard import band, tokens

HEAD = """Item Class: Body Armours
Rarity: Unique
The Wanderer
Leather Vest
--------
Evasion Rating: 30
--------
Requires: Level 1
--------
Sockets: S
--------
Item Level: 81
--------
{rune}28% increased Armour, Evasion and Energy Shield (rune)
--------
"""
MODS = ("+117(100-150) to Ailment Threshold", "20% increased Experience gain", "1% reduced Experience gained per 5 Player levels",
        "Ignore all Movement Penalties from Armour", "You cannot increase the Rarity of Items found", "Wayfarer")
LORE = """--------
"See how men of small ambition cling to the borders of
their parchment? The uncharted beyond \u2013 that is where
you will find me, drawing new edges to the world."
- Serle, c. 399 BIC
"""


def copy(advanced):
    lines = "\n".join((("{ Unique Modifier }\n" if advanced else "") + m) for m in MODS)
    return HEAD.replace("{rune}", "") + lines + "\n" + LORE


class Lore(unittest.TestCase):
    def texts(self, copied):
        return [m["text"] for m in gear.parse_gear(copied)["mods"]]

    def test_the_wanderers_lore_is_no_mod(self):
        for advanced in (True, False):
            got = self.texts(copy(advanced))
            self.assertFalse([t for t in got if "Serle" in t or "parchment" in t or "ambition" in t or "edges" in t], got)
            for part in ("Ailment Threshold", "Experience gain", "Movement Penalties", "Wayfarer", "Energy Shield"):
                self.assertTrue(any(part in t for t in got), (part, got))

    def test_lore_after_a_corruption_or_a_note(self):
        for tail in ("--------\nCorrupted\n", "--------\nNote: ~price 8 divine\n"):
            self.assertFalse([t for t in self.texts(copy(True) + tail) if "Serle" in t])

    def test_a_granted_skill_is_a_mod(self):
        """It has no header of its own, also not in an advanced copy."""
        for skill in ("Grants Skill: Level 20 Unheard Of Mount", "Grants Skill: Raise Shield"):
            for advanced in (True, False):
                got = self.texts(copy(advanced).replace("--------\n" + ("{ Unique Modifier }\n" if advanced else "") + "+117",
                                                        f"--------\n{skill}\n--------\n" + ("{ Unique Modifier }\n" if advanced else "") + "+117"))
                self.assertTrue(any(skill in t for t in got), (skill, advanced, got))

    def test_a_mod_the_app_does_not_know_stays(self):
        got = self.texts(copy(True).replace("Wayfarer", "Gain 5 Unheard Of Things per 3 Steps"))
        self.assertTrue(any("Unheard" in t for t in got), got)


class Look(unittest.TestCase):
    """Item 9, owner: the title band's look carried on to the whole card, close to the trade site's."""
    setUpClass = classmethod(TY.Typing.setUpClass.__func__)
    tearDownClass = classmethod(TY.Typing.tearDownClass.__func__)

    def test_an_open_listing(self):
        from soe2.overlaywin import theme_palette
        row = {"amt": "1", "cur": "Aug", "price": "1 Aug", "when": "1 d ago", "flags": (), "name": "Cerulean Rawhide Belt of Refilling",
               "base": "Rawhide Belt", "rarity": "Magic", "props": ["Belt"], "req": "Requires: Level 26", "ilvl": 48, "quality": "",
               "mods": [("Has 1 Charm Slot", True, "implicit", ""), ("+56 to maximum Mana", True, "explicit", "P5"),
                        ("9% increased Flask Charges gained", False, "explicit", "S6")]}
        item = {"id": 9, "name": "X", "price": "1", "basis": "", "type_line": "", "type_meta": "", "mods": [], "flags": ()}
        card, cv = TY.bare_card(self.root, dict(theme_palette()), item, [row])
        self.addCleanup(cv.destroy)
        at, ink = {}, {}
        for i, t in TY.canvas_texts(cv):
            x0, y0, x1, _y1 = cv.bbox(i) or (0, 0, 0, 0)
            at[t], ink[t] = ((x0 + x1) / 2, y0, x0), cv.itemcget(i, "fill")
        order = ["Belt", "48", "26", "\u2713 Has 1 Charm Slot", "\u2713 +56 to maximum Mana", "9% increased Flask Charges gained",
                 "\u2713 Can be modified", "1 Aug"]
        ys = [at[t][1] for t in order]
        self.assertEqual(ys, sorted(ys), "class, numbers, implicits, mods, whether it can be modified, the price at the foot")
        mid = at["Belt"][0]
        for t in (order[0], *order[3:]):
            self.assertLess(abs(at[t][0] - mid), 3, t)
        self.assertLess(at["P5"][2], 40)
        self.assertEqual((ink["48"], ink["\u2713 +56 to maximum Mana"]), (tokens.VALUE, tokens.MOD))
        self.assertNotEqual(ink["P5"], ink["S6"], "P red, S blue")

    def test_a_uniques_band_is_its_own_color(self):
        """It was gray: the color was looked up under a name the theme never had."""
        self.assertEqual(set(tokens.RARITY), {"Unique", "Rare", "Magic"})
        r, g, b = (int(band.readable(tokens.RARITY["Unique"])[i:i + 2], 16) for i in (1, 3, 5))
        self.assertGreater(r - b, 60)
        p, _rec, _t = TY.Typing.card(self, "unique_ring" if "unique_ring" in TY.ITEMS else next(
            k for k in TY.ITEMS if k.startswith("unique")))
        self.assertEqual(p.pp_card.refs["_bands"]["titleband"][0], tokens.RARITY["Unique"])


if __name__ == "__main__":
    unittest.main()
