"""A144, Worm, 23 Dec 2026: "Issues with stale data in game search vs patch notes was a real, massive hole, and should
be prevented if possible through automation." Each check fires on a planted old file, missing zone and removed name,
and says nothing when all is current."""
import datetime
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import freshness as F  # noqa: E402
import guide_watch as G  # noqa: E402
import notes_watch as N  # noqa: E402

MON, TUE = datetime.date(2026, 12, 21), datetime.date(2026, 12, 22)


class Files(unittest.TestCase):
    def test_every_data_file_has_a_row(self):
        self.assertEqual(F.missing_rows(), ([], []))

    def test_a_new_file_without_a_row_fails(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d, "data"))
            open(os.path.join(d, "data", "planted.json"), "w").close()
            self.assertEqual(F.missing_rows(d)[0], ["planted.json"])

    def test_an_old_file_is_named(self):
        old = dict(F.behind("9.9.9"))
        self.assertIn("modlists.json", old)
        self.assertNotIn("weightdata.json", old, "Worm: never an alert on mod weights")

    def test_versions(self):
        for said, newest, want in (("1.0", "1.0.0.5.3", False), ("0.5", "1.0.0.5.3", True), ("1.0.0.2.4", "1.0.0.5.3", True),
                                   ("1.0.0.5.3", "1.0.0.5.3", False), ("1.0.0: read by hand", "1.0.0.5.3", False),
                                   ("1.0", "1.1.0", True), (None, "1.0.0", True), ("1.0.0.10", "1.0.0.9", False)):
            self.assertEqual(F.older(said, newest), want, (said, newest))

    def test_one_line_and_when(self):
        old = [("crafthelper.json", "0.5"), ("bossdata.json", "0.5")]
        line = F.message("1.0.0.5.3", old, merged=TUE, today=TUE)
        self.assertIn("crafthelper.json says 0.5, bossdata.json says 0.5", line)
        self.assertNotIn("\n", line)
        self.assertTrue(F.message("1.0.0.5.3", old, merged=datetime.date(2026, 12, 1), today=MON))
        self.assertEqual(F.message("1.0.0.5.3", old, merged=datetime.date(2026, 12, 1), today=TUE), "")
        self.assertEqual(F.message("1.0.0.5.3", [], "1.0.0.5.3", TUE, MON), "")

    def test_a_job_that_merges_nothing(self):
        three = TUE - datetime.timedelta(days=3)
        self.assertIn("nothing merged since 2026-12-19", F.message("1.0.0.2.4", [], "1.0.0.5.3", three, TUE))
        self.assertEqual(F.message("1.0.0.2.4", [], "1.0.0.5.3", TUE, TUE), "")
        self.assertEqual(F.message("1.0.0.5.3", [], "1.0.0.5.3", three, TUE), "")


class Guide(unittest.TestCase):
    AREAS = {"G1_1": {"name": "The Riverbank"}, "G1_2": {"name": "Clearfell"}, "G1_WorldMap": {"name": "Act 1"},
             "G1_9": {"name": "[DNT-UNUSED] Old"}, "G1_10": {"name": "Root Hollow"}, "MapX": {"name": "A Map"}}

    def guide(self, *zones):
        return {"acts": [{"key": "1", "town": "", "steps": [{"zone": z} for z in zones]}]}

    def test_zones(self):
        self.assertEqual(G.differences(self.guide("The Riverbank", "Clearfell"), self.AREAS), ([], []))
        self.assertEqual(G.differences(self.guide("The Riverbank"), self.AREAS), (["Clearfell"], []))
        self.assertEqual(G.differences(self.guide("The Riverbank", "Clearfell", "Holten"), self.AREAS), ([], ["Holten"]))

    def test_a_left_out_zone_that_took_a_new_name_is_named(self):
        areas = dict(self.AREAS, G1_10={"name": "New Hollow"})
        self.assertEqual(G.differences(self.guide("The Riverbank", "Clearfell"), areas)[0], ["New Hollow"])

    def test_line(self):
        self.assertIn("Clearfell", G.message(["Clearfell"], [], today=MON))
        self.assertEqual(G.message(["Clearfell"], [], today=TUE), "")
        self.assertEqual(G.message([], [], "a" * 40, TUE, "a" * 40, MON), "")
        self.assertIn("changed its guide on 2026-12-22", G.message([], [], "b" * 40, TUE, "a" * 40, TUE))

    def test_a_bad_answer_is_nothing(self):
        class R:
            status_code = 200

            def json(self):
                return [{"sha": "x; rm", "commit": {"committer": {"date": "2026-12-21T00:00:00Z"}}}]
        self.assertEqual(G.last_commit(lambda *a, **k: R()), ("", None))


