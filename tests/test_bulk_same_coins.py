"""r211, owner: bulk adding Prospero's Coins kept asking "Same item again?" and skipped coins. Two copies are the same
item only when the whole copy matches, item level included; a different coin is added, also while the question is
open. The first two copies are the owner's own in-game copies; the third is typed, shaped like them.
r212, owner: a question about another item held his coin copies back. RUIN and SHADE are his own copies."""
import types
import unittest

from soe2 import app as A
from soe2.core import bulksame as BS

UNBOUND = """Item Class: Coin
Rarity: Magic
 Prospero's Coin - Unbound Avatar
--------
Item Level: 81
--------
{ Prefix Modifier "" (Tier: 2) — Damage, Elemental, Cold }
Gain 4(4-6)% of Damage as Extra Cold Damage
{ Suffix Modifier "- Unbound Avatar" (Tier: 1) — Damage, Elemental, Fire, Cold, Lightning }
23(20-30)% increased Elemental Damage
--------
Corrupted
"""

STONE = """Item Class: Coin
Rarity: Magic
 Prospero's Coin - Stone Skin
--------
Item Level: 80
--------
{ Prefix Modifier "" (Tier: 2) — Attribute }
+20(10-20) to Strength
{ Suffix Modifier "- Stone Skin" (Tier: 1) }
20(16-24)% more Armour from Equipped Body Armour
--------
Corrupted
"""

# typed, not a real copy: a Bullseye coin shaped like the two copies above
BULLSEYE = """Item Class: Coin
Rarity: Magic
 Prospero's Coin - Bullseye
--------
Item Level: 79
--------
{ Prefix Modifier "" (Tier: 1) — Damage, Lightning }
30(25-35)% increased Electrocute Buildup
{ Suffix Modifier "- Bullseye" (Tier: 1) }
Apply 2(1-3) Critical Weakness to Enemies when Consuming a Mark on them
--------
Corrupted
"""


RUIN = """Item Class: Coin
Rarity: Magic
 Prospero's Coin - Weapon Mastery: Ruin
--------
Item Level: 68
--------
{ Prefix Modifier "" (Tier: 1) — Damage, Chaos }
29(19-31)% increased Chaos Damage
{ Suffix Modifier "- Weapon Mastery: Ruin" (Tier: 1) — Attack }
Strikes deal Splash Damage — Unscalable Value
--------
Corrupted
"""

SHADE = """Item Class: Coin
Rarity: Magic
 Prospero's Coin - Shademaster
--------
Item Level: 79
--------
{ Prefix Modifier "" (Tier: 1) — Damage, Chaos }
31(19-31)% increased Chaos Damage
{ Suffix Modifier "- Shademaster" (Tier: 1) }
+1 to Shade Limit
--------
Corrupted
"""


def fake(records=None):
    f = types.SimpleNamespace(records=records or {}, dup_pending=[], dup_win=None, own_clip=None, status_text="",
                              status_until=0, added=[], notices=[], ADVANCED=A.App.ADVANCED)
    f.fd_capturing = f.fl_capturing = f.fl_ed_open = lambda: False
    f.favours_copy_learn = lambda t: False
    f.read_any = A.App.read_any
    f.item_sig = A.App.item_sig
    f.same_records = lambda text, item: A.App.same_records(f, text, item)
    f.show_dup = lambda: setattr(f, "dup_win", object())
    f.dup_notice = lambda it: f.notices.append(it["name"])
    f.add_clean = lambda t: f.added.append(t)

    def answer(add):
        text = f.dup_pending.pop(0)[0]
        f.dup_win = None
        if add:
            f.add_clean(text)
    f.dup_answer = answer
    f.list_src = lambda: "manual"
    f.copy_currency = A.App.copy_currency
    f.status_line_unpriced = lambda t: "not priced"
    return f


def rec(rid, text, raw=True):
    r = {"id": rid, "item": A.App.read_any(text), "src": "manual"}
    if raw:
        r["raw"] = text
    return r


