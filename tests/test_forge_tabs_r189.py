"""r189 owner: The Forge did not get the same header tabs as the other pages. Its pages - Tablets and Jewels, Make
an Item, Craft Cost Tracker - show in the Drawer's one tab row, drawer_page.DrawerTabs, as Price Checks' tabs do.
The page header no longer draws its own copy with a check mark.

    DISPLAY=:88 python3.12 -m unittest tests.test_forge_tabs_r189"""
import os
import sys
import tkinter as tk
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from soe2 import drawer_page as DP, shell as SH  # noqa: E402
from soe2.modules.craftcost import CraftCost  # noqa: E402
from soe2.modules.crafthelper import CraftHelper  # noqa: E402
from soe2.modules.makeitem import MakeItem  # noqa: E402

PAGE = next(c for c in vars(DP).values() if isinstance(c, type) and hasattr(c, "drawer_tab_where"))
FORGE = ["Tablets and Jewels", "Make an Item", "Craft Cost Tracker"]


class Shell(SH.Shell):
    """Just the pages: The Forge's three and Price Checks with its own tabs."""

    def __init__(self):
        self.modules = {m.key: m for m in (CraftHelper.__new__(CraftHelper), MakeItem.__new__(MakeItem),
                                           CraftCost.__new__(CraftCost))}
        self.modules["pricecheck"] = types.SimpleNamespace(key="pricecheck", title="Price Checks", parent=None)
        self.tabs = {"pricecheck": types.SimpleNamespace(btns=["Check", "History", "Favorites"], value="History")}
        self.tab_homes = {"pricecheck": "Check"}
        self.opened = []

    def visible(self, mod):
        return True

    def open(self, key, save=True):
        self.opened.append(key)

    def open_tab(self, key, title):
        self.opened.append((key, title))


class App(PAGE):
    def __init__(self):
        self.shell = Shell()


class Tabs(unittest.TestCase):
    def test_the_forge_pages_are_its_tabs(self):
        a = App()
        for key in ("crafthelper", "makeitem", "craftcost"):
            self.assertEqual(a._drawer_tab_list(key), FORGE, key)
        self.assertEqual(a._drawer_tab_now("makeitem"), "Make an Item")
        self.assertEqual(a._drawer_tab_now("crafthelper"), "Tablets and Jewels")

    def test_a_click_opens_that_page(self):
        a = App()
        a._drawer_tab_open("crafthelper", "Craft Cost Tracker")
        a._drawer_tab_open("crafthelper", "Tablets and Jewels")          # the page that is open: nothing to do
        self.assertEqual(a.shell.opened, ["craftcost"])

    def test_price_checks_keeps_its_own_tabs(self):
        a = App()
        self.assertEqual(a._drawer_tab_list("pricecheck"), ["Check", "History", "Favorites"])
        self.assertEqual(a._drawer_tab_now("pricecheck"), "History")
        a._drawer_tab_open("pricecheck", "Favorites")
        self.assertEqual(a.shell.opened, [("pricecheck", "Favorites")])

    def test_a_page_alone_has_no_tabs(self):
        a = App()
        a.shell.modules["mapprofit"] = types.SimpleNamespace(key="mapprofit", title="Map Profit", parent=None)
        self.assertEqual(a._drawer_tab_list("mapprofit"), [])


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform == "win32", "needs a display")
class Drawn(unittest.TestCase):
    def test_one_tab_row_and_no_check_mark_in_the_header(self):
        from soe2 import style as S, themes as TH
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.geometry("700x300+0+0")
        S.apply_look(TH.DEFAULT, root)
        a = App()
        row = DP.DrawerTabs(root, a, "makeitem")
        row.pack(fill="x")
        root.update()
        row.paint()
        words = [row.itemcget(i, "text") for i in row.find_all() if row.type(i) == "text"]
        self.assertEqual(words, FORGE, "the shared tab row, no check mark")
        bold = [row.itemcget(i, "text") for i in row.find_all() if row.type(i) == "text"
                and "bold" in str(row.itemcget(i, "font"))]
        self.assertEqual(bold, ["Make an Item"], "the open page")
        row._click(types.SimpleNamespace(x=row.hits[2][0] + 4))
        self.assertEqual(a.shell.opened, ["craftcost"])
        pb = SH.PageBar.__new__(SH.PageBar)
        tk.Canvas.__init__(pb, root, width=700, height=96)
        pb.win = types.SimpleNamespace(key="makeitem", title="Make an Item", shell=a.shell)
        a.shell.where = lambda k: "Codex › The Forge"
        a.shell.app = types.SimpleNamespace(drawer_look_on=lambda: True)
        pb.place(x=0, y=120, width=700)
        root.update()
        pb.paint()
        texts = [pb.itemcget(i, "text") for i in pb.find_all() if pb.type(i) == "text"]
        self.assertFalse([t for t in texts if t.startswith("✓") or t in FORGE[:1] + FORGE[2:]], texts)


if __name__ == "__main__":
    unittest.main()
