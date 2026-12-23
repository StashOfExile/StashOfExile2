"""A118, owner's OK 21 Dec 2026: the shipped data files live in data/. Each also keeps a copy in the project's top
folder for two releases, so 3.4.11 and older keep taking the daily data from main where they look for it. This check
fails when a file is missing from data/, or when its top folder copy is missing or not the same bytes.

    python tools/check_root_copies.py          exit 1 names each file
    python tools/check_root_copies.py --fix    copies each data/ file over its top folder copy

The builders and tools/build_data_manifest.py run --fix after they write. When the two releases are over, the top
folder copies go and this check goes with them."""
import filecmp
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from soe2.core.datafiles import SHIPPED, repo_file  # noqa: E402 - after the path setup above


def problems(root=ROOT):
    out = []
    for name in SHIPPED:
        new, old = repo_file(root, name), os.path.join(root, name)
        if not os.path.isfile(new):
            out.append(f"{name}: missing from data/")
        elif not os.path.isfile(old):
            out.append(f"{name}: the top folder copy is missing - run: python tools/check_root_copies.py --fix")
        elif not filecmp.cmp(new, old, shallow=False):
            out.append(f"{name}: the top folder copy differs from data/ - run: python tools/check_root_copies.py --fix")
    return out


def fix(root=ROOT):
    """Copy every data/ file over its top folder copy. -> the names copied."""
    done = []
    for name in SHIPPED:
        new, old = repo_file(root, name), os.path.join(root, name)
        if os.path.isfile(new) and not (os.path.isfile(old) and filecmp.cmp(new, old, shallow=False)):
            shutil.copyfile(new, old)
            done.append(name)
    return done


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--fix" in argv:
        for name in fix():
            print(f"copied data/{name} to the top folder")
    bad = problems()
    for line in bad:
        print(line)
    if not bad:
        print(f"check_root_copies: {len(SHIPPED)} data files, each in data/ with the same top folder copy")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
