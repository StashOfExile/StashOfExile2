"""Map Library: the sorted heading shows ▲ or ▼, and a number column's first click lists the highest first."""
import unittest

from soe2.maplib_page import MapLibraryPage


class Tv:
    def __init__(self):
        self.text = {}

    def heading(self, cid, text=None):
        self.text[cid] = text


class Marks(unittest.TestCase):
    def page(self):
        p = MapLibraryPage.__new__(MapLibraryPage)
        p.ml_tv, p.ml_titles, p.ml_sort = Tv(), {"map": "Map", "runs": "Your runs", "best": "Best"}, ("map", False)
        p.ml_fill = lambda: None
        return p

    def test_words_then_numbers_then_times(self):
        p = self.page()
        p.ml_sort_by("runs")
        self.assertEqual(p.ml_tv.text, {"map": "Map", "runs": "Your runs ▼", "best": "Best"})
        p.ml_sort_by("runs")
        self.assertEqual(p.ml_tv.text["runs"], "Your runs ▲")
        p.ml_sort_by("map")
        self.assertEqual((p.ml_tv.text["map"], p.ml_tv.text["runs"]), ("Map ▲", "Your runs"))
        p.ml_sort_by("best")
        self.assertEqual(p.ml_tv.text["best"], "Best ▲", "times: fastest first")


if __name__ == "__main__":
    unittest.main()
