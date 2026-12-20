import importlib.util, json, os, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def load(home):
    os.environ["LIGHTS_HOME"] = home
    spec = importlib.util.spec_from_file_location("lights", os.path.join(HERE, "..", "bin", "lights.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def wj(path, data):
    with open(path, "w") as f:
        json.dump(data, f)


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.L = load(self.d)
        self.hb = os.path.join(self.d, "hb")
        open(self.hb, "w").close()
        os.utime(self.hb, (time.time() - 600, time.time() - 600))   # 10 minutes old

    def item(self, **k):
        it = {"name": "job", "check": {"type": "file_age", "path": self.hb}, "max_age_min": 1,
              "fix": f"touch {self.hb}", "retest_wait_sec": 0}
        it.update(k)
        return it

    def test_red_then_fixed(self):
        res, wake = self.L.run([self.item()], {})
        self.assertTrue(res[0]["ok"])
        self.assertEqual(res[0]["fix_count_today"], 1)
        self.assertEqual(wake, {})

    def test_stale_no_fix_wakes(self):
        res, wake = self.L.run([self.item(fix="")], {})
        self.assertEqual(res[0]["color"], "red")
        self.assertIn("job", wake)

    def test_cooldown_and_give_up(self):
        st = {}
        it = self.item(fix="true", max_fix_per_day=2, cooldown_min=10)
        now = time.time()
        self.L.run([it], st, now)
        self.L.run([it], st, now + 60)            # inside cooldown: no second fix
        self.assertEqual(st["job"]["fix_count"], 1)
        self.L.run([it], st, now + 700)
        res, wake = self.L.run([it], st, now + 1400)
        self.assertEqual(st["job"]["fix_count"], 2)
        self.assertTrue(res[0]["text"].startswith("自動修不好"))
        self.assertIn("job", wake)
        os.utime(self.hb)                          # job recovers
        res, wake = self.L.run([it], st, now + 1500)
        self.assertTrue(res[0]["ok"])
        self.assertEqual(wake, {})

    def test_http_down(self):
        res, _ = self.L.run([{"name": "h", "check": {"type": "http", "url": "http://127.0.0.1:9/"}}], {})
        self.assertEqual(res[0]["color"], "red")

    def test_quota(self):
        q = os.path.join(self.d, "q.json")
        wj(q, {"used": 10, "limit": 10})
        res, wake = self.L.run([{"name": "q", "check": {"type": "quota", "path": q}, "fix": "false"}], {})
        self.assertEqual(res[0]["color"], "fire")
        self.assertEqual(res[0]["fix_count_today"], 0)
        wj(q, {"used": 9, "limit": 10})
        res, _ = self.L.run([{"name": "q", "check": {"type": "quota", "path": q}}], {})
        self.assertEqual(res[0]["color"], "orange")

    def test_check_writes_files(self):
        wj(os.path.join(self.d, "services.json"), [self.item(fix="")])
        self.L.cmd_check()
        st = json.load(open(os.path.join(self.d, "status.json")))
        self.assertEqual(len(st), 2)
        self.assertTrue(open(os.path.join(self.d, "wake.jsonl")).read().strip())


if __name__ == "__main__":
    unittest.main()
