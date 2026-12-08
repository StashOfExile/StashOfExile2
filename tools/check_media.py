"""No picture or sound taken from the game is ever in git (GGG ToS 7a; owner, 8 Dec 2026). Every picture, sound or
video file in the repo has to be on the list below: our own art only - the app icon, and the README screenshots,
which have names blacked out. Fonts are covered by THIRD_PARTY_NOTICES.txt, not here.

A new file fails this check until the owner adds it to OURS. Never add a crop of a game screen, an item picture or
a game sound: those stay in testdata/, outside git (tests/artfixture.py).

Pictures hidden in data count too: a long base64 text or a long list of 0 to 255 numbers inside a .json, .json.gz
or .py file fails unless its place is in PIXELS. PIXELS holds our own art and the two places the owner allowed;
nothing new goes on it without him."""
import gzip
import json
import os
import re
import subprocess
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MEDIA = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".ico", ".svg", ".avif", ".tga", ".dds", ".psd",
         ".wav", ".mp3", ".ogg", ".flac", ".m4a", ".mp4", ".webm", ".mov")
OURS = frozenset((
    "stashofexile2.ico", "docs/icon.png",                       # the app's own icon
    "soe2/sounds/app_sound.wav",                                # made for the app (CREDITS.md)
    "docs/screenshots/dashboard.png", "docs/screenshots/farming-strategies.png",   # the README's screenshots
    "docs/screenshots/leaderboards.png", "docs/screenshots/map-profit.png",
    "docs/screenshots/price-check-overlay.png", "docs/screenshots/price-checks.png",
    "docs/screenshots/wealth.png",
))
# file -> the places in it that may hold picture data ("" = anywhere in the file)
PIXELS = {
    "soe2/winsys.py": ("",),                    # ICON_B64: the app's own icon (tools/make_icon.py)
    "soe2/sekhemas.json": ("frame.parts",),     # owner d53 B, 8 Dec: until the title-bar reader replaces them
                                                # after launch
    "soe2/stashread.py": ("",),                 # GLYPHS: the 12 digit shapes of stack numbers. Owner, 8 Dec 2026:
                                                # "The numbers are fine." Kept; THIRD_PARTY_NOTICES.txt says so.
}
B64 = re.compile(r"^[A-Za-z0-9+/=_-]{160,}$")
B64_PY = re.compile(r"[A-Za-z0-9+/]{300,}")
NUMS = 64                                       # this many 0 to 255 numbers in one list reads as pixels
OUTSIDE = (".git", "__pycache__", "node_modules", "dist", "build", "testdata", "_research", "_private", "private",
           "_to_delete", "icon_refs", "archive", "relay")       # (never in git: .gitignore)


def tracked(root):
    """The files git tracks; without git (a source download), every file outside the private folders."""
    try:
        out = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, timeout=30)
        if out.returncode == 0 and out.stdout:
            return [p for p in out.stdout.decode("utf-8", "replace").split("\0") if p]
    except (OSError, subprocess.SubprocessError):
        pass
    found = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in OUTSIDE]
        found += [os.path.relpath(os.path.join(dp, f), root).replace(os.sep, "/") for f in fn]
    return found


def strays(paths):
    """The media files that aren't ours."""
    return sorted(p for p in paths if p.lower().endswith(MEDIA) and p not in OURS)


def _walk(o, where, hits):
    if isinstance(o, dict):
        for k, v in o.items():
            _walk(v, (where + "." if where else "") + str(k), hits)
    elif isinstance(o, list):
        if len(o) >= NUMS and all(isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 255 for x in o):
            hits.add(where)
        else:
            for x in o:
                _walk(x, where, hits)
    elif isinstance(o, str) and B64.match(o):
        hits.add(where)


def pixel_places(path, text):
    """Where a file's text holds what reads as picture data: [place]. path decides how it is read."""
    hits = set()
    if path.endswith(".py"):
        if B64_PY.search(text):
            hits.add("")
    else:
        try:
            _walk(json.loads(text), "", hits)
        except ValueError:
            pass
    ok = PIXELS.get(path, ())
    return sorted(h for h in hits if not any(a == "" or h == a or h.startswith(a + ".") for a in ok))


def hidden(root, paths):
    """[(file, place)] for every tracked data or code file that holds picture data outside PIXELS."""
    out = []
    for p in paths:
        low = p.lower()
        if not low.endswith((".json", ".json.gz", ".py")) or p.startswith(("tests/", "board/node_modules/")):
            continue
        try:
            full = os.path.join(root, p)
            if low.endswith(".gz"):
                with gzip.open(full, "rt", encoding="utf-8", errors="replace") as f:
                    text = f.read()
            else:
                with open(full, encoding="utf-8", errors="replace") as f:
                    text = f.read()
        except OSError:
            continue
        out += [(p, place) for place in pixel_places(p, text)]
    return out


def main():
    files = tracked(ROOT)
    found = hidden(ROOT, files)
    for p, place in found:
        print("FAIL - picture data inside a file: " + p + (" at " + place if place else ""))
    if found:
        print("No game pixels ship or sit in git. Build them on the player's PC, or ask the owner before adding to PIXELS.")
        return 1
    bad = strays(files)
    for p in bad:
        print("FAIL - a picture or sound that isn't on the list of our own art: " + p)
    if bad:
        print("Game pictures and sounds stay out of git: testdata/ (tests/artfixture.py). Our own art: add it to OURS.")
        return 1
    print("OK - every picture and sound in git is our own")
    return 0


if __name__ == "__main__":
    sys.exit(main())
