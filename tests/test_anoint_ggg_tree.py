"""tools/build_anointdata.py reads GGG's own passive tree export (grindinggear/poe2-skilltree-export data.json): its
recipes name emotions by item and its stat lines mark keywords; both come out as the rows the app reads."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILDER = os.path.join(ROOT, "tools", "build_anointdata.py")


class GggTree(unittest.TestCase):
    def test_rows_from_ggg_export(self):
        with tempfile.TemporaryDirectory() as d:
            tree = {"nodes": {"root": {"out": []},
                              "1": {"name": "Cataclysm", "isNotable": True,
                                    "recipe": ["LiquidEnvy", "ConcentratedLiquidSuffering", "PotentLiquidContempt"],
                                    "stats": ["Your [MoltenFissure|Molten Fissures] [Aftershock] every 4 seconds"]}}}
            items = {"Metadata/Items/Currency/DistilledEmotion1": {"name": "Liquid Envy"},
                     "Metadata/Items/Currency/DistilledEmotion2": {"name": "Concentrated Liquid Suffering"},
                     "Metadata/Items/Currency/EndgameDistilledEmotion1": {"name": "Potent Liquid Contempt"}}
            with open(os.path.join(d, "data.json"), "w") as f:
                json.dump(tree, f)
            with open(os.path.join(d, "base_items.json"), "w") as f:
                json.dump(items, f)
            subprocess.run([sys.executable, BUILDER, "data.json", "base_items.json", "--version", "1.0.0"], cwd=d,
                           check=True, capture_output=True)
            with open(os.path.join(d, "data", "anointdata.json"), encoding="utf-8") as f:
                out = json.load(f)
        self.assertEqual(out["version"], "1.0.0")
        self.assertEqual(out["rows"], [["Cataclysm", ["Envy", "Suffering", "Contempt"],
                                        "Your Molten Fissures Aftershock every 4 seconds"]])
        self.assertIn("grindinggear/poe2-skilltree-export", out["source"])


if __name__ == "__main__":
    unittest.main()
