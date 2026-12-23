"""Size and long-text guard for the daily game data pull request. It catches accidents, not an attacker: its limits
are public. It fails closed: only an explicit review=no lets the job merge by itself.

It reads the staged change itself (git diff --cached --name-status), so every staged file counts: added, changed,
renamed, copied, deleted or of any kind. A data file (*.json) is compared with the same file at a git ref (HEAD in
the job) and flagged when its size or its number of entries changes by more than SHARE, or when it has a string over
MAX_TEXT characters or LONGER times the longest string at the same place there. soe2/config.py passes only when its
change is BUNDLED_DATA numbers each going up by one. Anything else - a new, renamed, deleted or missing file, any
other kind of file, text that isn't UTF-8, an empty change, an error - needs review. Flagged files are named only.

    python3 tools/data_guard.py [--ref HEAD] [FILE...]      (no FILE: the staged change)
    python3 tools/data_guard.py --version REPOE_DATA_DIR    (exit 1 when the game version can't be a safe file name)

A new patch snapshot, snapshots/poe2-<game version>.json.gz, may pass only when its name is safe, its path stays
inside snapshots/, it is the only new file, and its JSON passes the size and long-text checks against the newest
snapshot already there. A snapshot that was already there and changed is unpacked too and checked against its own
earlier version.

Writes review=yes or review=no to $GITHUB_OUTPUT when that is set. Exit 0 either way: the job opens the pull request
and only the title and the merge change."""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHARE = 0.20          # a size or entry count change above this share
MAX_TEXT = 2000       # characters in one string
LONGER = 5            # times the longest string at the same place on the ref
CONFIG = "soe2/config.py"
VERSION_NAME = re.compile(r"[0-9A-Za-z._-]{1,40}")                 # whole-string match only
SNAPSHOT = re.compile(r"snapshots/poe2-(.+)\.json\.gz")
BUNDLED = re.compile(r'("[A-Za-z0-9_.-]+\.json":\s*)(\d+)')


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed")
    return r.stdout


def at_ref(ref, path):
    """The file's bytes at ref, or None when it isn't there."""
    r = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def staged():
    """(status, path) for every staged change; a rename or copy is listed under its new path."""
    out = []
    for line in git("diff", "--cached", "--name-status", "-M").decode("utf-8").splitlines():
        parts = line.split("\t")
        out.append((parts[0][:1], parts[-1]))
    return out


def safe_name(v):
    """The game version text as it goes into a snapshot's file name: letters, digits, dot, dash, underscore, 1-40
    of them, not starting with a dash, not only dots."""
    return bool(VERSION_NAME.fullmatch(v or "")) and not v.startswith("-") and set(v) != {"."}


def snapshot_path(v):
    """Where the snapshot for game version v is written, or None when that wouldn't stay inside snapshots/."""
    if not safe_name(v):
        return None
    folder = os.path.realpath(os.path.join(ROOT, "snapshots"))
    p = os.path.realpath(os.path.join(folder, f"poe2-{v}.json.gz"))
    return p if os.path.dirname(p) == folder else None


def repoe_version(repoe):
    """The game version text the way tools/update_game_data.py reads it: version.txt in the folder or its parent."""
    for d in (repoe, os.path.dirname(repoe.rstrip("/\\"))):
        p = os.path.join(d, "version.txt")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return f.read().strip()
    return "unknown"


def version_check(repoe):
    try:
        ok = snapshot_path(repoe_version(repoe)) is not None
    except Exception:
        ok = False
    print("data_guard: game version name is safe" if ok else "data_guard: game version name is not safe; stopping")
    return 0 if ok else 1


def newest_snapshot(ref):
    """(name, bytes) of the newest snapshot at ref, by version number, or None."""
    names = [n for n in git("ls-tree", "--name-only", ref, "snapshots/").decode("utf-8").splitlines()
             if SNAPSHOT.fullmatch(n)]
    if not names:
        return None

    def key(n):
        return [int(x) if x.isdigit() else -1 for x in re.split(r"[._-]", SNAPSHOT.fullmatch(n).group(1))]
    best = max(names, key=key)
    return best, at_ref(ref, best)


def snapshot_flags(ref, path, raw, before=None):
    """A snapshot's own checks: safe name, inside snapshots/, JSON that passes size and long text against its earlier
    bytes (before), or for a new one against the newest snapshot at ref."""
    import gzip
    m = SNAPSHOT.fullmatch(path)
    if not m or snapshot_path(m.group(1)) is None:
        return ["new file"]
    base = newest_snapshot(ref) if before is None else (path, before)
    if base is None or base[1] is None:
        return ["new file"]
    try:
        old_text = gzip.decompress(base[1]).decode("utf-8")
        new_text = gzip.decompress(raw).decode("utf-8")
    except (OSError, EOFError, UnicodeDecodeError):
        return ["not gzip UTF-8"]
    return flags("snapshot.json", old_text, new_text)


