"""The Forge shows a finished weapon's numbers. weaponstats works them out the way the game does: each real copied
weapon in the fixtures comes out with the physical damage and critical hit chance the game showed, and attacks per
second within 0.01."""
import os
import re
import sys
import tempfile
import unittest

os.environ["HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp(prefix="soe2-ws-")      # the bundled game data
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2 import gamedata, gear  # noqa: E402
from soe2.core import weaponstats as WS  # noqa: E402


def real_weapons():
    with open(os.path.join(ROOT, "tests", "fixtures", "items_1_0_real.txt"), encoding="utf-8") as f:
        text = f.read()
    for block in re.split(r"^=== ", text, flags=re.M)[1:]:
        name, _, body = block.partition("\n")
        if "Physical Damage: " in body and "Rarity: Unique" not in body:
            yield name, body


def mod_lines(body):
    out, on = [], False
    for ln in body.splitlines():
        if ln.startswith("{"):
            on = "Prefix" in ln or "Suffix" in ln
        elif ln.startswith("--------"):
            on = False
        elif on:
            out.append(ln)
        elif ln.endswith(" (rune)"):
            out.append(ln[:-7])
    return out


class RealCopies(unittest.TestCase):
    def test_every_real_weapon(self):
        """Physical, Fire, Cold and Lightning Damage each as the game showed them, and damage per second counts
        the elements."""
        n = n_ele = 0
        for name, body in real_weapons():
            it = gear.parse_gear(body)
            base = ((gamedata.load().get("bases") or {}).get(it["base"]) or {}).get("weapon") if it else None
            if not base:
                continue
            q = re.search(r"Quality: \+(\d+)%", body)
            s = WS.stats(base, mod_lines(body), int(q.group(1)) if q else 0)
            pm = re.search(r"Physical Damage: (\d+)-(\d+)", body)
            self.assertEqual(s["phys"], (int(pm.group(1)), int(pm.group(2))), name)
            cm = re.search(r"Critical Hit Chance: ([\d.]+)%", body)
            self.assertAlmostEqual(s["crit"], float(cm.group(1)), places=2, msg=name)
            am = re.search(r"Attacks per Second: ([\d.]+)", body)
            self.assertLessEqual(abs(s["aps"] - float(am.group(1))), 0.011, name)
            shown = {el: (int(a), int(b)) for el, a, b in
                     re.findall(r"^(Fire|Cold|Lightning) Damage: (\d+)-(\d+)", body, flags=re.M)}
            both = re.search(r"^Elemental Damage: (.+)$", body, flags=re.M)
            for a, b, el in re.findall(r"(\d+)-(\d+) \((fire|cold|lightning)\)", both.group(1) if both else ""):
                shown[el.title()] = (int(a), int(b))
            self.assertEqual(s["ele"], shown, name)
            if shown:
                n_ele += 1
                avg = lambda p: (p[0] + p[1]) / 2.0                         # noqa: E731
                want = (avg(s["phys"]) + sum(avg(v) for v in shown.values())) * s["aps"]
                self.assertLessEqual(abs(s["dps"] - want), 0.11, name)
            n += 1
        self.assertGreaterEqual(n, 40)
        self.assertGreaterEqual(n_ele, 15)

    def test_quality_multiplies_physical(self):
        base = {"phys": [10, 20], "aps": 1.5, "crit": 5.0}
        self.assertEqual(WS.stats(base, ["100% increased Physical Damage"], 20)["phys"], (24, 48))

    def test_a_split_base(self):
        crone = {"phys": [6, 13], "aps": 1.8, "crit": 17.0, "split": {"Cold": 25}}
        s = WS.stats(crone, [])
        self.assertEqual((s["phys"], s["ele"]["Cold"]), ((4, 9), (1, 3)))


    def test_a_base_with_its_own_lightning(self):
        """A quarterstaff that adds lightning damage of its own: the base's lightning, plus a mod's, in damage
        per second. A sample from the game data; no real copy of one in the fixtures yet."""
        staff = {"phys": [6, 23], "aps": 1.3495, "crit": 10.0, "ele": {"Lightning": [1, 35]}}
        s = WS.stats(staff, ["Adds 2 to 30 Lightning Damage"])
        self.assertEqual(s["ele"], {"Lightning": (3, 65)})
        self.assertEqual(s["dps"], round((14.5 + 34) * 1.35, 1))
        lines = dict(WS.card_lines(staff, []))
        self.assertEqual(lines["Lightning Damage"], "1-35")

    def test_two_elements_share_one_elemental_damage_line(self):
        """real_028: the game shows "Elemental Damage: 11-15 (fire), 1-24 (lightning)"."""
        knife = {"phys": [6, 13], "aps": 1.7, "crit": 14.0}
        lines = dict(WS.card_lines(knife, ["Adds 1 to 24 Lightning Damage", "Adds 11 to 15 Fire Damage"]))
        self.assertEqual(lines["Elemental Damage"], "11-15 fire, 1-24 lightning")
        self.assertNotIn("Fire Damage", lines)

    def test_a_base_with_no_physical_left_shows_no_physical_line(self):
        axe = {"phys": [53, 141], "aps": 1.2, "crit": 5.0, "split": {"Fire": 100}}
        lines = dict(WS.card_lines(axe, []))
        self.assertNotIn("Physical Damage", lines)
        self.assertEqual(lines["Fire Damage"], "53-141")

    def test_the_builder_reads_a_bases_own_lightning(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import build_gamebases as BG
        gd = {"bases": {"Crackling Quarterstaff": {"class": "quarterstaff"}}}
        items = {"x": {"name": "Crackling Quarterstaff", "implicits": ["StaffLightning1"],
                       "properties": {"physical_damage_min": 6, "physical_damage_max": 23, "attack_time": 741,
                                      "critical_strike_chance": 1000}}}
        mods = {"StaffLightning1": {"stats": [
            {"id": "local_weapon_implicit_hidden_added_minimum_lightning_damage", "min": 1, "max": 1},
            {"id": "local_weapon_implicit_hidden_added_maximum_lightning_damage", "min": 35, "max": 35}]}}
        self.assertEqual(BG.add_weapon_stats(gd, items, mods), 1)
        self.assertEqual(gd["bases"]["Crackling Quarterstaff"]["weapon"]["ele"], {"Lightning": [1, 35]})


class RealArmour(unittest.TestCase):
    """Every real copied armour piece in the fixtures: armour, evasion and energy shield exactly as the game showed."""
    SHOW = {"ar": r"^Armour: (\d+)", "ev": r"^Evasion Rating: (\d+)", "es": r"^Energy Shield: (\d+)"}

    def test_every_real_armour_piece(self):
        with open(os.path.join(ROOT, "tests", "fixtures", "items_1_0_real.txt"), encoding="utf-8") as f:
            text = f.read()
        n = 0
        for block in re.split(r"^=== ", text, flags=re.M)[1:]:
            name, _, body = block.partition("\n")
            if not re.search(r"^(Armour|Evasion Rating|Energy Shield): \d", body, re.M):
                continue
            it = gear.parse_gear(body)
            base = ((gamedata.load().get("bases") or {}).get(it["base"]) or {}).get("armour") if it else None
            if not base:
                continue
            lines = mod_lines(body) + [ln for ln in body.splitlines() if False]
            for ln_block in re.findall(r"\{ Unique Modifier[^}]*\}\n([^\n{]+)", body):
                lines.append(ln_block)
            q = re.search(r"Quality: \+(\d+)%", body)
            got = WS.defences(base, lines, int(q.group(1)) if q else 0)
            for k, rx in self.SHOW.items():
                m = re.search(rx, body, re.M)
                if m:
                    self.assertEqual(got.get(k), int(m.group(1)), f"{name} {k}")
            n += 1
        self.assertGreaterEqual(n, 20)

    def test_armour_card_lines(self):
        got = dict(WS.defence_lines({"ar": 74}, ["(100–150)% increased Armour"]))
        self.assertEqual(got, {"Armour": "148 to 185"})


class Card(unittest.TestCase):
    ORNATE = {"phys": [17, 68], "aps": 1.6, "crit": 15.0}
    MODS = ["(170–179)% increased Physical Damage", "Adds (26–39) to (44–66) Physical Damage",
            "(75–79)% increased Physical Damage\n+(175–200) to Accuracy Rating", "(26–28)% increased Attack Speed",
            "(57–66)% increased Critical Hit Chance", "+4 to Level of all Melee Skills"]

    def test_ornate_knife_lines(self):
        got = dict(WS.card_lines(self.ORNATE, self.MODS))
        self.assertEqual(got["Physical Damage"], "148-386 to 200-480")
        self.assertEqual(got["Attacks per Second"], "2.02 to 2.05")
        self.assertEqual(got["Critical Hit Chance"], "23.55% to 24.90%")
        self.assertIn("Damage per Second", got)

    def test_not_a_weapon(self):
        self.assertEqual(WS.card_lines(None, self.MODS), [])

    def test_no_tkinter_in_core(self):
        import inspect
        self.assertNotIn("tkinter", inspect.getsource(WS))


class OldDownload(unittest.TestCase):
    """r210: a player's downloaded gamedata.json from before the weapon field showed no numbers."""

    def test_the_bundled_base_fills_in(self):
        from unittest import mock
        from soe2.makeitem_page import weapon_lines
        old = {"bases": {"Akoyan Spear": {"class": "spear"}, "Iron Greaves": {"class": "boots", "defence": "ar",
                                                                               "armour": {"ar": [57, 57]}}}}
        with mock.patch.object(gamedata, "load", return_value=old):
            spear = dict(weapon_lines("Akoyan Spear", [], 0))
            boots = dict(weapon_lines("Iron Greaves", ["100% increased Armour"], 0))
        self.assertIn("Physical Damage", spear)
        self.assertEqual(boots.get("Armour"), "114")

    def test_a_weapon_without_its_elemental_field_takes_the_bundled_one(self):
        from unittest import mock
        from soe2.makeitem_page import weapon_lines
        own = gamedata.bundled_base("Crackling Quarterstaff")["weapon"]
        self.assertIn("ele", own)
        old = {"bases": {"Crackling Quarterstaff": {"class": "quarterstaff",
                                                    "weapon": {k: v for k, v in own.items() if k != "ele"}}}}
        with mock.patch.object(gamedata, "load", return_value=old):
            got = dict(weapon_lines("Crackling Quarterstaff", [], 0))
        self.assertEqual(got.get("Lightning Damage"), "1-35")

    def test_defence_stays_the_kind_word(self):
        self.assertEqual(gamedata.load()["bases"]["Iron Greaves"]["defence"], "ar")


if __name__ == "__main__":
    unittest.main()
