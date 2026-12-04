"""Streaming fall rules (CAL, FAL, LIE). Imports only the core, so CircuitPython can run it."""
from falldetect import config as C
from falldetect.signal import LowPass, angle_deg, magnitude, normalize, sd_from_sums

EPS = 1e-6
BUF_N = 128  # ring buffer of about 2.5 s at 50 Hz


class CalibrationError(Exception):
    """CAL002: the device moved during calibration."""


class Detector:
    """Feed one sample at a time with update(); it returns a list of new events."""

    def __init__(self, fs=C.FS, cal_s=C.CAL_S, long_lie_s=C.LONG_LIE_S):
        self.fs = fs
        self.lp = LowPass(fs)
        self.cal_n = int(round(cal_s * fs))
        self.ff_min_n = int(round(C.FREEFALL_MIN_S * fs))
        self.long_lie_s = long_lie_s
        self.u = None
        self._cal = [0, 0.0, 0.0, 0.0, 0.0, 0.0]  # n, gx, gy, gz, sum m, sum m^2
        self.ff_run = 0
        self.ff_end = None
        self.imp = None
        self.lie_start = None
        self.lie_fired = False
        self._bt = [None] * BUF_N
        self._bm = [0.0] * BUF_N
        self._bg = [None] * BUF_N
        self._bi = 0

    @property
    def calibrated(self):
        return self.u is not None

    def update(self, t, ax, ay, az):
        m = magnitude(ax, ay, az)
        g = self.lp.update((ax, ay, az))
        i = self._bi % BUF_N
        self._bt[i], self._bm[i], self._bg[i] = t, m, g
        self._bi += 1
        if self.u is None:
            self._calibrate(m, g)
            return []
        events = []
        self._freefall(t, m)
        self._impact(t, m, events)
        if self.long_lie_s > 0:
            self._long_lie(t, g, events)
        return events

    def _calibrate(self, m, g):
        c = self._cal
        c[0] += 1
        for k in range(3):
            c[k + 1] += g[k]
        c[4] += m
        c[5] += m * m
        if c[0] < self.cal_n:
            return
        sd = sd_from_sums(c[0], c[4], c[5])
        if sd > C.CAL_SD_G:
            raise CalibrationError("CAL002: SD of m %.3f g > %.2f g; stand still" % (sd, C.CAL_SD_G))
        self.u = normalize((c[1] / c[0], c[2] / c[0], c[3] / c[0]))  # CAL001

    def _freefall(self, t, m):
        # FAL001: a run of at least 4 samples below FREEFALL_G; it ends at the first sample above
        if m < C.FREEFALL_G:
            self.ff_run += 1
            return
        if self.ff_run >= self.ff_min_n:
            self.ff_end = t
        self.ff_run = 0

    def _pre(self, t_i):
        # Mean gvec over [t_i - 2, t_i - 1). None when the buffer does not hold the window.
        s, n = [0.0, 0.0, 0.0], 0
        for k in range(BUF_N):
            tb = self._bt[k]
            if tb is not None and t_i - 2.0 - EPS <= tb < t_i - 1.0 - EPS:
                for j in range(3):
                    s[j] += self._bg[k][j]
                n += 1
        if n < int(0.9 * self.fs):
            return None
        return (s[0] / n, s[1] / n, s[2] / n)

    def _impact(self, t, m, events):
        cand = m >= C.IMPACT_ALONE_G or (
            m >= C.IMPACT_G and self.ff_end is not None and t - self.ff_end <= C.IMPACT_WINDOW_S + EPS)
        imp = self.imp
        if cand:
            if imp is None or t - imp["t_i"] > C.MERGE_S + EPS:
                # A later separate impact replaces a pending one; it breaks that one's stillness anyway.
                imp = self.imp = {"t_i": t, "peak": 0.0, "end": t + C.PEAK_SEARCH_S}
            else:
                imp["end"] = max(imp["end"], t + C.PEAK_SEARCH_S)  # merge, keep the higher peak
        if imp is None:
            return
        if t <= imp["end"] + EPS and m > imp["peak"]:
            imp.update(t_i=t, peak=m, pre=self._pre(t), post=[0.0, 0.0, 0.0], pn=0, sn=0, s=0.0, ss=0.0)
            return
        dt = t - imp["t_i"]
        if dt < 2.0 - EPS:
            return
        if dt < 3.0 - EPS:
            g = self.lp.g
            for j in range(3):
                imp["post"][j] += g[j]
            imp["pn"] += 1
        if dt < 4.0 - EPS:
            imp["sn"] += 1
            imp["s"] += m
            imp["ss"] += m * m
            return
        self.imp = None
        pre = imp["pre"] or self.u  # FAL003: no pre-window, use u
        pn = imp["pn"]
        post = (imp["post"][0] / pn, imp["post"][1] / pn, imp["post"][2] / pn) if pn else pre
        angle = angle_deg(pre, post)
        sd = sd_from_sums(imp["sn"], imp["s"], imp["ss"])
        if angle >= C.ANGLE_DEG and sd < C.STILL_SD_G:  # FAL003 and FAL004
            events.append({"t_s": round(imp["t_i"] + 4.0, 2), "id": "FALL", "peak_g": round(imp["peak"], 2),
                           "angle_deg": round(angle, 1), "sd_g": round(sd, 3)})

    def _long_lie(self, t, g, events):
        n, s, ss = 0, 0.0, 0.0
        for k in range(self.fs):
            m = self._bm[(self._bi - 1 - k) % BUF_N]
            n, s, ss = n + 1, s + m, ss + m * m
        sd = sd_from_sums(n, s, ss)
        angle = angle_deg(self.u, g)
        if angle > C.LIE_ANGLE_DEG and sd < C.STILL_SD_G:
            if self.lie_start is None:
                self.lie_start = t
            if not self.lie_fired and t - self.lie_start >= self.long_lie_s - EPS:
                self.lie_fired = True
                events.append({"t_s": round(t, 2), "id": "LIE001", "peak_g": 0.0,
                               "angle_deg": round(angle, 1), "sd_g": round(sd, 3)})
        else:
            self.lie_start = None
            self.lie_fired = False
