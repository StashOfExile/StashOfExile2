"""Owner, 25 Dec 2026: a "not on the trade site" mod is written to a list on this PC and, with Community data sharing on,
its wording alone is shared ("A"); the daily data job finds such mods from the game's data too. No network here.

    python3 tests/run_each.py test_a153_unmatched"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-a153u-")
for _k in ("HOME", "APPDATA", "USERPROFILE"):
    os.environ[_k] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import freshness  # noqa: E402
import mod_watch as W  # noqa: E402
from soe2 import communitymods as CM, engine as EN, gear, trade  # noqa: E402
from soe2.config import P  # noqa: E402

ITEM = """Item Class: Rings
Rarity: Rare
Secret Name
Ruby Ring
--------
Item Level: 80
--------
{ Prefix Modifier "Test" (Tier: 1) }
12% increased Spell Damage
{ Suffix Modifier "Test" (Tier: 1) }
9(5-10)% increased Teapot Affinity
"""


class TheApp(unittest.TestCase):
    def test_a_mod_the_site_does_not_list_is_written_and_sent_as_wording_only(self):
        table = {"#% increased spell damage": {"explicit": "explicit.stat_1"}}
        old = [dict(d) for d in (trade.SIDTEXT, trade.TEXT2SID, trade.SITE_IDS)]
        trade.build_sidtext(table)

        def back():
            for d, was in zip((trade.SIDTEXT, trade.TEXT2SID, trade.SITE_IDS), old):
                d.clear()
                d.update(was)
        self.addCleanup(back)
        it = gear.parse_gear(ITEM)
        for m, sid in zip([m for m in it["mods"] if m["kind"] != "Total"], ("explicit.stat_1", "explicit.stat_gone")):
            m.update(sid=sid, ids=[sid])                       # the second: the game data's id, not on the site's list
        e = mock.Mock(spec=EN.Engine, table=table, logged_unmatched=set())
        e.log_unmatched = lambda *a: EN.Engine.log_unmatched(e, *a)
        e.unknown, e.newer_list = EN.Engine.unknown, lambda: False
        EN.Engine.resolve_rec(e, {"item": it, "src": "pc"})
        with open(P("unmatched_mods.txt"), encoding="utf-8") as f:
            kept = f.read()
        self.assertIn("9% increased Teapot Affinity", kept)
        self.assertNotIn("Spell Damage", kept)
        body = []
        with mock.patch.object(CM.B, "configured", lambda: True), mock.patch.object(CM, "sharing", lambda: True), \
                mock.patch("soe2.privacy.is_private_league", lambda *_a: False), \
                mock.patch.object(CM, "vote_changes", lambda *a: [{"key": "k", "value": "high"}]), \
                mock.patch.object(CM, "save_json", lambda *a: None):
            CM.push({}, {}, call=lambda *a, **k: (body.append(k.get("body")), (True, {}))[1])
        self.assertTrue(body)
        self.assertEqual(body[0]["unmatched"], [{"text": "#% increased Teapot Affinity", "base": "Ruby Ring"}])
        self.assertNotIn("Secret Name", str(body), "never the item's name")
        self.assertNotIn("zones", body[0], "campaign zones stay on this PC")

    def test_a_grants_skill_line_goes_too(self):
        """Owner, 25 Dec 2026, "look into those 3 mods": Grants Skill lines were left out."""
        self.assertEqual(CM.unmatched_line("Grants Skill: Level 13 Shrapnel Trap\t| Rare Trap (Attuned Trap)"),
                         {"text": "Grants Skill: Level # Shrapnel Trap", "base": "Attuned Trap"})
        for no in ("Desecrated Prefix", "Unidentified", "{ Enhancement }", "--------"):
            self.assertIsNone(CM.unmatched_line(no + "\t| x (Ruby Ring)"), no)

    def test_the_words_name_what_is_sent(self):
        said = " ".join((CM.SHARE_LINE, CM.SHARE_TITLE, CM.SHORT, str(CM.DETAILS))).lower()
        self.assertIn("unrecognized mod lines", said)
        self.assertNotIn("zone", said)

    def test_an_old_list_is_asked_for_once_more_before_a_mod_is_called_unknown(self):
        e = EN.Engine.__new__(EN.Engine)
        e.list_asked, e.no_net, e.table, asked = 0.0, False, {}, []
        e._load_stats = lambda force=False: asked.append(force) or {"new": {}}
        with open(P("stats_cache.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        self.assertFalse(e.newer_list(), "a new list: no request")
        old = os.path.getmtime(P("stats_cache.json")) - EN.LIST_AGE - 60
        os.utime(P("stats_cache.json"), (old, old))
        with mock.patch("soe2.net.LIMITER") as lim:
            lim.state.return_value = {"blocked": 30, "wait": 0}
            self.assertFalse(e.newer_list(), "never while the trade site asks to wait: the search would follow by itself")
        e.no_net = True
        self.assertFalse(e.newer_list(), "a link sends nothing")
        e.no_net = False
        self.assertTrue(e.newer_list())
        self.assertFalse(e.newer_list(), "once in LIST_AGE, however many items follow")
        self.assertEqual((asked, e.table), ([True], {"new": {}}))


def site(*entries):
    return {"result": [{"id": "explicit", "entries": [{"id": i, "text": t} for i, t in entries]}]}


class TheJob(unittest.TestCase):
    STATS = [{"ref": "#% more Tea", "trade": {"explicit": ["explicit.stat_1"]}, "matchers": [{"string": "#% more Tea"}]},
             {"ref": "#% more Cake", "trade": {"explicit": ["explicit.stat_2"]}, "matchers": [{"string": "#% more Cake"}]}]

    def test_what_the_list_lacks_is_found(self):
        table, ids = W.table_of(site(("explicit.stat_1", "#% more Tea"), ("explicit.stat_9", "+# to Mugs")))
        said = [("Cup", "+(1-3) to Mugs"), ("Cup", "Base Type Id: x"), ("Cup", "Sings when poured")]
        self.assertEqual(W.mismatches(table, ids, self.STATS, said), {"#% more Cake": "gamedata.json", "sings when poured": "Cup"})

    def test_only_a_new_one_is_said(self):
        data = site(*((f"explicit.stat_{i}", f"mod number {chr(97 + i % 26)}{i}") for i in range(W.FEWEST)))
        with mock.patch.object(W, "mismatches", lambda *a: {"#% more Cake": "gamedata.json", "sings when poured": "Cup"}), \
                mock.patch.object(W, "known", lambda: {"sings when poured"}), mock.patch.object(W.league_watch, "post") as post:
            W.run(True, data)
        post.assert_called_once_with("SoE2, mods the trade site's list doesn't have:\n`#% more Cake`, gamedata.json")

    def test_a_site_that_does_not_answer_or_a_short_list_says_nothing(self):
        asked = []

        def get(url, **k):
            asked.append((url, k["headers"]["User-Agent"]))
            return mock.Mock(status_code=429)
        self.assertEqual(W.fetch(get), (None, "the trade site answered 429"))
        self.assertEqual(len(asked), 1, "one request, no second try")
        self.assertIn("stashofexile@gmail.com", asked[0][1])
        with mock.patch.object(W, "fetch", lambda: (None, "x")), mock.patch.object(W.league_watch, "post") as post:
            W.run(True)
            W.run(True, site(("explicit.stat_1", "#% more Tea")))
        post.assert_not_called()

    def test_the_known_list_is_there_and_no_player_text_is_in_it(self):
        self.assertGreater(len(W.known()), 50)

    def test_the_daily_step_runs_it(self):
        with mock.patch.object(W, "run") as run, mock.patch.object(freshness.league_watch, "post"), \
                mock.patch.object(freshness, "message", return_value=""):
            freshness.main(["--post"])
        run.assert_called_once_with(True)
        with open(os.path.join(ROOT, ".github", "workflows", "game-data.yml"), encoding="utf-8") as f:
            self.assertIn("python tools/freshness.py --post", f.read())


if __name__ == "__main__":
    unittest.main()
