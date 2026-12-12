"""Unknown mods from players: board text is untrusted, only MAIN's mapped lines ship, and the app uses an id only
while its trade list has it. A60, owner's A, 12 Dec 2026. No network: the board's answer is a fixture."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_learnedmods as B  # noqa: E402
from soe2.core import learnedmods as LM  # noqa: E402
from soe2.mods import norm  # noqa: E402


def board(*rows):
    return {"unmatched": [{"text": t, "n": n, "base": "", "last": 0} for t, n in rows]}


class Filter(unittest.TestCase):
    def test_a_mod_line_passes(self):
        lines, drops = B.board_lines(board(("#% chance to Daze on Hit", 3)))
        self.assertEqual(lines, ["#% chance to Daze on Hit"])
        self.assertEqual(drops, {})

    def test_untrusted_text_is_dropped(self):
        bad = [("visit www.example.com for #% more", 5), ("<script>alert(1)</script>", 5), ("x" * 101, 5),
               ("buy cheap divines discord #1", 5), ("🙂 #% increased Life", 5), ("ab", 5), ("12 34 56", 5),
               ("#% increased Mana", 1)]
        lines, drops = B.board_lines(board(*bad))
        self.assertEqual(lines, [])
        self.assertEqual(sum(drops.values()), len(bad))

    def test_a_banned_word_is_dropped(self):
        with mock.patch.object(B, "banned", return_value=True):
            self.assertEqual(B.board_lines(board(("#% increased Life", 3)))[0], [])

    def test_the_cap(self):
        rows = [(f"+# to Thing {chr(65 + i // 26)}{chr(65 + i % 26)}", 2) for i in range(B.MAX_NEW + 5)]
        with mock.patch.object(B, "banned", return_value=False):   # made-up letters can spell a banned word
            lines, drops = B.board_lines(board(*rows))
        self.assertEqual(len(lines), B.MAX_NEW)
        self.assertEqual(drops.get("over the cap"), 5)

    def test_not_a_list_is_nothing(self):
        for data in (None, [], {"unmatched": "x"}, {"unmatched": [1, "a", None]}):
            self.assertEqual(B.board_lines(data)[0], [])


class Fetch(unittest.TestCase):
    def test_only_our_board(self):
        for url in ("file:///etc/passwd", "http://soe2-board.stashofexile2.workers.dev/mods/unmatched",
                    "https://example.com/mods/unmatched"):
            with self.assertRaises(ValueError):
                B.fetch(url)


class Mapped(unittest.TestCase):
    def test_only_good_ids_ship(self):
        src = {"map": {"#% chance to Daze on Hit": {"id": "explicit.stat_1234567"},
                       "#% increased Life": {"id": "explicit.stat_1; DROP TABLE"},
                       "see https://x.io": {"id": "explicit.stat_99999"}}}
        self.assertEqual(B.learned(src), {"#% chance to Daze on Hit": "explicit.stat_1234567"})

    def test_build_writes_only_mapped_lines(self):
        with tempfile.TemporaryDirectory() as d:
            src, out, brd = (os.path.join(d, n) for n in ("src.json", "out.json", "board.json"))
            json.dump({"map": {"#% chance to Daze on Hit": {"id": "explicit.stat_1234567"}}}, open(src, "w"))
            json.dump(board(("#% chance to Daze on Hit", 2), ("+# to Level of all Projectile Skills", 4)), open(brd, "w"))
            with mock.patch("sys.stdout") as so:
                B.main(["x", "--board", brd, "--src", src, "--out", out])
            said = "".join(c.args[0] for c in so.write.call_args_list)
            data = json.load(open(out))
        self.assertEqual(data, {"version": 1, "map": {norm("#% chance to Daze on Hit"): "explicit.stat_1234567"}})
        self.assertIn("NEW unknown mod from players, not mapped yet: +# to Level of all Projectile Skills", said)
        self.assertNotIn("Daze", said.split("NEW", 1)[-1])


class Lookup(unittest.TestCase):
    def test_an_id_counts_only_in_the_trade_list(self):
        data = {"map": {norm("#% chance to Daze on Hit"): "explicit.stat_1234567"}}
        self.assertEqual(LM.lookup("#% chance to Daze on Hit", data, {"explicit.stat_1234567"}, norm),
                         "explicit.stat_1234567")
        self.assertIsNone(LM.lookup("#% chance to Daze on Hit", data, {"explicit.stat_7"}, norm))
        self.assertIsNone(LM.lookup("#% chance to Daze on Hit", {"map": "x"}, {"explicit.stat_1234567"}, norm))
        self.assertIsNone(LM.lookup("other", data, {"explicit.stat_1234567"}, norm))

    def test_the_engine_reads_the_file(self):
        from soe2 import engine
        table = {norm("+# to maximum Life"): {"explicit": "explicit.stat_1234567"}}
        data = {"map": {norm("#% chance to Daze on Hit"): "explicit.stat_1234567"}}
        with mock.patch.dict(engine._LEARNED, {"data": data}, clear=True):
            self.assertEqual(engine._learned_id("#% chance to Daze on Hit", table), "explicit.stat_1234567")
            self.assertIsNone(engine._learned_id("#% chance to Daze on Hit", {}))

    def test_the_job_runs_it(self):
        import update_game_data as U
        from types import SimpleNamespace
        names = [n for n, _c, _w in U.steps(SimpleNamespace(repoe=None, pob=None, ee2=None))]
        self.assertEqual(names[-1], "learnedmods.json")


if __name__ == "__main__":
    unittest.main()
