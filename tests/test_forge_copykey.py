"""r188 round 2: the copy key's one read goes to Make an Item or Craft Cost Tracker only while that page is in front
of the player and takes the copy. Otherwise every copy goes on to Price Checks exactly as before.

    python3.12 -m unittest tests.test_forge_copykey"""
import types
import unittest
from unittest import mock

from soe2 import app as A
from soe2 import utilities_page as U
from soe2.ui import itempaste as IP

GID = 7
ITEM = "Item Class: Rings\nRarity: Rare\nDoom Grasp\nSapphire Ring\n--------\nItem Level: 82\n"


class Root:
    def __init__(self, state="normal"):
        self._state, self.binds = state, {}

    def state(self):
        return self._state

    def bind(self, ev, fn, add=None):
        self.binds[ev] = fn


def fake(page="makeitem", takes=True, root_state="normal", drawer=None, all_hidden=False, pc_gid=None):
    """An app as page mode keeps it: minimized leaves the page's window "open" and the page active; only the main
    window's state says so. The Drawer put away leaves the page active too."""
    seen = {"forge": [], "pc": []}
    view = types.SimpleNamespace(take_copy=lambda t: (seen["forge"].append(t), "Make an Item" if takes else None)[1])
    shell = types.SimpleNamespace(active=page, windows={page: types.SimpleNamespace(state_="open")},
                                  modules={page: types.SimpleNamespace(view=view)})
    if all_hidden:
        shell._all_hidden = True
    f = types.SimpleNamespace(shell=shell, root=Root(root_state), in_tray=False, _forge_root_state=root_state,
                              pc_timing=types.SimpleNamespace(gid=pc_gid, done=True) if pc_gid else None,
                              status_text="", status_until=0, last_clip=None, last_heard=0, pc_missed=None,
                              w_counting=False)
    if drawer:
        f.drawer_st = types.SimpleNamespace(visible=drawer)
    f._clip_ignored = lambda t: False
    f.mm_new_wants = lambda t: False
    f.mm_new_capturing = lambda: False
    f.fd_capturing = f.fl_capturing = f.fl_ed_open = lambda: False
    f.wealth_takes = lambda t: False
    f.pc_wants = lambda t: True
    f.pc_take = lambda t: seen["pc"].append(t)
    f.gate_ok = lambda t: False
    f.log_error = lambda *a: None
    f.lang_card = lambda *a: None
    return f, seen


def read_once(f):
    with mock.patch.object(A.clipread, "take", lambda gid: ITEM), mock.patch.object(A.clipread, "say",
                                                                                   lambda *a: None):
        return A.App.clip_read_once(f, GID)


class ReadGoesWhere(unittest.TestCase):
    def test_page_in_front_takes_it(self):
        f, seen = fake()
        self.assertEqual(read_once(f), "Make an Item")
        self.assertEqual((len(seen["forge"]), seen["pc"]), (1, []))

    def test_rejected_copy_falls_through_to_price_checks(self):
        f, seen = fake(takes=False)
        self.assertEqual(read_once(f), "Price Checks")
        self.assertEqual(len(seen["pc"]), 1)

    def test_minimized_in_page_mode_goes_to_price_checks(self):
        f, seen = fake(root_state="iconic")
        self.assertEqual(read_once(f), "Price Checks")
        self.assertEqual(seen["forge"], [])

    def test_drawer_put_away_goes_to_price_checks(self):
        f, seen = fake(drawer="away")
        self.assertEqual(read_once(f), "Price Checks")
        self.assertEqual(seen["forge"], [])

    def test_all_hidden_or_tray_goes_to_price_checks(self):
        f, seen = fake(all_hidden=True)
        self.assertEqual(read_once(f), "Price Checks")
        f, seen = fake()
        f.in_tray = True
        self.assertEqual(read_once(f), "Price Checks")
        self.assertEqual(seen["forge"], [])

    def test_price_check_key_is_never_diverted(self):
        f, seen = fake(pc_gid=GID)
        self.assertEqual(read_once(f), "Price Checks")
        self.assertEqual(seen["forge"], [])

    def test_another_page_goes_to_price_checks(self):
        f, seen = fake(page="wealth")
        self.assertEqual(read_once(f), "Price Checks")


class ClipWanted(unittest.TestCase):
    """Whether a copy key press grants a read at all (the key watcher's thread)."""

    def wanted(self, f, alt, price_on=True, pc_ctrl_c=True, listen=True):
        sets = dict(U.SETTINGS, pc_ctrl_c=pc_ctrl_c, listen=listen)
        with mock.patch("soe2.features.on", lambda k: price_on), \
                mock.patch("soe2.pricecheck_page.pc_key_is_copy", lambda: True), \
                mock.patch.dict(U.SETTINGS, sets):
            return U.UtilitiesPage.clip_wanted(f, alt)

    def test_price_checking_off_no_read_unless_forge_in_front(self):
        f, _ = fake(page="wealth")
        self.assertFalse(self.wanted(f, False, price_on=False))
        f, _ = fake(root_state="iconic")
        self.assertFalse(self.wanted(f, False, price_on=False), "minimized: the page isn't in front")
        f, _ = fake(drawer="away")
        self.assertFalse(self.wanted(f, False, pc_ctrl_c=False), "Drawer put away")
        f, _ = fake()
        self.assertTrue(self.wanted(f, False, price_on=False))

    def test_both_copy_keys_feed_the_page_listen_on_or_off(self):
        f, _ = fake()
        self.assertTrue(self.wanted(f, True, listen=False))
        self.assertTrue(self.wanted(f, True, listen=True))

    def test_as_before_without_forge(self):
        f, _ = fake(page="wealth")
        self.assertFalse(self.wanted(f, True, listen=False))
        self.assertTrue(self.wanted(f, True, listen=True))
        self.assertTrue(self.wanted(f, False))


class Watch(unittest.TestCase):
    def test_map_and_unmap_keep_the_state_for_the_key_thread(self):
        root = Root("normal")
        app = types.SimpleNamespace(root=root)
        IP.watch(app)
        self.assertEqual(app._forge_root_state, "normal")
        root._state = "iconic"
        root.binds["<Unmap>"]()
        self.assertEqual(app._forge_root_state, "iconic")
        self.assertFalse(IP.in_front(types.SimpleNamespace(root=root, shell=None, _forge_root_state="iconic")))


if __name__ == "__main__":
    unittest.main()
