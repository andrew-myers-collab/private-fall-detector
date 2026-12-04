import math

from falldetect.rules import Detector

UP = (0.0, 0.0, 1.0)
CAL_N = 250


def tilt(deg, mag=1.0):
    r = math.radians(deg)
    return (0.0, -math.sin(r) * mag, math.cos(r) * mag)


def feed(vectors, det=None):
    """Feed vectors at 50 Hz. Return (detector, events with sample index k)."""
    det = det or Detector()
    events = []
    for k, v in enumerate(vectors):
        events += [dict(e, k=k) for e in det.update(k * 0.02, *v)]
    return det, events


def fall_seq(ff_n=0, gap_n=0, peak=4.0, angle=90.0, sd=0.0, tail_n=350):
    """Calibrate, stand 2 s, free fall ff_n samples, gap_n upright samples, impact, then lie at angle.

    Returns (vectors, impact index). Post magnitudes alternate 1 +/- sd.
    """
    seq = [UP] * (CAL_N + 100) + [(0.0, 0.0, 0.3)] * ff_n + [UP] * gap_n
    k_i = len(seq)
    seq.append((0.0, 0.0, peak))
    seq += [tilt(angle, 1.0 + (sd if k % 2 else -sd)) for k in range(tail_n)]
    return seq, k_i
