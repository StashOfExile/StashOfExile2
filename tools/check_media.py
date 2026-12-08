"""No picture or sound taken from the game is ever in git (GGG ToS 7a; owner, 8 Dec 2026). Every picture, sound or
video file in the repo has to be on the list below: our own art only - the app icon, and the README screenshots,
which have names blacked out. Fonts are covered by THIRD_PARTY_NOTICES.txt, not here.

A new file fails this check until the owner adds it to OURS. Never add a crop of a game screen, an item picture or
a game sound: those stay in testdata/, outside git (tests/artfixture.py)."""
import os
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


def main():
    bad = strays(tracked(ROOT))
    for p in bad:
        print("FAIL - a picture or sound that isn't on the list of our own art: " + p)
    if bad:
        print("Game pictures and sounds stay out of git: testdata/ (tests/artfixture.py). Our own art: add it to OURS.")
        return 1
    print("OK - every picture and sound in git is our own")
    return 0


if __name__ == "__main__":
    sys.exit(main())
