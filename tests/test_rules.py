import unittest

from falldetect.rules import CalibrationError, Detector
from tests.helpers import CAL_N, UP, fall_seq, feed, tilt


class CalibrationTests(unittest.TestCase):
    def test_cal001_reference(self):
        det, _ = feed([(0.0, 0.6, 0.8)] * CAL_N)
        self.assertTrue(det.calibrated)
        for a, b in zip(det.u, (0.0, 0.6, 0.8)):
            self.assertAlmostEqual(a, b, places=6)

    def test_cal002_refusal(self):
        seq = [(0.0, 0.0, 1.06 if k % 2 else 0.94) for k in range(CAL_N)]
        with self.assertRaises(CalibrationError):
            feed(seq)

    def test_missing_pre_window_uses_u(self):
        # Calibrate upright for 1 s, lie down, impact at 1.5 s: [-0.5, 0.5) is not in the data.
        seq = [UP] * 50 + [tilt(85)] * 25 + [(0.0, 0.0, 4.0)] + [tilt(85)] * 250
        det = Detector(cal_s=1.0)
        _, events = feed(seq, det)
        self.assertEqual([e["id"] for e in events], ["FALL"])  # the angle is from u, not from the lying samples
        self.assertGreater(events[0]["angle_deg"], 80)


class RuleTests(unittest.TestCase):
    def ids(self, seq):
        return [e["id"] for e in feed(seq)[1]]

    def test_fal001_three_samples(self):
        det, events = feed(fall_seq(ff_n=3, peak=2.8)[0])
        self.assertIsNone(det.ff_end)
        self.assertEqual(events, [])

    def test_fal001_four_samples(self):
        det, events = feed(fall_seq(ff_n=4, peak=2.8)[0])
        self.assertIsNotNone(det.ff_end)
        self.assertEqual([e["id"] for e in events], ["FALL"])

    def test_fal002_inside_window(self):
        # ff_end is the first upright sample; the impact is 1.00 s after it
        self.assertEqual(self.ids(fall_seq(ff_n=4, gap_n=50, peak=2.8)[0]), ["FALL"])

    def test_fal002_outside_window(self):
        self.assertEqual(self.ids(fall_seq(ff_n=4, gap_n=51, peak=2.8)[0]), [])

    def test_impact_alone_below(self):
        self.assertEqual(self.ids(fall_seq(peak=2.9)[0]), [])

    def test_impact_alone_at_limit(self):
        self.assertEqual(self.ids(fall_seq(peak=3.0)[0]), ["FALL"])

    def test_peak_search(self):
        seq, k_i = fall_seq(peak=3.1)
        seq[k_i + 1] = (0.0, -3.6, 0.0)
        seq[k_i + 2] = (0.0, -3.3, 0.0)
        _, events = feed(seq)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["peak_g"], 3.6)
        self.assertAlmostEqual(events[0]["t_s"], (k_i + 1) * 0.02 + 4.0, places=6)

    def test_impact_merge(self):
        seq, k_i = fall_seq(peak=4.5)
        seq[k_i + 75] = (0.0, -3.5, 0.0)  # 1.5 s later, lower: merged into the first
        _, events = feed(seq)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["peak_g"], 4.5)
        self.assertAlmostEqual(events[0]["t_s"], k_i * 0.02 + 4.0, places=6)

    def test_fal003_49_deg(self):
        self.assertEqual(self.ids(fall_seq(peak=4.0, angle=49)[0]), [])

    def test_fal003_51_deg(self):
        self.assertEqual(self.ids(fall_seq(peak=4.0, angle=51)[0]), ["FALL"])

    def test_fal004_above_sd_limit(self):
        self.assertEqual(self.ids(fall_seq(peak=4.0, sd=0.0801)[0]), [])

    def test_fal004_below_sd_limit(self):
        _, events = feed(fall_seq(peak=4.0, sd=0.0799)[0])
        self.assertEqual(len(events), 1)
        self.assertAlmostEqual(events[0]["sd_g"], 0.08, places=3)

    def test_decision_time(self):
        seq, k_i = fall_seq(peak=4.0)
        _, events = feed(seq)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["k"], k_i + 200)  # first sample at t_i + 4.0 s
        self.assertAlmostEqual(events[0]["t_s"], k_i * 0.02 + 4.0, places=6)


if __name__ == "__main__":
    unittest.main()
