"""3.4.1 owner: demo mode. --demo loads a fresh copy of the demo pack from its own folder, never the real data folder,
and answers web requests from the pack only (no route: offline).

    python3.12 -m unittest tests.test_demo_mode_341"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Demo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.home = os.path.join(self.tmp, "home")
        real = os.path.join(self.home, "AppData", "StashOfExile2")
        os.makedirs(real)
        with open(os.path.join(real, "settings.json"), "w") as f:
            json.dump({"league": "REAL LEAGUE"}, f)
        self.real = real
        self.pack = os.path.join(self.tmp, "pack")
        os.makedirs(os.path.join(self.pack, "data"))
        os.makedirs(os.path.join(self.pack, "net"))
        with open(os.path.join(self.pack, "data", "settings.json"), "w") as f:
            json.dump({"league": "Demo League"}, f)
        with open(os.path.join(self.pack, "net", "routes.json"), "w") as f:
            json.dump([{"method": "GET", "url": r"example\.test/hello", "json": {"hi": 1}}], f)

    def test_data_folder_is_a_copy_of_the_pack(self):
        from soe2 import demo as D
        d = D.data_dir(self.tmp)
        self.assertIsNone(d)                                   # (no demo-pack folder there)
        os.rename(self.pack, os.path.join(self.tmp, "demo-pack"))
        d = D.data_dir(self.tmp)
        self.assertTrue(d and os.path.isdir(d))
        self.assertNotEqual(os.path.realpath(d), os.path.realpath(self.real))
        with open(os.path.join(d, "settings.json")) as f:
            self.assertEqual(json.load(f)["league"], "Demo League")

    def test_requests_come_from_the_pack_or_fail_offline(self):
        os.rename(self.pack, os.path.join(self.tmp, "demo-pack"))
        from soe2 import demo as D
        import requests
        saved = requests.sessions.Session.request
        try:
            D.install(self.tmp)
            self.assertEqual(requests.get("https://example.test/hello").json(), {"hi": 1})
            with self.assertRaises(requests.ConnectionError):
                requests.get("https://www.pathofexile.com/api/trade2/search/x")
            with self.assertRaises(requests.ConnectionError):
                requests.post("https://example.test/hello")
        finally:
            requests.sessions.Session.request = saved


if __name__ == "__main__":
    unittest.main()


class Freshen(unittest.TestCase):
    def test_dates_move_to_now_and_whats_new_is_seen(self):
        import json
        import tempfile
        import time
        from soe2 import __version__, demo
        d = tempfile.mkdtemp(prefix="soe2-demo-test-")
        made = time.time() - 10 * 86400
        with open(os.path.join(d, "pack.json"), "w") as f:
            json.dump({"made": made}, f)
        with open(os.path.join(d, "settings.json"), "w") as f:
            json.dump({"league": "Standard"}, f)
        with open(os.path.join(d, "wealth.json"), "w") as f:
            json.dump({"snapshots": [{"ts": made, "total": 5}], "holdings": {"Divine Orb": {"qty": 3, "ts": made}}}, f)
        with open(os.path.join(d, "map_profit.jsonl"), "w") as f:
            f.write(json.dumps({"t": made, "div": 0.1}) + "\n")
        demo.freshen(d)
        w = json.load(open(os.path.join(d, "wealth.json")))
        self.assertAlmostEqual(w["snapshots"][0]["ts"], time.time(), delta=5)
        self.assertEqual(w["snapshots"][0]["total"], 5)
        self.assertEqual(w["holdings"]["Divine Orb"]["qty"], 3)
        run = json.loads(open(os.path.join(d, "map_profit.jsonl")).readline())
        self.assertAlmostEqual(run["t"], time.time(), delta=5)
        s = json.load(open(os.path.join(d, "settings.json")))
        self.assertEqual((s["seen_version"], s["whatsnew_lead"]), (__version__, __version__))


class Answers(unittest.TestCase):
    def test_times_and_turns(self):
        import re
        from soe2 import demo
        old = list(demo.ROUTES)
        try:
            demo.ROUTES[:] = [("GET", re.compile("fetch"), 200, [b'{"n": 1}', b'{"n": 2}'], "application/json"),
                              ("GET", re.compile("when"), 200, b'{"at": "@ago:60@"}', "application/json")]
            demo.TURN.clear()
            got = [demo.answer("GET", "https://x/fetch/a").json()["n"] for _ in range(3)]
            self.assertEqual(got, [1, 2, 1])
            self.assertRegex(demo.answer("GET", "https://x/when").json()["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
            self.assertIsNone(demo.answer("GET", "https://x/other"))
        finally:
            demo.ROUTES[:] = old