def strings(data, path=()):
    """Every string with its place: dict keys are kept, list positions become *, so one field shares one place."""
    if isinstance(data, str):
        yield path, data
    elif isinstance(data, dict):
        for k, v in data.items():
            yield from strings(v, path + (str(k),))
    elif isinstance(data, list):
        for v in data:
            yield from strings(v, path + ("*",))


def entries(data):
    return len(data) if isinstance(data, (dict, list)) else 1


def changed_a_lot(old, new):
    return abs(new - old) > SHARE * max(old, 1)


def config_ok(old_text, new_text):
    """True only when the lines that differ are BUNDLED_DATA entries whose numbers each went up by one."""
    old, new = old_text.splitlines(), new_text.splitlines()
    if len(old) != len(new):
        return False
    block, inside = set(), False
    for i, line in enumerate(old):                    # the BUNDLED_DATA = {...} lines
        inside = inside or line.startswith("BUNDLED_DATA = {")
        if inside:
            block.add(i)
            if "}" in line:
                break
    for i, (a, b) in enumerate(zip(old, new)):
        if a == b:
            continue
        if i not in block:
            return False
        if BUNDLED.sub(r"\1#", a) != BUNDLED.sub(r"\1#", b):
            return False
        pa, pb = BUNDLED.findall(a), BUNDLED.findall(b)
        if [k for k, _ in pa] != [k for k, _ in pb]:
            return False
        if any(int(y) not in (int(x), int(x) + 1) for (_, x), (_, y) in zip(pa, pb)):
            return False
    return True


def flags(path, old_text, new_text):
    """Why one file needs a person, empty when it doesn't. Texts are str, or None when the file isn't there."""
    if new_text is None:
        return ["missing"]
    if old_text is None:
        return ["new file"]
    if path == CONFIG:
        return [] if config_ok(old_text, new_text) else ["config change"]
    if not path.endswith(".json"):
        return ["not a data file"]
    why = []
    if changed_a_lot(len(old_text), len(new_text)):
        why.append("size")
    try:
        old, new = json.loads(old_text), json.loads(new_text)
    except ValueError:
        return why + ["not JSON"]
    if changed_a_lot(entries(old), entries(new)):
        why.append("entries")
    longest, top = {}, 0
    for place, s in strings(old):
        longest[place] = max(longest.get(place, 0), len(s))
        top = max(top, len(s))
    for place, s in strings(new):
        base = longest.get(place, top)
        if len(s) > MAX_TEXT or (base and len(s) > LONGER * base):
            why.append("long text")
            break
    return why


def text(raw):
    """UTF-8 text, or None for bytes that aren't."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def check(ref, changes):
    """The flag lines for these (status, path) changes. An empty change is itself a flag."""
    if not changes:
        return ["no staged files seen: needs review"]
    added = [p for st, p in changes if st == "A"]
    flagged = []
    for status, path in changes:
        if status == "D":
            flagged.append(f"{path}: missing")
            continue
        if status in ("R", "C"):
            flagged.append(f"{path}: renamed or copied")
            continue
        full = os.path.join(ROOT, path)
        if not os.path.isfile(full):
            flagged.append(f"{path}: missing")
            continue
        with open(full, "rb") as f:
            new_raw = f.read()
        old_raw = at_ref(ref, path)
        if old_raw == new_raw:
            continue
        if old_raw is None:                               # new: only a lone patch snapshot can pass
            why = snapshot_flags(ref, path, new_raw) if added == [path] else ["new file"]
            if why:
                flagged.append(f"{path}: {', '.join(why)}")
            continue
        if SNAPSHOT.fullmatch(path):                      # packed: read as text, every changed one would need a person
            why = snapshot_flags(ref, path, new_raw, before=old_raw)
            if why:
                flagged.append(f"{path}: {', '.join(why)}")
            continue
        new_text = text(new_raw)
        old_text = None if old_raw is None else text(old_raw)
        if new_text is None or (old_raw is not None and old_text is None):
            flagged.append(f"{path}: not UTF-8")
            continue
        why = flags(path, old_text, new_text)
        if why:
            flagged.append(f"{path}: {', '.join(why)}")
    return flagged


def main(argv):
    if argv[:1] == ["--version"]:
        return version_check(argv[1] if len(argv) > 1 else "")
    ref = "HEAD"
    if argv[:1] == ["--ref"]:
        ref, argv = argv[1], argv[2:]
    try:
        flagged = check(ref, [("M", p) for p in argv] if argv else staged())
    except Exception as e:                                # fail closed: an error means a person looks
        flagged = [f"guard error: {type(e).__name__}"]
    print("\n".join(flagged) if flagged else "data_guard: nothing unusual")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"review={'yes' if flagged else 'no'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
