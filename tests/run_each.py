"""Every tests/test_*.py in a process of its own, one after another (python3.12 tests/run_each.py).

Why: window (Tk) tests share one Tcl interpreter per process; a Tk object one module leaves behind can be freed by a
later module on another thread and abort the whole run ("Tcl_AsyncDelete: async handler deleted by the wrong thread"),
at a different test each time. A process per module keeps each module's Tk to itself. The output ends like unittest's
own: "Ran N tests in Xs", then OK or FAILED, then each failing module's failures.

3.4.1 owner (24 GB of test folders filled the disk): about 80 test modules make their own throwaway folders
(tempfile.mkdtemp) and leave them. Each module now runs with its own TMPDIR, which is deleted when it ends, so no run
leaves anything behind.

Tests never reach the network: tests/nonet/sitecustomize.py, first on PYTHONPATH here, refuses every real connection
and name lookup in the test process and its Python children, and logs each refusal. A module with a refusal fails,
even when app code caught the error to fail soft."""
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


def _read_lines(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return [x.strip() for x in fh if x.strip()]
    except FileNotFoundError:
        return []


def main(argv):
    names = argv or sorted(os.path.basename(f)[:-3] for f in glob.glob(os.path.join(HERE, "test_*.py")))
    nonet = os.path.join(HERE, "nonet")                  # the no-network guard, loaded first by every test process
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SOE2_NO_BOARD="1",      # (as discover runs them: soe2 from
               PYTHONPATH=os.pathsep.join(x for x in (nonet, HERE, ROOT, os.environ.get("PYTHONPATH")) if x))   # the root, tests by name)
    total, skipped, t0, bad, net = 0, 0, time.time(), [], []
    for name in names:
        tmp = tempfile.mkdtemp(prefix="soe2-run-")           # (the module's own temp folder, gone when it ends)
        log = os.path.join(tmp, "soe2-net-refused.txt")
        try:
            p = subprocess.run([sys.executable, "-m", "unittest", "-v", name], cwd=ROOT,
                               env=dict(env, TMPDIR=tmp, TEMP=tmp, TMP=tmp, SOE2_NET_LOG=log, SOE2_TEST_MODULE=name),
                               capture_output=True, text=True)
            refused = _read_lines(log)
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
        elif refused:
            bad.append((name, "network"))
        net.extend(refused)
    print("-" * 70)
    print(f"Ran {total} tests in {time.time() - t0:.3f}s")
    print()
    if bad:
        print(f"FAILED (modules={len(bad)})")
        for name, rc in bad:
            print(f"FAIL: {name} (exit {rc})")
        for line in dict.fromkeys(net):
            print(f"NETWORK: {line}")
        return 1
    print(f"OK (skipped={skipped})" if skipped else "OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
