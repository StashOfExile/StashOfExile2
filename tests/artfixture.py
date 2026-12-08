"""Test helper (3.1, GGG ToS 7a - no game art ships with the app): poe.ninja's prices for a few items and their
pictures as the downloader would leave them in the art cache. The pictures are what web.poecdn.com serves for those
items (poe.ninja's image links). Owner, 8 Dec 2026: they are game art, so they stay out of git, in testdata/art on
the machine that runs the tests, or in the folder SOE2_TEST_ART names. A test that needs one skips without it."""
import hashlib
import json
import os
import shutil
import unittest

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
CDN = "https://web.poecdn.com"


def parts():
    """poe.ninja's exchange answers for the fixture items (WPRICES.parts' shape)."""
    with open(os.path.join(HERE, "ninja_parts.json"), encoding="utf-8") as f:
        return json.load(f)


def url_of(path):
    return path if path.startswith("https://") else CDN + path


ART = os.environ.get("SOE2_TEST_ART") or os.path.join(os.path.dirname(os.path.dirname(HERE)), "testdata", "art")


SCREENS = os.environ.get("SOE2_TEST_SCREENS") or os.path.join(os.path.dirname(os.path.dirname(HERE)), "testdata",
                                                               "screens")


def screen(name):
    """A crop of a real game screen: its path. Game art too, so out of git; the test that asked skips without it."""
    p = os.path.join(SCREENS, name)
    if not os.path.isfile(p):
        raise unittest.SkipTest("no game screen crops here (%s)" % SCREENS)
    return p


def picture(cid):
    """One game picture's path. It isn't here: the test that asked skips."""
    p = os.path.join(ART, cid + ".png")
    if not os.path.isfile(p):
        raise unittest.SkipTest("no game pictures here (%s)" % ART)
    return p


def download(art_dir, only=None):
    """'Download' the fixture pictures into an art cache folder (the names rates_view.Icons gives them). only: ids."""
    os.makedirs(art_dir, exist_ok=True)
    n = 0
    for p in parts().values():
        for cid, path in (p.get("images") or {}).items():
            if only is not None and cid not in only:
                continue
            u = url_of(path)
            shutil.copy(picture(cid), os.path.join(art_dir, "cur_" + hashlib.sha1(u.encode()).hexdigest()[:20] + ".png"))
            n += 1
    return n


def download_waystone(art_dir):
    from soe2.pricecheck_page import WAYSTONE_ICON
    os.makedirs(art_dir, exist_ok=True)
    shutil.copy(picture("waystone15"),
                os.path.join(art_dir, "cur_" + hashlib.sha1(WAYSTONE_ICON.encode()).hexdigest()[:20] + ".png"))


def install(art=True):
    """WPRICES.parts = the fixture prices; their pictures in this run's art cache (config.P("art")) when art."""
    from soe2.config import P
    from soe2.wealth import WPRICES
    WPRICES.parts = parts()
    if art:
        download(P("art"))
