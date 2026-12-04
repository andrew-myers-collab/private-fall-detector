"""Synthetic motion set (spec section 7). All data is invented; none comes from a person."""
import math
import os
import random

FS = 50
DT = 1.0 / FS
NOISE_G = 0.02
T_FALL = 10.0  # impact time in the fall scenes
E = 1e-9


def _ramp(t, t0, t1, a0, a1):
    if t <= t0:
        return a0
    if t >= t1:
        return a1
    return a0 + (a1 - a0) * (t - t0) / (t1 - t0)


def _pulse(t, tc, peak):
    # 60 ms half-sine centered on tc; m reaches `peak` at tc
    if abs(t - tc) >= 0.03 - E:
        return 0.0
    return (peak - 1.0) * math.sin(math.pi * (t - tc + 0.03) / 0.06)


def _ff(t, t_imp, dur):
    # free fall = 0.3 x gravity for `dur` s, ending one sample before the impact peak
    return 0.3 if t_imp - 0.02 - dur - E <= t < t_imp - 0.02 - E else 1.0


def _walk(t, t0, t1, amp=0.25, hz=1.8):
    return amp * math.sin(2 * math.pi * hz * (t - t0)) if t0 <= t < t1 else 0.0


def _make(rng, dur, theta, axis="x", scale=lambda t: 1.0, zadd=lambda t: 0.0, button=lambda t: 0):
    rows = []
    for k in range(int(round(dur * FS))):
        t = k * DT
        th = math.radians(theta(t))
        g = (0.0, -math.sin(th), math.cos(th)) if axis == "x" else (math.sin(th), 0.0, math.cos(th))
        s = scale(t)
        rows.append((t, g[0] * s + rng.gauss(0, NOISE_G), g[1] * s + rng.gauss(0, NOISE_G),
                     g[2] * s + zadd(t) + rng.gauss(0, NOISE_G), button(t)))
    return rows


def _fall(rng, peak, tilt, ff, axis="x", button=lambda t: 0, move=False):
    def scale(t):
        s = _ff(t, T_FALL, ff) + _pulse(t, T_FALL, peak)
        if move and t >= T_FALL + 1.0:
            s += 0.212 * math.sin(2 * math.pi * 2.0 * t)  # arm motion, SD 0.15 g
        return s
    return _make(rng, 50, lambda t: _ramp(t, T_FALL - ff - 0.3, T_FALL, 0, tilt), axis, scale,
                 lambda t: _walk(t, 5, 8.5), button)


def _stumble_tilt(t):
    return _ramp(t, 8, 8.5, 0, 30) if t < 8.5 else _ramp(t, 8.5, 9.5, 30, 0)


SCENES = {
    "walk.csv": lambda r: _make(r, 65, lambda t: 0, zadd=lambda t: _walk(t, 5, 65)),
    "sit_down.csv": lambda r: _make(r, 20, lambda t: _ramp(t, 6, 7, 0, 20), scale=lambda t: 1 + _pulse(t, 7, 1.6)),
    "lie_in_bed.csv": lambda r: _make(r, 70, lambda t: _ramp(t, 6, 9, 0, 90),
                                      scale=lambda t: 1 + _pulse(t, 9, 1.3)),
    "jump.csv": lambda r: _make(r, 20, lambda t: 0, scale=lambda t: _ff(t, 7, 0.3) + _pulse(t, 7, 3.5)),
    "stumble.csv": lambda r: _make(r, 20, _stumble_tilt, scale=lambda t: 1 + _pulse(t, 8.5, 2.7),
                                   zadd=lambda t: _walk(t, 5, 8) + _walk(t, 9.5, 20)),
    "run_stairs.csv": lambda r: _make(r, 35, lambda t: 0,
                                      zadd=lambda t: 1.2 * max(0.0, math.sin(2 * math.pi * 2.8 * (t - 5)))
                                      if t >= 5 else 0.0),
    "fall_forward.csv": lambda r: _fall(r, 4.2, 85, 0.4),
    "fall_backward.csv": lambda r: _fall(r, 3.8, -80, 0.35),
    "fall_lateral.csv": lambda r: _fall(r, 3.6, 90, 0.3, axis="y"),
    "fall_no_freefall.csv": lambda r: _fall(r, 3.3, 80, 0.0),
    "fall_cancelled.csv": lambda r: _fall(r, 4.2, 85, 0.4, button=lambda t: int(20.0 - E <= t < 20.5 - E)),
    "drop_device.csv": lambda r: _fall(r, 6.0, 90, 0.4),
    "fall_then_move.csv": lambda r: _fall(r, 4.2, 85, 0.4, move=True),
    "slow_slide.csv": lambda r: _make(r, 50, lambda t: _ramp(t, 9, 11, 0, 80),
                                      scale=lambda t: 1 + _pulse(t, 11, 1.5)),
}


def generate(out_dir, seed=5):
    """Write every scene to out_dir. The same seed gives the same bytes."""
    os.makedirs(out_dir, exist_ok=True)
    for name, scene in SCENES.items():
        rows = scene(random.Random("%d:%s" % (seed, name)))
        with open(os.path.join(out_dir, name), "w", newline="\n") as f:
            f.write("t_s,ax,ay,az,button\n")
            for t, ax, ay, az, b in rows:
                f.write("%.2f,%.3f,%.3f,%.3f,%d\n" % (t, ax, ay, az, b))
    return sorted(SCENES)
