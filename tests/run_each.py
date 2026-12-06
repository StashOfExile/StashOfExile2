"""Every tests/test_*.py in a process of its own, one after another (python3.12 tests/run_each.py).

Why: window (Tk) tests share one Tcl interpreter per process; a Tk object one module leaves behind can be freed by a
later module on another thread and abort the whole run ("Tcl_AsyncDelete: async handler deleted by the wrong thread"),
at a different test each time. A process per module keeps each module's Tk to itself. The output ends like unittest's
own: "Ran N tests in Xs", then OK or FAILED, then each failing module's failures.

3.4.1 owner (24 GB of test folders filled the disk): about 80 test modules make their own throwaway folders
(tempfile.mkdtemp) and leave them. Each module now runs with its own TMPDIR, which is deleted when it ends, so no run
leaves anything behind."""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main(argv):
    names = argv or sorted(os.path.basename(f)[:-3] for f in glob.glob(os.path.join(HERE, "test_*.py")))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SOE2_NO_BOARD="1",      # (as discover runs them: soe2 from
               PYTHONPATH=os.pathsep.join(x for x in (HERE, ROOT, os.environ.get("PYTHONPATH")) if x))   # the root, tests by name)
    total, skipped, t0, bad = 0, 0, time.time(), []
    for name in names:
        tmp = tempfile.mkdtemp(prefix="soe2-run-")           # (the module's own temp folder, gone when it ends)
        try:
            p = subprocess.run([sys.executable, "-m", "unittest", "-v", name], cwd=ROOT,
                               env=dict(env, TMPDIR=tmp, TEMP=tmp, TMP=tmp), capture_output=True, text=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        out = p.stdout + p.stderr
        sys.stdout.write(out)
        m = re.search(r"^Ran (\d+) tests?", out, re.M)
        total += int(m.group(1)) if m else 0
        s = re.search(r"skipped=(\d+)", out)
        skipped += int(s.group(1)) if s else 0
        if p.returncode != 0:
            bad.append((name, p.returncode))
    print("-" * 70)
    print(f"Ran {total} tests in {time.time() - t0:.3f}s")
    print()
    if bad:
        print(f"FAILED (modules={len(bad)})")
        for name, rc in bad:
            print(f"FAIL: {name} (exit {rc})")
        return 1
    print(f"OK (skipped={skipped})" if skipped else "OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
