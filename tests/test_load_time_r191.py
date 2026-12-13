"""r191 owner: Mod Lab and the other pages were slow to open. The faster paths give the same answers as before."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import gearbook as GB  # noqa: E402
from soe2 import ratemods as RM  # noqa: E402
from soe2 import ratemods_page  # noqa: E402
from soe2 import sidebar  # noqa: E402


def slow_class_mods(cls):
    """class_mods' old way: every base's tags checked for every mod - the answer to match."""
    from soe2 import gamedata
    W = GB._ws()
    ee2 = ((gamedata.load().get("classes") or {}).get(cls) or {}).get("ee2")
    tagsets = [set(b["t"]) for b in W.data().get("bases") or [] if b["c"] == ee2]
    return {tpl for tpl, entries in (W.data().get("mods") or {}).items()
            if any(any(W.weight(e["s"], t) > 0 for t in tagsets) for e in entries)}


class LoadTime(unittest.TestCase):
    def test_class_mods_match_the_old_way(self):
        for cls in ("helmet", "ring", "bow"):
            GB._CACHE.pop(("mods", cls, None, ()), None)
            got = {r["key"] for r in GB.class_mods(cls)}
            want = {GB.gear_key(cls, line) for tpl in slow_class_mods(cls) for line in tpl.split(" / ")}
            self.assertEqual(got, want, cls)

    def test_a_newly_priced_unique_shows_up(self):
        seen = {}
        with mock.patch.object(GB, "store", lambda: seen):
            before = GB.all_uniques()
            self.assertIsNone(GB.unique_name("zz new thing"))
            seen["Zz New Thing"] = {"lines": {}}
            self.assertEqual(GB.all_uniques(), sorted(before + ["Zz New Thing"], key=str.lower))
            self.assertEqual(GB.unique_name("zz new thing"), "Zz New Thing")
            self.assertEqual(RM.set_label("unique:zz new thing"), "Zz New Thing")

    def test_unique_list_filter_matches_the_rows(self):
        """rm_has_mods says yes exactly when rm_entries has a row: fixed lines, Doesn't affect price, admin hidden."""
        class H(ratemods_page.RateModsPage):
            records = {}
        rows = {"A": [{"key": "a1", "text": "Has no number"}],
                "B": [{"key": "b1", "text": "+10 to Strength"}],
                "C": [{"key": "c1", "text": "+10 to Dexterity"}],
                "D": [{"key": "d1", "text": "+10 to Intelligence"}]}
        with mock.patch("soe2.gearbook.store", lambda: {n: {} for n in rows}), \
                mock.patch("soe2.gearbook.classes", lambda: []), \
                mock.patch("soe2.gearbook.unique_rows", lambda name: rows.get(name, [])), \
                mock.patch("soe2.ratemods.not_price", lambda: {"c1"}), \
                mock.patch("soe2.datareports.hidden", lambda page: {"d1"}):
            h = H()
            gone = {"c1", "d1"}
            for n in rows:
                s = f"unique:{n.lower()}"
                self.assertEqual(h.rm_has_mods(s, gone), bool(h.rm_entries(s)), n)
            self.assertEqual([lab for s, lab in h.rm_sets() if s.startswith("unique:")], ["B"])

    def test_gear_mods_kept_until_a_check_is_added(self):
        class H(ratemods_page.RateModsPage):
            records = {}
        h = H()
        calls = []
        with mock.patch.object(ratemods_page.RateModsPage, "_rm_gear_mods", lambda self, s: calls.append(s) or [("k", "t")]):
            h.rm_gear_mods("unique:x")
            h.rm_gear_mods("unique:x")
            self.assertEqual(len(calls), 1)
            h.records = {1: {}}
            h.rm_gear_mods("unique:x")
            self.assertEqual(len(calls), 2, "a new price check counts again")

    def test_sidebar_draws_once_while_a_page_opens(self):
        side = sidebar.Sidebar.__new__(sidebar.Sidebar)
        drawn = []
        side._redraw = lambda: drawn.append(1)
        with side.hold():
            side.redraw()
            with side.hold():
                side.redraw()
            side.redraw()
            self.assertEqual(drawn, [])
        self.assertEqual(drawn, [1])
        side.redraw()
        self.assertEqual(drawn, [1, 1])
        with side.hold():
            pass
        self.assertEqual(drawn, [1, 1], "nothing asked, nothing drawn")


if __name__ == "__main__":
    unittest.main()
