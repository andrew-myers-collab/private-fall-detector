import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest

from falldetect.cli import analyze_rows, confusion, main, read_csv
from falldetect.expected import EXPECTED
from falldetect.synth import generate


def quiet(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class SyntheticSetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.dir = os.path.join(cls.tmp, "set")
        generate(cls.dir)
        cls.outcomes = {n: analyze_rows(read_csv(os.path.join(cls.dir, n)))["outcome"] for n in EXPECTED}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_expected_outcomes(self):
        self.assertEqual(sorted(os.listdir(self.dir)), sorted(EXPECTED))
        for name, (exp, _) in EXPECTED.items():
            with self.subTest(name=name):
                self.assertEqual(self.outcomes[name], exp)

    def test_confusion_counts(self):
        self.assertEqual(confusion(self.outcomes), {"tp": 5, "fp": 1, "tn": 6, "fn": 2})
        code, out, _ = quiet(["evaluate", self.dir])
        self.assertEqual(code, 0)
        self.assertIn("confusion: tp 5  fp 1  tn 6  fn 2\n14 file(s): 14 OK\n", out)
        self.assertIn("fall_forward.csv  alarm  expected alarm  OK", out)

    def test_determinism(self):
        other = os.path.join(self.tmp, "again")
        generate(other, seed=5)
        for name in EXPECTED:
            with open(os.path.join(self.dir, name), "rb") as a, open(os.path.join(other, name), "rb") as b:
                self.assertEqual(a.read(), b.read(), name)

    def test_50hz_timing(self):
        for name in EXPECTED:
            t = [r[0] for r in read_csv(os.path.join(self.dir, name))]
            self.assertTrue(all(abs(b - a - 0.02) <= 0.001 for a, b in zip(t, t[1:])), name)

    def test_csv_error_exit_2(self):
        bad = os.path.join(self.tmp, "bad.csv")
        with open(bad, "w") as f:
            f.write("t_s,ax,ay,az\n0.00,0,0,1\n0.05,0,0,1\n")
        code, _, err = quiet(["analyze", bad])
        self.assertEqual(code, 2)
        self.assertIn("time step", err)

    def test_json_keys(self):
        out = os.path.join(self.tmp, "out.json")
        code, _, _ = quiet(["analyze", os.path.join(self.dir, "fall_forward.csv"),
                            os.path.join(self.dir, "walk.csv"), "--format", "json", "-o", out])
        self.assertEqual(code, 1)
        with open(out) as f:
            doc = json.load(f)
        self.assertEqual(set(doc), {"files", "confusion"})
        self.assertEqual(set(doc["files"][0]), {"file", "events", "outcome"})
        self.assertEqual(set(doc["files"][0]["events"][0]), {"t_s", "id", "peak_g", "angle_deg", "sd_g"})
        self.assertEqual(doc["confusion"], {"tp": 1, "fp": 0, "tn": 1, "fn": 0})

    def test_analyze_text_and_exit_0(self):
        code, out, _ = quiet(["analyze", os.path.join(self.dir, "walk.csv")])
        self.assertEqual((code, out.strip()[-7:]), (0, "no fall"))
        _, out, _ = quiet(["analyze", os.path.join(self.dir, "fall_cancelled.csv")])
        self.assertIn("FALL at 14.00 s (impact 4.2 g, angle 85 deg, still) -> CANCELLED at 20.00 s", out)


if __name__ == "__main__":
    unittest.main()
