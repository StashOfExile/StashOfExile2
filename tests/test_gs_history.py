"""r223 owner: Game Search Compare shows each unique as it was at the patch picked. Ingenuity at Early Access had
"(40-80)% increased bonuses gained from Equipped Rings", not the per ring lines 0.2.0 brought; the newest patch keeps
its implicit lines; a range that crosses zero, "(-20-20)% reduced", is one line, not an added and a removed pair."""
import copy
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2 import gamesnap  # noqa: E402
from soe2.core import ninjamods, patchdiff  # noqa: E402
import build_snapshot as BS  # noqa: E402

SNAPS = os.path.join(ROOT, "snapshots")
ROW = {"n": "Ingenuity", "g": "Unique Items"}
RINGS = "(40-80)% increased bonuses gained from Equipped Rings"
FLASK = "20% of Flask Recovery applied Instantly"
CROSS = "(-20-20)% reduced Charm Charges gained"

# Path of Building's block, 20 Dec 2026: game versions as "Version:" with {version:N} on each line
INGENUITY = """
Ingenuity
Utility Belt
Source: Drops from unique{The King in the Mists} in normal{Crux of Nothingness}
Version: Pre 0.2.0
Version: Pre 0.2.0F
Version: Pre 1.0.0
Version: Current
Implicits: 4
{version:1,2}{tags:charm}Has 1 Charm Slot
{version:3}{tags:charm}Has (1-3) Charm Slot
{version:4}{tags:charm}Has (1-2) Charm Slot
20% of Flask Recovery applied Instantly
{version:2}{tags:charm}Has +(1-2) Charm Slot
{version:2,3,4}{tags:charm}(-20-20)% reduced Charm Charges gained
{version:2,3,4}{tags:charm}(-10-10)% reduced Charm Charges used
{version:2,3,4}(20-30)% increased bonuses gained from left Equipped Ring
{version:2,3,4}(20-30)% increased bonuses gained from right Equipped Ring
{version:1}(40-80)% increased bonuses gained from Equipped Rings
"""

TWO_LINES = """
Widow's Reign
Rusted Greathelm
Variant: Pre 0.4.0
Variant: Current
{variant:2}Life that would be lost by taking Damage is instead Reserved
{variant:2}until you take no Damage to Life for 3 seconds
{variant:1}+(30-40) to maximum Life
"""


class Builder(unittest.TestCase):
    def test_version_lines(self):
        v = BS.unique_versions(INGENUITY)
        self.assertEqual(list(v), ["Pre 0.2.0", "Pre 0.2.0F", "Pre 1.0.0", "Current"])
        self.assertEqual(v["Pre 0.2.0"], ["Has 1 Charm Slot", FLASK, RINGS])
        self.assertEqual(v["Current"][:2], ["Has (1-2) Charm Slot", FLASK])
        self.assertNotIn("Source", " ".join(sum(v.values(), [])))

    def test_version_lines_before_the_base(self):
        v = BS.unique_versions("Oaksworn\nVersion: Pre 0.2.0\nVersion: Current\nSigil Crest Shield\nImplicits: 0\n"
                               "{version:1}+50 to Spirit\n{version:2}50% increased Life Regeneration rate")
        self.assertEqual(v, {"Pre 0.2.0": ["+50 to Spirit"], "Current": ["50% increased Life Regeneration rate"]})

    def test_a_mod_on_two_lines_is_one_line(self):
        v = BS.unique_versions(TWO_LINES)
        self.assertEqual(v["Current"], ["Life that would be lost by taking Damage is instead Reserved until you take "
                                        "no Damage to Life for 3 seconds"])

    def test_hotfix_versions_are_their_own_patch(self):
        u = {"versions": BS.unique_versions(INGENUITY)}
        self.assertEqual(patchdiff.pre_patch("Pre 0.2.0F"), "0.2.0f")
        at_01 = patchdiff.unique_lines_at(u, "0.1.0", "1.0.0.2.4")
        self.assertIn(RINGS, at_01)
        self.assertFalse([x for x in at_01 if "left Equipped" in x or "right Equipped" in x])
        self.assertIn("Has +(1-2) Charm Slot", patchdiff.unique_lines_at(u, "0.2.0", "1.0.0.2.4"))
        self.assertIn("Has (1-3) Charm Slot", patchdiff.unique_lines_at(u, "0.4.0", "1.0.0.2.4"))


