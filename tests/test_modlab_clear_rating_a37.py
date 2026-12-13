"""Mod Lab: a click on your own lit letter removes your rating, on the card and in the side panel. Removing one is not
counted as rated today, and the card stays on that mod.

    DISPLAY=:88 python3.12 -m unittest tests.test_modlab_clear_rating_a37          (or tests/runall.sh)"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="soe2-clr-")
os.environ["HOME"] = os.environ["APPDATA"] = HOME
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from soe2 import ratemods as RM               # noqa: E402
from soe2.ratemods_page import RateModsPage   # noqa: E402


class FakeCv:
    def __init__(self):
        self.acts, self.tips = {}, {}

    def c(self, role):
        return "#202020"

    def card(self, *a, **k):
        return None

    def text(self, *a, **k):
        return None


def page():
    h = RateModsPage.__new__(RateModsPage)
    h.calls = []
    h.rm_rate = lambda g: h.calls.append(("rate", g))
    h.rm_clear = lambda: h.calls.append(("clear",))
    h.rm_rate_one = lambda e, g: h.calls.append(("one", g))
    return h


@mock.patch("soe2.ratemods_page.letter_color", lambda g, bg=None: "#808080")
@mock.patch("soe2.ratemods_page.text_on", lambda c: "#000000")
class LitLetterClears(unittest.TestCase):
    def test_lit_letter_on_the_card_clears(self):
        h, cv = page(), FakeCv()
        h._rm_letter(cv, 0, 0, 40, 40, "B", True, None, "tip")
        h._rm_letter(cv, 50, 0, 40, 40, "A", False, None, "tip A")
        cv.acts["rate:B"]()
        cv.acts["rate:A"]()
        self.assertEqual(h.calls, [("clear",), ("rate", "A")])
        self.assertEqual(cv.tips["rate:B"], "Clear my rating")
        self.assertEqual(cv.tips["rate:A"], "tip A")

    def test_lit_letter_in_the_side_panel_clears(self):
        h, cv = page(), FakeCv()
        e = {"keys": ["k1"]}
        h._rm_letter(cv, 0, 0, 40, 40, "S", True, None, "tip", fn=lambda: h.rm_rate_one(e, "S"),
                     tag="side:rate:S", clear=lambda: h.rm_rate_one(e, None))
        cv.acts["side:rate:S"]()
        self.assertEqual(h.calls, [("one", None)])
        self.assertEqual(cv.tips["side:rate:S"], "Clear my rating")


class ClearKeepsTheCard(unittest.TestCase):
    def test_clear_stays_on_the_mod_and_is_not_counted(self):
        h = RateModsPage.__new__(RateModsPage)
        e = {"keys": ["k1"], "text": "Mod"}
        h.rm_current = lambda: e
        h.rm_i, h.rm_q = 0, [e, {"keys": ["k2"]}]
        h.records, h.rm_set = {}, "gear:ring"
        h._rm_recount = h._rm_rules_later = h._rm_redraw = lambda *a: None
        with mock.patch.object(RM, "apply") as ap, mock.patch.object(RM, "note_rated") as nr:
            h.rm_clear()
        ap.assert_called_once_with(["k1"], None)
        nr.assert_not_called()
        self.assertEqual(h.rm_i, 0)


class GroupLetterClears(unittest.TestCase):
    def setUp(self):
        self.h = h = RateModsPage.__new__(RateModsPage)
        h.rm_set, h.calls = "gear:gloves", []
        h._rm_roll_changed = lambda key: h.calls.append(("changed", key))
        h._rm_redraw = lambda: h.calls.append(("redraw",))
        h.rm_clear = lambda: h.calls.append(("clear",))

    def test_own_group_letter_goes_back_to_following_the_mod(self):
        groups = [{"grade": None}, {"grade": "A"}, {"grade": None}]
        with mock.patch.object(RM, "roll_groups", lambda s, k: groups), \
                mock.patch.object(RM, "current", lambda keys: "B"), \
                mock.patch.object(RM, "set_group_grade") as sg, mock.patch.object(RM, "same_again") as sa:
            self.h.rm_group_clear("k1", 1)
        sg.assert_called_once_with("k1", 1, None, mod_grade="B")
        sa.assert_not_called()
        self.assertNotIn(("clear",), self.h.calls)

    def test_letter_from_the_mod_clears_the_whole_rating(self):
        groups = [{"grade": None}, {"grade": "A"}, {"grade": None}]
        with mock.patch.object(RM, "roll_groups", lambda s, k: groups), \
                mock.patch.object(RM, "set_group_grade") as sg, mock.patch.object(RM, "same_again") as sa:
            self.h.rm_group_clear("k1", 0)
        sa.assert_called_once_with("k1")
        sg.assert_not_called()
        self.assertEqual(self.h.calls[-1], ("clear",))


class RemovedRatingLeavesTheBoard(unittest.TestCase):
    def test_a_cleared_rating_is_sent_as_a_removed_vote(self):
        from soe2 import communitymods as CM
        key = "gear:gloves:# to accuracy rating"
        with mock.patch.object(RM, "save_json", lambda *a, **k: True), \
                mock.patch.dict(RM.RULES, {}, clear=False), mock.patch.dict(RM.TIERS, {}, clear=False):
            RM.apply([key], "S")
            sent = {key: RM.RULES[key]}
            RM.apply([key], None)
            self.assertNotIn(key, RM.RULES)
            self.assertIn({"key": key, "value": None}, CM.vote_changes(dict(RM.RULES), sent))


if __name__ == "__main__":
    unittest.main()
