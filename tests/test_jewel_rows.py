import unittest

from soe2.core.jewel_rows import jewel_rows, next_sort

BASES = ["Ruby", "Emerald", "Time-Lost Ruby", "Diamond"]
UNIQ = [("unique:voices", "Voices"), ("unique:heroic tragedy", "Heroic Tragedy")]


class JewelRows(unittest.TestCase):
    def labels(self, rows):
        return [r[2] for r in rows]

    def test_name_a_to_z_mixes_types_and_uniques(self):
        rows = jewel_rows(BASES, UNIQ)
        self.assertEqual(self.labels(rows), ["Diamond", "Emerald", "Heroic Tragedy", "Ruby", "Time-Lost Ruby",
                                             "Voices"])
        self.assertEqual(rows[2], ("unique", "unique:heroic tragedy", "Heroic Tragedy"))
        self.assertEqual(rows[0], ("base", "Diamond", "Diamond"))

    def test_name_z_to_a(self):
        self.assertEqual(self.labels(jewel_rows(BASES, UNIQ, "name", True))[0], "Voices")

    def test_unique_puts_uniques_together(self):
        self.assertEqual(self.labels(jewel_rows(BASES, UNIQ, "unique")),
                         ["Heroic Tragedy", "Voices", "Diamond", "Emerald", "Ruby", "Time-Lost Ruby"])
        self.assertEqual(self.labels(jewel_rows(BASES, UNIQ, "unique", True)),
                         ["Diamond", "Emerald", "Ruby", "Time-Lost Ruby", "Heroic Tragedy", "Voices"])

    def test_no_uniques(self):
        self.assertEqual(self.labels(jewel_rows(["Ruby", "Diamond"], [])), ["Diamond", "Ruby"])

    def test_heading_clicks(self):
        self.assertEqual(next_sort(("name", False), "name"), ("name", True))
        self.assertEqual(next_sort(("name", True), "unique"), ("unique", False))


if __name__ == "__main__":
    unittest.main()