class CoinsRead(unittest.TestCase):
    def test_each_coin_reads_with_its_name_base_and_two_mods(self):
        for text, name in ((UNBOUND, "Prospero's Coin - Unbound Avatar"), (STONE, "Prospero's Coin - Stone Skin"),
                           (BULLSEYE, "Prospero's Coin - Bullseye")):
            it = A.App.read_any(text)
            self.assertIsNotNone(it, name)
            self.assertEqual(it["name"], name, "the name line's leading space is dropped")
            self.assertEqual(it["base"], "Prospero's Coin")
            self.assertEqual([m["kind"] for m in it["mods"]], ["Prefix", "Suffix"], "the empty prefix name reads")


class SameCopy(unittest.TestCase):
    def test_different_coins_are_different(self):
        self.assertFalse(BS.same_copy(UNBOUND, STONE))
        self.assertFalse(BS.same_copy(STONE, BULLSEYE))

    def test_the_same_copy_twice_is_the_same(self):
        self.assertTrue(BS.same_copy(UNBOUND, UNBOUND))
        self.assertTrue(BS.same_copy(UNBOUND, UNBOUND.replace("\n", "\r\n") + "\n"))

    def test_another_item_level_is_another_coin(self):
        self.assertFalse(BS.same_copy(UNBOUND, UNBOUND.replace("Item Level: 81", "Item Level: 82")))

    def test_another_roll_is_another_coin(self):
        self.assertFalse(BS.same_copy(UNBOUND, UNBOUND.replace("Gain 4(4-6)%", "Gain 5(4-6)%")))

    def test_a_row_saved_without_its_copy_uses_name_mods_and_item_level(self):
        a, b = A.App.read_any(UNBOUND), A.App.read_any(UNBOUND.replace("Item Level: 81", "Item Level: 70"))
        self.assertTrue(BS.same_item(None, a, UNBOUND, a, A.App.item_sig))
        self.assertFalse(BS.same_item(None, a, UNBOUND, b, A.App.item_sig))


class BulkAddCoins(unittest.TestCase):
    def test_three_different_coins_are_all_added(self):
        f = fake()
        for t in (UNBOUND, STONE, BULLSEYE):
            self.assertEqual(A.App.accept_clip(f, t), "Bulk Pricing")
            f.records[len(f.records) + 1] = rec(len(f.records) + 1, t)
        self.assertEqual(len(f.added), 3)
        self.assertEqual(f.dup_pending, [])

    def test_a_coin_with_the_same_mods_and_another_item_level_is_added(self):
        f = fake({1: rec(1, BULLSEYE)})
        other = BULLSEYE.replace("Item Level: 79", "Item Level: 83")
        self.assertEqual(A.App.accept_clip(f, other), "Bulk Pricing")
        self.assertEqual(f.added, [other])

    def test_the_same_copy_again_asks(self):
        f = fake({1: rec(1, BULLSEYE)})
        self.assertIn("Same item again", A.App.accept_clip(f, BULLSEYE))
        self.assertEqual(f.added, [])
        self.assertEqual(len(f.dup_pending), 1)

    def test_copies_while_the_question_is_open_are_added(self):
        """A different coin is added right away, also one already in the list: only the asked coin waits on it."""
        f = fake({1: rec(1, BULLSEYE), 2: rec(2, STONE)})
        A.App.accept_clip(f, BULLSEYE)
        self.assertIsNotNone(f.dup_win)
        self.assertEqual(A.App.accept_clip(f, UNBOUND), "Bulk Pricing")
        self.assertEqual(A.App.accept_clip(f, STONE), "Bulk Pricing")
        self.assertEqual(f.added, [UNBOUND, STONE])
        self.assertEqual([p[0] for p in f.dup_pending], [BULLSEYE])

    def test_old_rows_without_a_saved_copy_still_ask(self):
        f = fake({1: rec(1, BULLSEYE, raw=False)})
        self.assertIn("Same item again", A.App.accept_clip(f, BULLSEYE))


