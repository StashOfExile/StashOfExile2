"""Snapshot of the private Builds folder for tools/pretrip.py: hashes and the few relay lines pretrip reads.

    python3 tools/pretrip_snapshot.py BUILDS_DIR OUT.json

The Builds folder lives on the owner's PC and is never in git. A cloud run cannot read it, so this script runs where
the folder is, writes one small JSON file, and pretrip reads that with --snapshot. It reads only: CLAUDE.md,
claude/rules/*.md, relay/advisor/ref/, relay/OPEN.md, HANDOVER_NOW.md's Known failures, the tail of
relay/advisor/from_main/DIGEST.md, the first line of each report in from_main, the POLICY_CHANGE file names,
PRETRIP_last.json, the newest relay/decisions logs, relay/OWNER_OK.md and relay/inbox if they exist, and the
newest bundle's name and time in _backup/bundles.
It never opens private/, _private/, testdata/ or Client.txt.
Standard library only, Python 3.8 or newer, so it also runs on a PC with a plain Python.
"""
import datetime
import glob
import hashlib
import json
import os
import re
import sys

FROM_MAIN = os.path.join("relay", "advisor", "from_main")
REPORT = re.compile(r"^R(\d|-)[0-9A-Za-z_-]*\.md$")   # R39.md, R33-l.md, R-jk.md; not ROADMAP_FIX.md


def sha(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def read(path, default=""):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            return f.read()
    except OSError:
        return default


def rule_hashes(folder):
    return {os.path.basename(p): sha(p) for p in sorted(glob.glob(os.path.join(folder, "*.md")))}


def known_failures(handover):
    m = re.search(r"^## Known failures\s*\n(.*?)(?=^## |\Z)", handover, re.M | re.S)
    return m.group(1).strip() if m else ""


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def reports(folder):
    out = {}
    for p in sorted(glob.glob(os.path.join(folder, "*.md"))):
        name = os.path.basename(p)
        if not REPORT.match(name):
            continue
        lines = [ln.strip() for ln in read(p).splitlines() if ln.strip()]
        out[name] = {"mtime": iso(os.path.getmtime(p)), "first": (lines or [""])[0][:300],
                     "last": (lines or [""])[-1][:300]}
    return out


def decisions(folder, keep=30):
    """The newest decision logs: per card, its text and the answer letter. pretrip finds owner OKs for protected files
    here."""
    files = sorted(glob.glob(os.path.join(folder, "d*.md")), key=lambda p: int(re.sub(r"\D", "", os.path.basename(p)) or 0))
    out = {}
    for p in files[-keep:]:
        cards = []
        for part in re.split(r"^## ", read(p), flags=re.M)[1:]:
            ans = re.search(r"Answer:\**\s*([A-Z])\b", part)
            body = part.split("**Answer", 1)[0]
            cards.append({"title": body.splitlines()[0].strip(), "text": body[:1200], "answer": ans.group(1) if ans else ""})
        out[os.path.basename(p)] = cards
    return out


def newest_bundle(folder):
    files = glob.glob(os.path.join(folder, "*.bundle"))
    if not files:
        return None
    p = max(files, key=os.path.getmtime)
    return {"name": os.path.basename(p), "mtime": iso(os.path.getmtime(p)), "count": len(files)}


def inbox(path):
    """relay/inbox, a file or a folder of files: each scheduled task on the PC writes a started line there first."""
    if os.path.isdir(path):
        return "\n".join(f"{n}: {read(os.path.join(path, n))}" for n in sorted(os.listdir(path)))
    return read(path, None)


def snapshot(builds):
    fm = os.path.join(builds, FROM_MAIN)
    last = read(os.path.join(fm, "PRETRIP_last.json"), "")
    try:
        last = json.loads(last) if last.strip() else None
    except ValueError:
        last = None
    digest = read(os.path.join(fm, "DIGEST.md")).splitlines()
    return {
        "taken_at": iso(datetime.datetime.now(datetime.timezone.utc).timestamp()),
        "claude_md": sha(os.path.join(builds, "CLAUDE.md")),
        "rules": rule_hashes(os.path.join(builds, "claude", "rules")),
        "ref": {"CLAUDE.md": sha(os.path.join(builds, "relay", "advisor", "ref", "CLAUDE.md")),
                "rules": rule_hashes(os.path.join(builds, "relay", "advisor", "ref", "rules"))},
        "open_md": read(os.path.join(builds, "relay", "OPEN.md")),
        "known_failures": known_failures(read(os.path.join(builds, "HANDOVER_NOW.md"))),
        "digest_tail": digest[-300:],
        "reports": reports(fm),
        "policy_changes": sorted(os.path.basename(p) for p in glob.glob(os.path.join(fm, "POLICY_CHANGE_*.md"))),
        "last": last,
        "decisions": decisions(os.path.join(builds, "relay", "decisions")),
        "owner_ok": read(os.path.join(builds, "relay", "OWNER_OK.md")),
        "bundle": newest_bundle(os.path.join(builds, "_backup", "bundles")),
        "inbox": inbox(os.path.join(builds, "relay", "inbox")),
    }


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    data = snapshot(argv[0])
    with open(argv[1], "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    print(f"snapshot: {len(data['reports'])} reports, {len(data['rules'])} rule files -> {argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
