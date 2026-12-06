"""Which test build this is: the checklist round it was built for, and when.

build_soe2.bat (local test builds only) writes build_tag.txt from checklist.txt and bundles it. Release builds and
running from source have no build_tag.txt, so tag() is "" and nothing shows."""
import os

from .config import RESOURCE_DIR

FILE = "build_tag.txt"


TEST_EXE = "StashOfExile2-Test"      # build_soe2.bat's exe name: the only build that may show the TEST badge


def tag():
    """-> "r75 · Nov 28 01:12", or "" outside a local test build. 3.4.1 owner: a release build never shows it -
    a built app shows the tag only when its exe is the test build's, even if a build_tag.txt were bundled."""
    import sys
    if getattr(sys, "frozen", False) and TEST_EXE.lower() not in os.path.basename(sys.executable).lower():
        return ""
    try:
        with open(os.path.join(RESOURCE_DIR, FILE), encoding="utf-8-sig") as f:
            return " ".join(f.read().split())[:40]
    except OSError:
        return ""


def round_of(text):
    """"r75 · Nov 28 01:12" -> "r75"."""
    return text.split(" ")[0] if text else ""