def coins(n):
    """n different coins: the owner's two copies at other item levels."""
    return [(RUIN if i % 2 else SHADE).replace("Item Level: 68", f"Item Level: {40 + i}")
            .replace("Item Level: 79", f"Item Level: {40 + i}") for i in range(n)]


class OpenQuestionHoldsNothingElse(unittest.TestCase):
    """r212: a question about one item never holds back copies of other items."""

    def test_the_owners_two_coins_read(self):
        for text, last in ((RUIN, "Strikes deal Splash Damage"), (SHADE, "+1 to Shade Limit")):
            it = A.App.read_any(text)
            self.assertEqual([m["kind"] for m in it["mods"]], ["Prefix", "Suffix"])
            self.assertEqual(it["mods"][1]["text"], last, "the Unscalable Value note is dropped")

    def test_thirty_coins_are_added_while_another_item_is_asked_about(self):
        f = fake({1: rec(1, BULLSEYE)})
        self.assertIn("Same item again", A.App.accept_clip(f, BULLSEYE))
        batch = coins(30)
        self.assertEqual(len(set(batch)), 30)
        for t in batch:
            self.assertEqual(A.App.accept_clip(f, t), "Bulk Pricing")
        self.assertEqual(f.added, batch)
        self.assertEqual([p[0] for p in f.dup_pending], [BULLSEYE], "the queue holds only the asked item")

    def test_the_asked_item_copied_again_adds_it(self):
        f = fake({1: rec(1, RUIN)})
        A.App.accept_clip(f, RUIN)
        self.assertEqual(f.added, [], "the first repeat waits on the question")
        self.assertEqual(A.App.accept_clip(f, RUIN), BS.ANSWERED_LOG)
        self.assertEqual(f.added, [RUIN], "one press adds one copy")
        self.assertEqual(f.dup_pending, [])

    def test_the_in_game_alert_names_the_item_and_what_to_do(self):
        line = BS.ASK_IN_GAME.format(name="Prospero's Coin - Shademaster")
        self.assertIn("Prospero's Coin - Shademaster", line)
        self.assertIn("copy it again", line)
        self.assertNotIn("(", line)

    def test_route(self):
        sig = A.App.item_sig
        r, s = A.App.read_any(RUIN), A.App.read_any(SHADE)
        self.assertEqual(BS.route(RUIN, r, None, False, sig), "add")
        self.assertEqual(BS.route(RUIN, r, None, True, sig), "ask")
        self.assertEqual(BS.route(RUIN, r, (RUIN, r), True, sig), "answer")
        self.assertEqual(BS.route(SHADE, s, (RUIN, r), True, sig), "add")


class QuestionShowsRolls(unittest.TestCase):
    """The open question shows the new copy's rolls and item level, so two coins can be told apart."""

    def test_rolls_and_item_level_on_the_question(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(f"no display: {e}")
        try:
            root.withdraw()
            body = tk.Frame(root)
            area = tk.Frame(body)
            area.pack()
            r = rec(1, BULLSEYE)
            f = types.SimpleNamespace(root=root, records={1: r}, dup_pending=[(BULLSEYE, r["item"], r, 1)],
                                      dup_win=None, checks_body=body, checks_area=area,
                                      shell=types.SimpleNamespace(open=lambda key: None), add_clean=lambda t: None)
            A.App.show_dup(f)
            words = []

            def walk(w):
                for ch in w.winfo_children():
                    if isinstance(ch, tk.Label):
                        words.append(ch.cget("text"))
                    walk(ch)
            walk(f.dup_win)
            text = " | ".join(words)
            self.assertIn("Item Level: 79", text)
            self.assertIn("30% increased Electrocute Buildup", text)
            self.assertNotIn("#%", text)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
