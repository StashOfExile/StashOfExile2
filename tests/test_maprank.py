"""i0564: Map Library's ranks as a letter and a word, its groups and the Rank maps one at a time queue."""
import unittest

from soe2.core import maprank as MR


class Words(unittest.TestCase):
    def test_rank_text_never_color_alone(self):
        self.assertEqual(MR.rank_text("S"), "S · Great")
        self.assertEqual(MR.rank_text("C"), "C · Fine")
        self.assertEqual(MR.rank_text("D"), "D · Skip")
        self.assertEqual(MR.rank_text("Avoid"), "✕ Avoid")
        self.assertEqual(MR.rank_text(None), "– not yet")
        self.assertEqual(MR.rank_tip("B"), "You ranked it B. Fine: ok")
        self.assertEqual(MR.rank_tip("Avoid"), "You ranked it Avoid. Skip: avoid it")

    def test_word_chips(self):
        self.assertTrue(MR.word_fits(None, set()))
        self.assertTrue(MR.word_fits("A", {"Great"}))
        self.assertFalse(MR.word_fits("B", {"Great"}))
        self.assertTrue(MR.word_fits("Avoid", {"Skip"}))
        self.assertFalse(MR.word_fits(None, {"Skip"}))

    def test_players(self):
        c = {"rank": "A", "votes": 14, "avoid": 1, "counts": {"S": 1, "A": 7, "B": 4, "C": 1, "D": 0, "Avoid": 1}}
        self.assertEqual(MR.players_text(c), "A · 14 votes")
        self.assertEqual(MR.players_text(None), "not enough votes")
        self.assertEqual(MR.players_tip(c), "Average rank from 14 players. 1 said Avoid.")
        sp = MR.spread(c)
        self.assertEqual([r for r, _n, _s in sp], list(MR.RANKS))
        self.assertEqual(sp[1][:2], ("A", 7))
        self.assertAlmostEqual(sp[1][2], 0.5)
        self.assertEqual(MR.spread(None)[0], ("S", 0, 0.0))

    def test_groups(self):
        self.assertEqual(MR.group_of("Map"), "Maps")
        self.assertEqual(MR.group_of("Pinnacle"), "Citadels and Pinnacle")
        self.assertEqual(MR.group_of("Something new"), "Learned")


class Queue(unittest.TestCase):
    def test_not_ranked_skipped_last(self):
        names = ["a", "b", "c", "d"]
        self.assertEqual(MR.queue(names, {"b": "S"}), ["a", "c", "d"])
        self.assertEqual(MR.queue(names, {"b": "S"}, skipped={"a"}), ["c", "d", "a"])
        self.assertEqual(MR.queue(names, {"b": "S"}, only_new=False), names)

    def test_progress(self):
        lib = {"a": {"kind": "Map"}, "b": {"kind": "Map"}, "t": {"kind": "Tower"}}
        self.assertEqual(MR.progress(lib, {"a": "S"}), [("Maps", 1, 2), ("Towers", 0, 1)])


if __name__ == "__main__":
    unittest.main()
