"""Tests never reach the network.

tests/run_each.py loads the guard in tests/nonet first in every test process: a real connection or name lookup is
refused and the module fails, even when the code caught the error. This check plants test modules in a throwaway
folder and runs them through the real runner:
  * a module with real requests, each caught the way the app fails soft, must fail with a NETWORK line for each;
  * a module that only talks to its own loopback server must pass.
The planted requests go to reserved names and addresses: example.invalid and 192.0.2.1. The guard refuses them before
any connection is made, so nothing leaves the PC even while the check runs.

Run: python tools/check_no_net_tests.py   exit 1 says what is wrong."""
import os
import subprocess
import sys
import tempfile
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNNER = os.path.join(ROOT, "tests", "run_each.py")

PLANTED = textwrap.dedent('''
    import socket
    import unittest
    import urllib.request


    class Planted(unittest.TestCase):
        def test_urllib(self):
            try:
                urllib.request.urlopen("https://example.invalid/urllib", timeout=3)
            except Exception:
                pass

        def test_requests(self):
            try:
                import requests
            except ImportError:
                self.skipTest("no requests")
            try:
                requests.get("https://example.invalid/requests", timeout=3)
            except Exception:
                pass

        def test_socket(self):
            s = socket.socket()
            try:
                s.connect(("192.0.2.1", 443))
            except Exception:
                pass
            finally:
                s.close()

        def test_thread(self):
            import threading
            def fetch():
                try:
                    urllib.request.urlopen("https://example.invalid/thread", timeout=3)
                except Exception:
                    pass
            t = threading.Thread(target=fetch)
            t.start()
            t.join()
''')

LOCAL = textwrap.dedent('''
    import http.server
    import threading
    import unittest
    import urllib.request


    class Local(unittest.TestCase):
        def test_loopback_server(self):
            srv = http.server.HTTPServer(("127.0.0.1", 0), http.server.SimpleHTTPRequestHandler)
            threading.Thread(target=srv.handle_request, daemon=True).start()
            port = srv.server_address[1]
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(f"http://127.0.0.1:{port}/", timeout=5) as r:
                self.assertEqual(r.status, 200)
            srv.server_close()
''')

WANT = ("example.invalid/urllib", "example.invalid/requests", "192.0.2.1:443", "example.invalid/thread")


def run(folder, name):
    env = dict(os.environ, PYTHONPATH=folder)
    p = subprocess.run([sys.executable, RUNNER, name], cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    return p.returncode, p.stdout + p.stderr


def main():
    problems = []
    with tempfile.TemporaryDirectory(prefix="soe2-nonet-check-") as folder:
        for name, body in (("test_planted_net_a37", PLANTED), ("test_planted_local_a37", LOCAL)):
            with open(os.path.join(folder, name + ".py"), "w", encoding="utf-8") as fh:
                fh.write(body)
        rc, out = run(folder, "test_planted_net_a37")
        net = [line for line in out.splitlines() if line.startswith("NETWORK:")]
        if rc == 0:
            problems.append("the runner passed a test module that made real requests")
        for want in WANT:
            if not any(want in line for line in net):
                problems.append(f"no NETWORK line names {want}")
        rc, out = run(folder, "test_planted_local_a37")
        if rc != 0:
            problems.append("a test that only talks to its own loopback server failed:\n" + out[-800:])
    if problems:
        print("check_no_net_tests: FAIL")
        for p in problems:
            print("  " + p)
        return 1
    print("check_no_net_tests: tests never reach the network")
    return 0


if __name__ == "__main__":
    sys.exit(main())
