"""No number in the app may show as "1.03e+04": a format with a set number of significant digits, such as
f"{v:.3g}", writes big and tiny numbers that way. Use soe2/pricefmt.py sig() instead. Exit 1 on a hit."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAD = re.compile(r"\.\d+[gGeE]\}|%\.\d+[gGeE]\b")


def hits(root=ROOT):
    out = []
    for folder, _d, files in os.walk(os.path.join(root, "soe2")):
        for f in sorted(files):
            if not f.endswith(".py"):
                continue
            p = os.path.join(folder, f)
            with open(p, encoding="utf-8") as fh:
                for n, line in enumerate(fh, 1):
                    if BAD.search(line.split("#", 1)[0]):
                        out.append(f"{os.path.relpath(p, root)}:{n}: {line.strip()[:120]}")
    return out


if __name__ == "__main__":
    found = hits()
    for h in found:
        print("check_numbers:", h)
    print(f"check_numbers: {'FAIL' if found else 'ok'}, {len(found)} found")
    sys.exit(1 if found else 0)
