"""3.4.1 owner: Map Boss reads text near the mouse only in a map or on the Atlas. In your hideout or a town, a press
reads only a tooltip under the mouse: with no tooltip frame there, nothing is read. One press is still one picture.

    python3.12 -m unittest tests.test_mapboss_tooltip_341"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image  # noqa: E402

from soe2 import hover_page as HP, mapboss_page as MPG, remnant as RM, screenread as SR  # noqa: E402


def MPG_cls():
    return next(c for c in vars(MPG).values() if isinstance(c, type) and hasattr(c, "mapboss_look_job"))


class MapBossTooltip(unittest.TestCase):
    def run_job(self, tip):
        cls = MPG_cls()
        app = type("A", (cls,), {"mb_on": lambda self: True, "__init__": lambda self: None})()
        app.mb_ocr = True
        job = app.mapboss_look_job({"area": "hideout", "g": (0, 0, 1920, 1080), "ptr": (900, 500)})
        self.assertIsNotNone(job)
        _name, work, _done = job
        read = []
        with mock.patch.object(SR, "capture", return_value=Image.new("RGB", (1920, 1080))) as cap, \
                mock.patch.object(HP, "find_tooltip", return_value=tip), \
                mock.patch.object(RM, "ocr", side_effect=lambda img: read.append(img.size) or []):
            work()
        return cap.call_count, read

    def test_no_tooltip_reads_no_text(self):
        pics, read = self.run_job(None)
        self.assertEqual(read, [])
        self.assertLessEqual(pics, 1)

    def test_a_tooltip_is_read_alone(self):
        pics, read = self.run_job((10, 20, 210, 120))
        # the frame found alone; r152: then the same frame with the title band above it (0.10 of the game high),
        # for a corrupted or unique map whose title sits outside the frame - never the whole part round the mouse
        self.assertEqual(read, [(200, 100), (200, 120)])
        self.assertLessEqual(pics, 1)

    def test_no_job_outside_a_map_hideout_or_town(self):
        cls = MPG_cls()
        app = type("A", (cls,), {"mb_on": lambda self: True, "__init__": lambda self: None})()
        app.mb_ocr = True
        self.assertIsNone(app.mapboss_look_job({"area": "other", "g": (0, 0, 1920, 1080), "ptr": (1, 1)}))



class AtlasNodeBelow(unittest.TestCase):
    """r148: an Atlas node's panel opens below the node: the Atlas check looks there too; item tooltips don't."""
    def test_region_reaches_below(self):
        from soe2 import hover_page as HP
        game, ptr = (0, 0, 2560, 1440), (1280, 400)
        self.assertLess(HP.region(ptr, game)[3], 500)                       # item tooltips: above the mouse
        self.assertGreater(HP.region(ptr, game, HP.ATLAS_AROUND)[3], 1000)  # the node's panel: below it

    def test_mapboss_uses_it(self):
        import inspect
        from soe2 import mapboss_page
        self.assertIn("HP.region(ptr, g, HP.ATLAS_AROUND)", inspect.getsource(mapboss_page))


if __name__ == "__main__":
    unittest.main()
