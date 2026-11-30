"""3.3.3: the Stash Tab Sale reaches players on the Calendar once an admin confirms the board's draft."""
import unittest

from soe2 import calendar_data as CD


class SaleKind(unittest.TestCase):
    def test_a_live_sale_from_the_board_is_kept(self):
        row = {"id": "b7", "kind": "sale", "name": "Stash Tab Sale", "start": 1796342400, "end": 1796688000,
               "link": "", "note": "Estimated from the 3-week pattern.", "by": "Official"}
        kept = CD.clean_board_rows([row])
        self.assertEqual([e["kind"] for e in kept], ["sale"])

    def test_the_sale_has_a_mark_and_a_word(self):
        self.assertEqual(CD.label({"kind": "sale"}), "% Stash Tab Sale")
        self.assertIn("sale", CD.FILTER_WORDS)


if __name__ == "__main__":
    unittest.main()
