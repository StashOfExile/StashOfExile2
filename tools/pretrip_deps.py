"""Pretrip item 14, code and package scan: bandit and pip-audit, owner OK 12 Dec 2026, A58 part 1.

bandit runs on the Python files a branch changes, medium and high findings only, at the branch's head and at its base.
Only a finding the base didn't have is red, so old findings never block. pip-audit checks requirements-build.txt for
packages with known holes. A tool that isn't installed or can't reach its index is yellow, never green."""
import json
import os
import subprocess
import sys
import tempfile

import pretrip_items as I      # noqa: E402  tools/ is not a package

PY = sys.executable or "python3.12"


def _bandit(paths):
    """{(file, test id, code line)} for medium and high findings, or None when bandit can't run."""
    if not paths:
        return set()
    try:
        p = subprocess.run([PY, "-m", "bandit", "-q", "-ll", "-f", "json", *paths[1]],
                           cwd=paths[0], capture_output=True, text=True, timeout=600)
        data = json.loads(p.stdout or "{}")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    if "results" not in data:
        return None
    return {(os.path.relpath(os.path.join(paths[0], r["filename"]), paths[0]).replace(os.sep, "/"), r["test_id"],
             _line(os.path.join(paths[0], r["filename"]), r.get("line_number"))) for r in data["results"]}


def _line(path, n):
    """The flagged line's text, so a finding keeps its key when lines above it move."""
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().splitlines()[int(n) - 1].strip()
    except (OSError, ValueError, IndexError, TypeError):
        return ""


def _base_copy(b, files, tmp):
    """The changed files as they were at the branch's base, written under tmp."""
    out = []
    for f in files:
        rc, text = I.run(["git", "show", f"{b.base}:{f}"], b.path)
        if rc:
            continue                        # a new file: everything in it is new
        dst = os.path.join(tmp, f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8") as fh:
            fh.write(text)
        out.append(f)
    return out


def new_findings(b):
    """Findings in b's changed .py files that its base didn't have, or None when bandit can't run."""
    files = [f for f in I.changed_paths(b, "AMR") if f.endswith(".py") and os.path.exists(os.path.join(b.path, f))]
    head = _bandit((b.path, files)) if files else set()
    if head is None:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        old = _base_copy(b, files, tmp)
        base = _bandit((tmp, old)) if old else set()
    if base is None:
        return None
    return sorted(head - base)


def audit(path):
    """(holes, None) from pip-audit on requirements-build.txt, or (None, why) when it can't run."""
    req = os.path.join(path, "requirements-build.txt")
    if not os.path.exists(req):
        return [], None
    try:
        p = subprocess.run([PY, "-m", "pip_audit", "-r", req, "-f", "json", "--progress-spinner", "off"],
                           cwd=path, capture_output=True, text=True, timeout=900)
        data = json.loads(p.stdout or "{}")
    except (OSError, subprocess.TimeoutExpired, ValueError) as e:
        return None, type(e).__name__
    deps = data.get("dependencies") if isinstance(data, dict) else None
    if deps is None:
        return None, "no answer"
    return [f"{d['name']} {d['version']}: {v['id']}" for d in deps for v in d.get("vulns") or []], None


def item14(branches):
    bad, yellow = [], []
    for b in branches:
        found = new_findings(b)
        if found is None:
            yellow.append(f"{b.name}: bandit didn't run")
        else:
            bad += [f"{b.name}: {f}:{t} {code[:60]}" for f, t, code in found]
        holes, why = audit(b.path)
        if holes is None:
            yellow.append(f"{b.name}: pip-audit didn't run, {why}")
        else:
            bad += [f"{b.name}: {h}" for h in holes]
    return I._named_item("scan: no new bandit finding, no known hole in the build's packages", bad, yellow)
