"""data_manifest.json: what the app may download from main (soe2/datasync.py) - each shipped data file with its
BUNDLED_DATA number, SHA-256 and path on main, and each snapshot. Run by .github/workflows/game-data.yml after an
update. A118: it reads the files in data/, writes data/data_manifest.json, then copies every shipped file in data/ to
the top folder, where 3.4.11 and older read them.

    py tools/build_data_manifest.py"""
import ast
import glob
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from soe2.core.datafiles import repo_file, repo_path  # noqa: E402 - after the path setup above
import check_root_copies  # noqa: E402 - after the path setup above


def bundled():
    tree = ast.parse(open(os.path.join(ROOT, "soe2", "config.py"), encoding="utf-8").read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "BUNDLED_DATA" for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError("BUNDLED_DATA")


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    files = {n: {"version": v, "sha256": sha(repo_file(ROOT, n)), "path": repo_path(n)} for n, v in bundled().items()
             if os.path.isfile(repo_file(ROOT, n))}
    snaps = {os.path.basename(p): sha(p) for p in sorted(glob.glob(os.path.join(ROOT, "snapshots", "poe2-*.json.gz")))}
    with open(repo_file(ROOT, "data_manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"files": files, "snapshots": snaps}, f, indent=1, sort_keys=True)
        f.write("\n")
    check_root_copies.fix()
    print(f"data_manifest.json: {len(files)} files, {len(snaps)} snapshots")


if __name__ == "__main__":
    main()
