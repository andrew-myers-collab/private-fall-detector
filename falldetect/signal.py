"""Signal helpers. Imports only math so CircuitPython can run it."""
import math


def magnitude(x, y, z):
    return math.sqrt(x * x + y * y + z * z)


def lowpass_alpha(fs, corner_hz=0.5):
    return 1.0 - math.exp(-2.0 * math.pi * corner_hz / fs)


class LowPass:
    """First-order low-pass on each axis. It starts at the first sample."""

    def __init__(self, fs, corner_hz=0.5):
        self.a = lowpass_alpha(fs, corner_hz)
        self.g = None

    def update(self, v):
        if self.g is None:
            self.g = list(v)
        else:
            for i in range(len(v)):
                self.g[i] += self.a * (v[i] - self.g[i])
        return tuple(self.g)


def normalize(v):
    n = magnitude(v[0], v[1], v[2])
    if n == 0:
        return (0.0, 0.0, 0.0)
    return (v[0] / n, v[1] / n, v[2] / n)


def angle_deg(p, q):
    """Angle between two vectors in degrees. A zero vector gives 0."""
    np_, nq = magnitude(p[0], p[1], p[2]), magnitude(q[0], q[1], q[2])
    if np_ == 0 or nq == 0:
        return 0.0
    c = (p[0] * q[0] + p[1] * q[1] + p[2] * q[2]) / (np_ * nq)
    return math.acos(max(-1.0, min(1.0, c))) * 180.0 / math.pi


def sd_from_sums(n, s, ss):
    """Population SD from count, sum and sum of squares."""
    if n == 0:
        return 0.0
    mean = s / n
    return math.sqrt(max(0.0, ss / n - mean * mean))
