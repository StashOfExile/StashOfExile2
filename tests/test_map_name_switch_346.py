"""3.4.6 owner, 1 Dec: Map name has its own switch on Overlay › On the Overlay, apart from Map timer."""
import unittest
from types import SimpleNamespace

from soe2 import ova8, merged_page, tracker_page


class Host(ova8.OverlayA8):
    def __init__(self, lines):
        self.lines = lines
        self.tk_session = SimpleNamespace(where={"kind": "map"}, ended=None, maps=[])

    def ov_lines(self):
        return dict(self.lines)

    def rank_text(self, where):
        return ""


class MapName(unittest.TestCase):
    N = {"where": "The Patriarch Halls", "map": "3:12"}

    def test_its_own_switch(self):
        self.assertIn(("where", "Map name"), tracker_page.LINE_NAMES)
        keys = [k for k, _l in tracker_page.LINE_NAMES]
        self.assertEqual(keys.index("where"), keys.index("map") + 1, "right under Map timer")

    def test_name_and_timer_apart(self):
        both = Host({"map": True, "where": True}).a8_texts(self.N, True)
        self.assertEqual((both["a8_place"], both["a8_timer"]), ("The Patriarch Halls", "3:12"))
        name = Host({"map": False, "where": True}).a8_texts(self.N, True)
        self.assertEqual((name["a8_place"], name["a8_timer"]), ("The Patriarch Halls", ""))
        timer = Host({"map": True, "where": False}).a8_texts(self.N, True)
        self.assertEqual((timer["a8_place"], timer["a8_timer"]), ("", "3:12"))

    def test_not_forced_off_any_more(self):
        import inspect
        self.assertNotIn('ln["where"] = False', inspect.getsource(merged_page.MergedPage.ov_lines)
                         if hasattr(merged_page, "MergedPage") else inspect.getsource(merged_page))


if __name__ == "__main__":
    unittest.main()