class Shipped(unittest.TestCase):
    def setUp(self):
        gamesnap.reset()
        self.addCleanup(gamesnap.reset)

    def test_ingenuity_at_early_access(self):
        got = gamesnap.lines_at(ROW, "0.1.0", SNAPS)
        self.assertIn(RINGS, got)
        self.assertIn(FLASK, got)
        self.assertFalse([x for x in got if "left Equipped" in x or "right Equipped" in x], got)

    def test_newest_keeps_its_implicits_with_poe_ninja_mods(self):
        newest = gamesnap.versions(SNAPS)[-1]
        snap = copy.deepcopy(gamesnap.load(newest, SNAPS))
        seen = {"Ingenuity": {"implicit": [FLASK], "explicit": [
            "(1-20)% increased Charm Charges gained", "(1-20)% reduced Charm Charges gained",
            "(1-10)% increased Charm Charges used", "(1-10)% reduced Charm Charges used",
            "(20-30)% increased bonuses gained from left Equipped Ring",
            "(20-30)% increased bonuses gained from right Equipped Ring"]}}
        ninjamods.overlay(snap["uniques"], seen, snap.get("mods"))
        got = patchdiff.unique_lines_at(snap["uniques"]["Ingenuity"], newest, newest)
        self.assertIn(FLASK, got)
        self.assertEqual(got.count(CROSS), 1, got)
        self.assertFalse([x for x in got if x.startswith("(1-20)%")], got)

    def test_every_old_patch_shows_its_own_lines(self):
        """No unique shows, at an old patch, a line its Path of Building history has only after that patch."""
        vs = gamesnap.versions(SNAPS)
        newest = gamesnap.load(vs[-1], SNAPS)
        wrong = []
        for p in gamesnap.patch_list(SNAPS):
            at = next(v for v in vs if gamesnap._vkey(v) >= gamesnap._vkey(p))
            for name, u in (newest.get("uniques") or {}).items():
                vers = u.get("versions") or {}
                if "Current" not in vers:                  # choices the item rolls, not a history
                    continue
                pres = {patchdiff.pre_patch(k): k for k in vers if patchdiff.pre_patch(k)}
                later = [x for x in pres if gamesnap._vkey(p) < gamesnap._vkey(x) <= gamesnap._vkey(at)]
                if p == at or not later:
                    continue
                want = vers[pres[min(later, key=gamesnap._vkey)]]
                got = gamesnap.lines_at({"n": name, "g": "Unique Items"}, p, SNAPS)
                if got != want:
                    wrong.append((name, p))
        self.assertEqual(wrong, [])


class Pairing(unittest.TestCase):
    def test_a_range_across_zero_and_its_split_form_pair(self):
        rows = patchdiff.align([CROSS], ["(1-20)% increased Charm Charges gained"])
        self.assertEqual([r[0] for r in rows], ["changed"])
        got = gamesnap.pair(["(1-20)% reduced Charm Charges gained"], [CROSS])
        self.assertEqual([r[0] for r in got], ["changed"])

    def test_increased_against_reduced_is_one_change(self):
        rows = patchdiff.align(["10% increased Mana Cost"], ["10% reduced Mana Cost"])
        self.assertEqual(rows, [("changed", "10% increased Mana Cost", "10% reduced Mana Cost")])

    def test_poe_ninja_roll_is_held_by_its_own_range(self):
        self.assertTrue(ninjamods.holds(CROSS, "(1-20)% increased Charm Charges gained"))
        self.assertTrue(ninjamods.holds(CROSS, "(5-20)% reduced Charm Charges gained"))
        self.assertFalse(ninjamods.holds("10% reduced Mana Cost", "10% increased Mana Cost"))
        self.assertFalse(ninjamods.holds("+5% to all Maximum Elemental Resistances",
                                         "-5% to all Maximum Elemental Resistances"))


if __name__ == "__main__":
    unittest.main()