class Notes(unittest.TestCase):
    SD = {"rows": [[n, "Currency & Omens", "", "", ""] for n in
                   ("Omen of Planting", "Omen of Planting More", "Orb of Marks", "Old Orb")],
          "gone": {"Old Orb|Currency & Omens": "1.0.0"}, "renamed": {}, "off": {}}

    def test_a_removed_name_is_found(self):
        note = "[h1]1.1.0[/h1][list][*]Omen of Planting More can no longer be obtained.[*]Old Orb can no longer drop." \
               "[*]Orb of Marks now costs more.[/list]"
        self.assertEqual(N.unmarked(note, self.SD), ["Omen of Planting More"])
        self.assertEqual(N.unmarked("<ul><li>Orb of Marks has been renamed to Orb of Planting</li></ul>", self.SD),
                         ["Orb of Marks"])

    def test_no_chase_drop_is_gone_from_the_game(self):
        # Catha's Brilliance stood on The Bodach's list after 1.0 took it out of the game
        with open(os.path.join(ROOT, "data", "searchdata.json"), encoding="utf-8") as f:
            have = N.marked(json.load(f))
        with open(os.path.join(ROOT, "data", "bossdata.json"), encoding="utf-8") as f:
            chase = json.load(f)["chase"]
        self.assertEqual([(b, n) for b, names in chase.items() for n in names if n.lower() in have], [])

    def test_new_notes(self):
        ok = {"title": "1.0.1 Patch Notes", "url": "https://www.pathofexile.com/forum/view-thread/1", "at": 200}
        bad = [dict(ok, url="https://example.com/x"), dict(ok, title="@everyone Patch Notes"), dict(ok, at=50),
               dict(ok, title="Calendar"), "text"]
        self.assertEqual(N.new_notes(bad + [ok], 100), [ok])

    def test_line(self):
        now = datetime.datetime(2026, 12, 22, 12, tzinfo=datetime.timezone.utc)
        n = {"title": "1.0.1 Patch Notes", "url": "https://www.pathofexile.com/forum/view-thread/1",
             "at": now.timestamp() - 3600}
        self.assertIn("Not marked in Game Search: Omen of Planting.", N.message([n], ["Omen of Planting"], now))
        self.assertEqual(N.message([], [], now), "")
        self.assertEqual(N.message([dict(n, at=n["at"] - 5 * 86400)], [], now), "")

    def test_it_never_opens_ggg_s_site(self):
        asked = []

        class R:
            status_code = 200

            def __init__(self, d):
                self.d = d

            def json(self):
                return self.d

        def get(url, **_k):
            asked.append(url)
            return R({"notes": [{"title": "1.0.1 Patch Notes", "url": "https://pathofexile2.com/community/patch-notes/1",
                                 "at": 9e9}], "appnews": {"newsitems": []}})
        self.assertEqual(N.main([], get), 0)
        self.assertEqual(len(asked), 2)
        self.assertFalse([u for u in asked if "pathofexile" in u.split("/")[2]])

    def test_the_checked_file(self):
        with open(N.CHECKED, encoding="utf-8") as f:
            self.assertGreater(json.load(f)["at"], 1797000000)


class Line(unittest.TestCase):
    RUN = "https://github.com/StashOfExile/StashOfExile2/actions/runs/1"

    def test_words_and_link(self):
        import discord_line as D
        self.assertEqual(D.line("Checks failed on main", self.RUN), f"SoE2: Checks failed on main. {self.RUN}")
        self.assertEqual(D.line("Checks failed", "https://example.com/x"), "")
        self.assertNotIn("@", D.line("x @everyone <@1>\nmore", self.RUN))

    def test_only_worm_is_pinged(self):
        import league_watch as L
        sent = []
        send = lambda url, json, timeout: sent.append(json)    # noqa: E731
        self.assertTrue(L.post("hi", "https://hook", send, "123"))
        self.assertEqual(sent[0], {"content": "<@123> hi", "allowed_mentions": {"parse": [], "users": ["123"]}})
        L.post("@everyone", "https://hook", send, "")
        self.assertEqual(sent[1]["allowed_mentions"], {"parse": [], "users": []})


class Stats(unittest.TestCase):
    def test_a_wording_the_app_reads_is_never_swapped(self):
        import build_gamebases as B
        mod = lambda text, **trade: {"ref": text, "trade": trade, "matchers": [{"string": text}]}   # noqa: E731
        gd = {"stats": [mod("# to Armour", explicit=["explicit.stat_1"])], "currency": {"A": 1}, "uniques": {}, "source": {}}
        new = {"stats": [mod("# to Armour", explicit=["explicit.stat_1"], rune=["rune.stat_1"]),
                         mod("# to Planted", explicit=["explicit.stat_2"])], "currency": {"B": 2}, "uniques": {},
               "source": {"commit": "c"}}
        self.assertEqual(B.add_stats(gd, new), (1, 1))
        self.assertEqual(gd["stats"][0]["trade"], {"explicit": ["explicit.stat_1"], "rune": ["rune.stat_1"]})
        self.assertEqual(gd["currency"], {"A": 1, "B": 2})

    def test_everyday_wordings_read(self):
        from soe2 import gamedata
        for line in ("+5 to Armour", "5% increased Attack Speed", "+5 to maximum Energy Shield", "+5 to all Attributes",
                     "+5 to Spirit", "+5 to Accuracy Rating"):
            self.assertTrue(gamedata.stat_for(line, learn=False)[0], line)


if __name__ == "__main__":
    unittest.main()
