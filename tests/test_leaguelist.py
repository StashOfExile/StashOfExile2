"""A95, Worm, 19 Dec 2026 ("1 yes, 2 yes, add the fallback"): new leagues come from poe.ninja's league list, the app
keeps the last list when that fails, and the daily game data job tells Worm in Discord."""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core import leaguelist as L  # noqa: E402
from soe2.online import leaguefetch  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tools"))
import league_watch as W  # noqa: E402

BASE = (("Standard", "0.1.0", "Early Access", "2024-12-06", ""),
        ("Forbidden Rites", "0.5.5", "Forbidden Rites event", "2026-09-04", "2026-12-11"),
        ("Conquerors of Wraeclast", "1.0.0", "1.0 Release", "2026-12-11", ""))
NINJA_NOW = ["Conquerors of Wraeclast", "HC Conquerors of Wraeclast", "Standard", "Hardcore", "Early Access",
             "HC Early Access"]
NINJA_NEXT = ["Shadows of Hinekora", "HC Shadows of Hinekora"] + NINJA_NOW


class Resp:
    def __init__(self, body, code=200):
        self.body, self.status_code = body, code

    def json(self):
        return self.body


def ninja(names):
    return [{"id": n, "name": n} for n in names]


class Learn(unittest.TestCase):
    def test_live_leagues_only(self):
        self.assertEqual(L.live(NINJA_NEXT), ["Shadows of Hinekora", "Conquerors of Wraeclast"])

    def test_known_league_adds_nothing(self):
        self.assertEqual(L.learn([], NINJA_NOW, "2026-12-19", "1.0.0.2.4", BASE), [])

    def test_new_league_waits_for_its_patch(self):
        s = L.learn([], NINJA_NEXT, "2027-03-05", "1.0.0.2.4", BASE)
        self.assertEqual(s, [{"name": "Shadows of Hinekora", "first_seen": "2027-03-05", "version": ""}])
        self.assertEqual(L.history(BASE, s), BASE, "no game version yet: not named")
        s = L.learn(s, NINJA_NEXT, "2027-03-06", "1.1.0.0.1", BASE)
        self.assertEqual(s[0]["version"], "1.1.0")
        self.assertEqual(s[0]["first_seen"], "2027-03-05", "the first day stays")
        self.assertEqual(L.history(BASE, s)[-1], ("Shadows of Hinekora", "1.1.0", "Shadows of Hinekora", "2027-03-05", ""))

    def test_label_names_the_new_patch(self):
        from soe2 import gamesnap
        s = L.learn(L.learn([], NINJA_NEXT, "2027-03-05", "1.0.0.2.4", BASE), NINJA_NEXT, "2027-03-06", "1.1.0.0.1", BASE)
        with mock.patch("soe2.moneymakers.league_history", return_value=L.history(BASE, s)):
            self.assertEqual(gamesnap.label("1.1.0.0.1"), "Shadows of Hinekora · 1.1.0.0.1")
            self.assertEqual(gamesnap.label("1.0.0.2.4"), "Conquerors of Wraeclast · 1.0.0.2.4")


class Fallback(unittest.TestCase):
    """The list fails, or is empty: the saved list stays as it was, and nothing is written."""

    def setUp(self):
        self.had = [{"name": "Shadows of Hinekora", "first_seen": "2027-03-05", "version": "1.1.0"}]
        leaguefetch._kept[:] = [self.had]
        self.save = mock.patch("soe2.config.save_json").start()
        self.addCleanup(mock.patch.stopall)
        self.addCleanup(leaguefetch._kept.clear)

    def test_server_down(self):
        def down(*_a, **_k):
            raise ConnectionError("down")
        self.assertEqual(leaguefetch.refresh(get=down, newest="1.1.0.0.1", today="2027-03-07"), self.had)
        self.save.assert_not_called()

    def test_bad_answer_or_no_league(self):
        for r in (Resp({"error": "not found"}, 404), Resp([]), Resp(ninja(["Standard", "Hardcore"]))):
            self.assertEqual(leaguefetch.refresh(get=lambda *_a, r=r, **_k: r, newest="1.1.0.0.1",
                                                 today="2027-03-07"), self.had)
        self.save.assert_not_called()

    def test_new_league_is_saved(self):
        got = leaguefetch.refresh(get=lambda *_a, **_k: Resp(ninja(["Next One"] + NINJA_NEXT)), newest="1.1.0.0.1",
                                  today="2027-06-01")
        self.assertEqual(got[-1], {"name": "Next One", "first_seen": "2027-06-01", "version": ""})
        self.save.assert_called_once()


class Watch(unittest.TestCase):
    """The daily game data job's alert to Worm in Discord."""

    def test_nothing_wrong(self):
        self.assertEqual(W.alert(NINJA_NOW, "", "1.0.0.2.4", BASE), "")

    def test_list_unreadable(self):
        text = W.alert([], "the community server answered 503", "1.0.0.2.4", BASE)
        self.assertIn("couldn't be read", text)
        self.assertIn("503", text)
        self.assertIn("league list couldn't be read", W.alert(["Standard"], "", "1.0.0.2.4", BASE))

    def test_new_patch_no_league_yet(self):
        self.assertIn("1.1.0.0.1 has no league name", W.alert(NINJA_NOW, "", "1.1.0.0.1", BASE))
        self.assertEqual(W.alert(NINJA_NEXT, "", "1.1.0.0.1", BASE), "", "poe.ninja has it: the apps learn it")

    def test_fetch_problem_words(self):
        self.assertEqual(W.fetch(get=lambda *_a, **_k: Resp({}, 503)), ([], "the community server answered 503"))

        def boom(*_a, **_k):
            raise TimeoutError()
        self.assertEqual(W.fetch(get=boom), ([], "TimeoutError"))
        self.assertEqual(W.fetch(get=lambda *_a, **_k: Resp(ninja(NINJA_NOW)))[0], NINJA_NOW)

    def test_post_to_discord(self):
        sent = []
        self.assertTrue(W.post("hello", hook="https://discord.example/hook", send=lambda u, **k: sent.append((u, k))))
        self.assertEqual(sent[0][1]["json"], {"content": "hello", "allowed_mentions": {"parse": [], "users": []}})
        self.assertFalse(W.post("hello", hook=""), "no secret: printed only")


if __name__ == "__main__":
    unittest.main()
