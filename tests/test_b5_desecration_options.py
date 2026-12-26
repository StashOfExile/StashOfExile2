"""B-5, 24 Dec 2026: the Desecration Helper knows every option the Well of Souls can offer on gear, traps and
waystones. Trap weapons and waystones had no item type, a range that counts down never matched, and an option with no
number had no answer: each showed "not a known roll"."""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import wellsouls as W  # noqa: E402


def shipped():
    with open(os.path.join(ROOT, "data", "tierdata.json"), encoding="utf-8") as f:
        return json.load(f)


class Options(unittest.TestCase):
    def setUp(self):
        old = dict(W._DATA)
        W._DATA.clear()
        W._DATA["d"] = self.d = shipped()
        self.addCleanup(lambda: (W._DATA.clear(), W._DATA.update(old)))

    def say(self, *texts):
        """The tags an open Well shows for these options, as WellSoulsPage.ws_read works them out."""
        cls = W.classes_for([W.resolve(t)[0] for t in texts])
        bases = [b for bs in cls.values() for b in bs]
        return [W.label(W.rate(t, bases)) for t in texts]

    def test_a_trap_weapon_gets_its_tiers(self):
        got = self.say("Traps have 20% Surpassing to Rearm", "Adds 8 to 12 Fire Damage", "+1 to Trap Limit")
        self.assertNotIn("not a known roll", got)
        self.assertTrue(got[1].startswith("T"), got)

    def test_a_waystone_gets_an_answer(self):
        self.assertEqual(self.say("Area contains 2 additional Abysses"), ["Abyss  2–3"])

    def test_a_range_that_counts_down(self):
        self.assertEqual(self.say("25% reduced Poison Duration on you"), ["Abyss  20–30"])

    def test_an_option_with_no_number(self):
        self.assertEqual(self.say("Corrupted Blood cannot be inflicted on you"), ["Abyss"])

    def test_every_option_has_an_answer(self):
        """Each desecrated mod in the data, at the low and the high end of its range."""
        bad = []
        for tpl, es in self.d["mods"].items():
            for e in es:
                tags = {t for t, w in e["s"] if w > 0}
                if not e.get("a") or not tags - set(W.LORDS):
                    continue
                for end in (0, 1):
                    vals, text = iter(e["r"]), tpl
                    while "#" in text:
                        text = text.replace("#", f"{next(vals)[end]:g}", 1)
                    r = W.rate(text, self.d["bases"])
                    if r is None or W.label(r) in ("?", "not a known roll"):
                        bad.append((e["id"], text))
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
