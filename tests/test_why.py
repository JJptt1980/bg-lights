import datetime, json, os, subprocess, sys, tempfile, unittest
W = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin", "why.py")
TODAY = datetime.date.today().isoformat()


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.n = os.path.join(self.d, "n"); self.put(0)

    def put(self, n): open(self.n, "w").write(str(n))

    def run_(self, *a):
        r = subprocess.run([sys.executable, W, *a], capture_output=True, text=True, env={**os.environ, "LIGHTS_HOME": self.d})
        return r.returncode, r.stdout + r.stderr

    def add(self, name="job", until="2099-01-01", proof="echo 1", count=None):
        return self.run_("add", name, "--cause", "c", "--evidence", "e", "--count", count or f"cat {self.n}", "--proof", proof, "--until", until, "--fixer", "Ann")

    def state(self): return json.load(open(os.path.join(self.d, "why.json")))[-1]["state"]

    def test_blind_ruler_is_refused(self): self.assertNotEqual(self.add(proof="echo 0")[0], 0)
    def test_past_date_is_refused(self): self.assertNotEqual(self.add(until="2020-01-01")[0], 0)

    def test_comes_back_and_never_heals_itself(self):
        self.add(); self.assertEqual(self.state(), "watching")
        self.put(2); self.run_("check"); self.assertEqual(self.state(), "back")
        os.remove(self.n); self.run_("check"); self.assertEqual(self.state(), "cannot-measure")
        self.put(0); self.run_("check"); self.assertEqual(self.state(), "back")
        self.assertNotEqual(self.run_("close", "job", "--by", "Bob", "--note", "x")[0], 0)
        self.add(); self.assertIn("wrong before: 1", self.run_("list")[1])

    def test_unreadable_is_not_zero(self):
        self.add(); os.remove(self.n); self.run_("check"); self.assertEqual(self.state(), "cannot-measure")

    def test_fixer_cannot_close_own_fix(self):
        self.add(until=TODAY); self.assertEqual(self.state(), "needs-review")
        self.assertNotEqual(self.run_("close", "job", "--by", "ann", "--note", "x")[0], 0)
        self.assertEqual(self.run_("close", "job", "--by", "Bob", "--note", "looked")[0], 0)
        self.assertEqual(self.state(), "closed")

    def test_light_goes_red(self):
        self.add(); self.assertEqual(self.run_("light")[0], 0)
        self.put(3); self.run_("check"); code, out = self.run_("light")
        self.assertEqual(code, 1); self.assertIn("job: back", out)

    def test_reviewers_are_opt_in_and_get_no_home_path(self):
        self.add(until=TODAY); self.assertNotIn("AGREE", self.run_("list")[1])
        sent = os.path.join(self.d, "sent")
        json.dump([f"tee {sent} >/dev/null; echo DISAGREE too thin"], open(os.path.join(self.d, "reviewers.json"), "w"))
        self.add(name="b", until=TODAY, count=f"echo 0 # {os.path.expanduser('~')}")
        self.assertIn("DISAGREE", self.run_("list")[1]); self.assertNotIn(os.path.expanduser("~"), open(sent).read())


if __name__ == "__main__":
    unittest.main()
