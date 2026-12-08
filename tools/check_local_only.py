"""Local-only files stay out of git.

Three checks:
  * a tracked file whose path matches the local-only path list
  * a line in the public docs that matches the local-only word list
  * a tracked picture or sound that isn't on the list of our own art (tools/check_media.py): nothing taken from
    the game is ever in git

Run: python3 tools/check_local_only.py. Exit 1 on a hit; CI runs it with the other checks."""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PATHS = re.compile(r"(^|/)(relay|audits)/|audit|security|vuln|pentest", re.I)
PUBLIC = ("README.md", "ROADMAP.md", "CREDITS.md", "TOS.md", "docs")
WORDS = re.compile(r"vulnerab|exploitable|attack (surface|point|path)|pentest|penetration test|security audit|"
                   r"threat model|proof of concept exploit", re.I)
ALLOW = {"tools/check_local_only.py", "SECURITY.md"}        # this check names its words; the one public report page


def tracked():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True)
    return [p for p in out.stdout.splitlines() if p] if out.returncode == 0 else []


def public_files(files):
    for p in files:
        if p in PUBLIC or (p.startswith("docs/") and p.endswith(".md")):
            yield p


def main():
    files = tracked()
    if not files:
        print("check_local_only: not a git checkout - nothing to check")
        return 0
    bad = [f"{p}: local-only path" for p in files if p not in ALLOW and PATHS.search(p)]
    for p in public_files(files):
        try:
            with open(os.path.join(ROOT, p), encoding="utf-8", errors="replace") as f:
                for n, line in enumerate(f, 1):
                    if WORDS.search(line):
                        bad.append(f"{p}:{n}: local-only wording")
        except OSError:
            continue
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import check_media
    bad += [f"{p}: a picture or sound that isn't our own art" for p in check_media.strays(files)]
    bad += [f"{p}: picture data inside the file" + (f" at {w}" if w else "") for p, w in check_media.hidden(ROOT, files)]
    if bad:
        print("check_local_only: FAIL\n  " + "\n  ".join(bad))
        return 1
    print(f"check_local_only: ok ({len(files)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
