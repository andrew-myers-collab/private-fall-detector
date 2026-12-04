import unittest

from falldetect.rules import Detector
from falldetect.state import ALARM, MONITOR, PREALARM, Alert
from tests.helpers import CAL_N, UP, feed, tilt


def run_alert(press_times=(), until=40.0, hold=None):
    """Trigger at t=0 and step at 50 Hz. Return {event: first time}."""
    a = Alert()
    a.trigger(0.0)
    seen = {}
    for k in range(int(until * 50) + 1):
        t = k * 0.02
        pressed = any(abs(t - p) < 0.005 for p in press_times) or (hold is not None and t >= hold)
        ev = a.step(t, pressed)
        if ev and ev not in seen:
            seen[ev] = round(t, 2)
    return a, seen


def lie_down():
    return [UP] * (CAL_N + 50) + [tilt(90 * k / 150) for k in range(150)] + [tilt(90)] * 1500


class StateTests(unittest.TestCase):
    def test_prealarm_length(self):
        a = Alert()
        a.trigger(0.0)
        a.step(29.98, False)
        self.assertEqual(a.state, PREALARM)
        self.assertEqual(a.outputs(0.1), (True, False, True))   # soft beep
        self.assertEqual(a.outputs(0.3), (False, False, True))  # pause, light on

    def test_cancel_at_29_9(self):
        a, seen = run_alert(press_times=[29.9])
        self.assertEqual(seen, {"CAN001": 29.9})
        self.assertEqual(a.state, MONITOR)

    def test_no_cancel_gives_alarm_at_30(self):
        a, seen = run_alert()
        self.assertEqual(seen, {"ALM001": 30.0})
        self.assertEqual(a.state, ALARM)

    def test_alm002_three_second_hold(self):
        a, seen = run_alert(until=32.98, hold=30.02)
        self.assertNotIn("ALM002", seen)  # held 2.96 s
        a, seen = run_alert(until=33.1, hold=30.02)
        self.assertEqual(seen["ALM002"], 33.02)
        self.assertEqual(a.state, MONITOR)

    def test_alarm_flash_rate(self):
        a, _ = run_alert()
        lit = [a.outputs(30.0 + k * 0.01)[2] for k in range(100)]
        flashes = sum(1 for i in range(1, 100) if lit[i] and not lit[i - 1]) + lit[0]
        self.assertLessEqual(flashes, 3)  # WCAG 2.2 SC 2.3.1
        self.assertEqual(a.outputs(30.1), (True, True, True))

    def test_lie001_off_by_default(self):
        self.assertEqual(feed(lie_down())[1], [])

    def test_lie001_fires_when_enabled(self):
        _, events = feed(lie_down(), Detector(long_lie_s=10))
        self.assertEqual([e["id"] for e in events], ["LIE001"])


if __name__ == "__main__":
    unittest.main()
