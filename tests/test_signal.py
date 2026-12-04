import math
import unittest

from falldetect.signal import LowPass, angle_deg, magnitude


class SignalTests(unittest.TestCase):
    def test_magnitude(self):
        self.assertAlmostEqual(magnitude(3, 4, 12), 13.0)

    def test_gain_at_corner(self):
        lp = LowPass(50)
        out = [lp.update((math.sin(2 * math.pi * 0.5 * k / 50),))[0] for k in range(50 * 30)]
        self.assertAlmostEqual(max(out[-200:]), 0.707, delta=0.05)

    def test_step_response(self):
        lp = LowPass(50)
        lp.update((0.0,))
        out = [lp.update((1.0,))[0] for _ in range(250)]
        self.assertAlmostEqual(out[15], 0.63, delta=0.03)  # one time constant (0.32 s)
        self.assertGreater(out[-1], 0.999)

    def test_angle_zero(self):
        self.assertAlmostEqual(angle_deg((0, 0, 1), (0, 0, 2)), 0.0, places=5)

    def test_angle_ninety(self):
        self.assertAlmostEqual(angle_deg((0, 0, 1), (0, 1, 0)), 90.0, places=5)

    def test_zero_vector_guard(self):
        self.assertEqual(angle_deg((0, 0, 0), (0, 0, 1)), 0.0)
        self.assertEqual(angle_deg((0, 0, 1), (0, 0, 0)), 0.0)


if __name__ == "__main__":
    unittest.main()
