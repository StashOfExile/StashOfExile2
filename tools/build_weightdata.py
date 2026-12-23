"""Build weightdata.json from Krakenbul's WEIGHTS_ILVLS sheet (public, credit Krakenbul and the Prohibited Library).

    python3 tools/build_weightdata.py <path to WEIGHTS_ILVLS_x.xlsx>

Output: {"source", "bases": {"RING": {"p": {"# to maximum life": [[ilvl, weight], ...T1 first]}, "s": {...}}}}.
Mod names are lower case, without a leading "+", so they match the app's mod templates."""
import json
import os
import sys

import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.datafiles import repo_file  # noqa: E402 - after the path setup above


def key(name):
    return str(name).strip().lstrip("+").lower()


def main(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    weights = list(wb["WEIGHTS"].iter_rows(values_only=True))[1:]
    ilvls = list(wb["ILVLS"].iter_rows(values_only=True))[1:]
    bases = {}
    for w, i in zip(weights, ilvls):
        if not w[0] or not w[2] or w[1] not in ("PREFIX", "SUFFIX"):
            continue
        tiers = [[int(i[3 + t]), int(w[3 + t])] for t in range(13)
                 if w[3 + t] is not None and i[3 + t] is not None]
        if tiers:
            side = "p" if w[1] == "PREFIX" else "s"
            bases.setdefault(str(w[0]).strip(), {"p": {}, "s": {}})[side][key(w[2])] = tiers
    out = {"source": "Krakenbul, " + os.path.basename(path), "bases": bases}
    with open(repo_file(ROOT, "weightdata.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    print(len(bases), "bases")


if __name__ == "__main__":
    main(sys.argv[1])
