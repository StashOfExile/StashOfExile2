"""Owner, 9 Dec: "Clicking a favorite shows it, user must click search if they want to request trade site
information as per GGG rules. Make sure this is the case for regex favorites also."

A pick in Price Checks › Favorites, by click or arrow key, only shows the favorite. A pick in Regex › Favorites
copies, pastes and searches nothing."""
import inspect
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from soe2 import favorites_page, regex_page  # noqa: E402


class _Store:
    def __init__(self, favs):
        self.favs = {f["id"]: f for f in favs}
        self.items, self.groups = list(favs), []

    def get(self, fid):
        return self.favs.get(fid)


class _Btn:
    def config(self, **kw):
        pass


class _Host(favorites_page.FavoritesPage):
    """FavoritesPage with the drawing stubbed out: only what a pick asks for is recorded."""

    def __init__(self, favs):
        self._store = _Store(favs)
        self.records, self.next_id, self.dirty = {}, 1, False
        self.fav_res, self.fav_busy = {}, set()
        self.asked = []

    def favs(self):
        return self._store

    def reprice(self, rids):
        self.asked.append(("reprice", list(rids)))

    def search_press(self, rids):                          # (App.search_press: nothing waits or runs here)
        self.reprice(rids)

    def fav_search_link(self, f):
        self.asked.append(("link", f["id"]))

    def pcv_card(self, v, rec):
        return None, None

    def pcv_list(self, v, rec):
        pass

    def pcv_entries(self, *a, **k):
        pass

    def fav_link_card(self, v, f):
        pass

    def _fav_note(self, v, f):
        pass


def _view():
    return types.SimpleNamespace(rid=None, search_btn=None, head_open=_Btn(), open_btn=_Btn())


ITEM = {"id": "a", "kind": "item", "name": "Ring", "item": {}, "last": {"price": "3 div", "ts": 1.0}}
LINK = {"id": "b", "kind": "link", "name": "Belt", "query": {}}


class PriceCheckFavorites(unittest.TestCase):
    def setUp(self):
        self.h = _Host([ITEM, LINK])
        self._was = favorites_page.FV.unpack_item
        favorites_page.FV.unpack_item = lambda packed: {}

    def tearDown(self):
        favorites_page.FV.unpack_item = self._was

    def test_picking_an_item_favorite_does_not_search(self):
        self.h._fav_show_into(_view(), ITEM, True, False)
        self.assertEqual(self.h.asked, [], "a pick only shows it")
        rec = next(iter(self.h.records.values()))
        self.assertEqual(rec["state"], "idle", "not waiting in line for a search")
        self.assertEqual(rec["fav_last"]["price"], "3 div", "its last price can be shown")

    def test_picking_a_link_favorite_does_not_search(self):
        self.h._fav_show_into(_view(), LINK, True, False)
        self.assertEqual(self.h.asked, [])

    def test_search_still_searches(self):
        self.h.fav_sel = "a"
        self.h.fav_search()
        self.h.fav_sel = "b"
        self.h.fav_search()
        self.assertEqual([k for k, _v in self.h.asked], ["reprice", "link"])

    def test_no_double_click_search(self):
        src = inspect.getsource(favorites_page.FavoritesPage)
        self.assertNotIn("<Double-1>", src, "two clicks are still clicks: only Search or Enter search")


class RegexFavorites(unittest.TestCase):
    def test_a_pick_only_grays_the_buttons(self):
        src = inspect.getsource(regex_page.RegexPage)
        self.assertIn('tv.bind("<<TreeviewSelect>>", lambda e: self.rx_fav_greys(), add="+")', src)
        greys = inspect.getsource(regex_page.RegexPage.rx_fav_greys)
        for word in ("clipboard", "paste", "write_text", "search", "net"):
            self.assertNotIn(word, greys.replace("rx_fav_search", ""), word)

    def test_rx_fav_greys_writes_nothing(self):
        calls = []

        class H(regex_page.RegexPage):
            def __init__(self):
                pass

            def _rx_sel_rows(self):
                return [{"name": "x", "_origin": "mine", "state": {}}]

            def _rx_one_mine(self):
                return True

            def _rx_post(self):
                return None

            def share_tool_greys(self, btns, on, post=None):
                calls.append(sorted(k for k, v in on.items() if v))

            def share_can_delete(self, post):
                return False
        H().rx_fav_greys()
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
