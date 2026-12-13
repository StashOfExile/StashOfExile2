"""i0502 first-time-user pass, item 10: the Drawer's rail names each page by its one name from names.py, never a
short name such as Rates, Insights or Strats."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import names  # noqa: E402
from soe2.sidebar import Sidebar  # noqa: E402


class Rail(unittest.TestCase):
    def test_every_page_by_its_one_name(self):
        from soe2 import modules as M
        mods = {m.key: m for m in M.all_modules()} if hasattr(M, "all_modules") else None
        if not mods:
            import importlib
            import pkgutil
            mods = {}
            for info in pkgutil.iter_modules(M.__path__):
                mod = importlib.import_module(f"soe2.modules.{info.name}")
                for v in vars(mod).values():
                    if isinstance(v, type) and getattr(v, "key", None) and getattr(v, "title", None):
                        mods[v.key] = v
        fake = type("S", (), {"shell": type("Sh", (), {"modules": mods})()})()
        checked = 0
        for k, title in names.PAGES.items():
            if k in mods:
                self.assertEqual(Sidebar.rail_label(fake, k), title, k)
                checked += 1
        self.assertGreater(checked, 10)
        for short in ("Rates", "Insights", "Strats"):
            self.assertNotIn(short, [Sidebar.rail_label(fake, k) for k in mods])


if __name__ == "__main__":
    unittest.main()
