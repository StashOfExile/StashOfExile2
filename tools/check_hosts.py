"""n20261202zh: every internet address the app may reach or open is on one allowlist.

Reads the app's code (soe2/, stashofexile2.py) and its bundled data (the root's .json files, data/) for http and https
addresses. Fails on any host not in ALLOWED, so a new address is a reviewed change to this list. The reasons follow
relay/OUTSIDE_CONNECTIONS.md: "reach" means the app sends a request there, "browser" means only your browser opens it
after a click. Addresses that players type, such as a strat's Source link, go through soe2/core/linkallow.py instead.

  python tools/check_hosts.py        exit 1 names each address off the list
"""
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

ALLOWED = {
    "www.pathofexile.com": "reach: the trade site and its league list; browser: trade links",
    "soe2-board.stashofexile2.workers.dev": "reach: the community server",
    "poe.ninja": "browser: its pages; prices come only through the community server",
    "raw.githubusercontent.com": "reach: game data, guide files and item pictures from the project's and RePoE's GitHub",
    "web.poecdn.com": "reach: item pictures from the game's image server",
    "api.github.com": "reach: the update check",
    "github.com": "reach: update downloads; browser: the project's pages and credits",
    "security.cloudflare-dns.com": "reach: the link safety check, the site name only",
    "pathofexile2.com": "browser: the game's patch notes",
    "poe2db.tw": "browser: game database pages, credited",
    "www.poe2wiki.net": "browser: the wiki",
    "discord.gg": "browser: the project's Discord",
    "discord.com": "browser: a report's post on the project's Discord, after Send",
    "www.youtube.com": "browser: a credited video",
    "soundcloud.com": "browser: the sound's maker, credited on About",
    "www.anthropic.com": "browser: the About credit",
}
# placeholders in comments and docstrings, and this PC itself
NOT_HOSTS = {"example.com", "example.org", "example.net", "localhost", "127.0.0.1"}
URL = re.compile(r"\bhttps?://([A-Za-z0-9.\-]+)", re.I)
SKIP_DIRS = {".git", "__pycache__", "node_modules", "dist", "build"}


def hosts(text):
    """The hosts named in text, placeholders and hosts without a dot left out."""
    out = []
    for m in URL.finditer(text or ""):
        h = m.group(1).lower().rstrip(".")
        if "." in h and h not in NOT_HOSTS:
            out.append(h)
    return out


def allowed(host):
    """Only an exact listed host passes: a longer name that ends in one is a different site."""
    return str(host or "").lower() in ALLOWED


def _files(root):
    for name in ("stashofexile2.py",):
        p = os.path.join(root, name)
        if os.path.isfile(p):
            yield p
    for f in sorted(os.listdir(root)):
        if f.endswith(".json") and os.path.isfile(os.path.join(root, f)):
            yield os.path.join(root, f)
    for top, ends in (("soe2", (".py", ".json")), ("data", (".json",))):
        for dp, dn, fn in os.walk(os.path.join(root, top)):
            dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
            for f in sorted(fn):
                if f.endswith(ends):
                    yield os.path.join(dp, f)


def scan(root=ROOT):
    """-> [(file:line, host)] for every host off the list, then every listed host nothing names any more: the list
    only holds what the app uses."""
    bad, seen = [], set()
    for path in _files(root):
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                lines = f.read().splitlines()
        except OSError as e:
            bad.append((os.path.relpath(path, root), f"unreadable: {e.__class__.__name__}"))
            continue
        for k, line in enumerate(lines, 1):
            for h in hosts(line):
                seen.add(h)
                if not allowed(h):
                    bad.append((f"{os.path.relpath(path, root)}:{k}", h))
    if os.path.abspath(root) == ROOT:
        bad += [("ALLOWED, used nowhere", h) for h in ALLOWED if h not in seen]
    return bad


def main(root=ROOT):
    bad = scan(root)
    for where, h in bad:
        print(f"Address not on the allowlist in tools/check_hosts.py: {h} in {where}")
    if bad:
        print(f"{len(bad)} address{'es' if len(bad) != 1 else ''} off the list. Add a host to ALLOWED only after a "
              "ToS and privacy check, and update relay/OUTSIDE_CONNECTIONS.md.")
        return 1
    print(f"check_hosts: every address is one of {len(ALLOWED)} allowed hosts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
