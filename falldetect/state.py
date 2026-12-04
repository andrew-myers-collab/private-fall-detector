"""Alert state machine (PRE, CAN, ALM) and RAM event log (PRV003). CircuitPython-safe."""
from falldetect import config as C

EPS = 1e-6
MONITOR, PREALARM, ALARM = "monitor", "prealarm", "alarm"


class Alert:
    def __init__(self, prealarm_s=C.PREALARM_S, hold_s=C.ALARM_HOLD_S):
        self.prealarm_s = prealarm_s
        self.hold_s = hold_s
        self.state = MONITOR
        self.start = None
        self.alarm_t = None
        self.hold_start = None

    def trigger(self, t):
        """PRE001: start the pre-alarm. Returns False when an alert is already active."""
        if self.state != MONITOR:
            return False
        self.state, self.start = PREALARM, t
        return True

    def step(self, t, pressed):
        """Call once per sample. Returns 'CAN001', 'ALM001', 'ALM002' or None."""
        if self.state == PREALARM:
            if t - self.start >= self.prealarm_s - EPS:
                self.state, self.alarm_t, self.hold_start = ALARM, t, None
                return "ALM001"
            if pressed:
                self.state = MONITOR
                return "CAN001"
        elif self.state == ALARM:
            if not pressed:
                self.hold_start = None
                return None
            if self.hold_start is None:
                self.hold_start = t
            if t - self.hold_start >= self.hold_s - EPS:
                self.state = MONITOR
                return "ALM002"
        return None

    def outputs(self, t):
        """Returns (buzzer on, loud, light on) for time t."""
        if self.state == PREALARM:
            return ((t - self.start) % 2.0 < 0.2, False, True)  # soft beep 0.2 s every 2 s, steady light
        if self.state == ALARM:
            on = (t - self.alarm_t) % 1.0 < 0.5  # 0.5 s on, 0.5 s off; light 1 flash/s
            return (on, True, on)
        return (False, False, False)


class EventLog:
    """PRV003: RAM only, at most LOG_MAX events, four fields only."""
    FIELDS = ("t_s", "id", "peak_g", "angle_deg")

    def __init__(self, cap=C.LOG_MAX):
        self.cap = cap
        self.items = []

    def add(self, event):
        self.items.append({k: event.get(k) for k in self.FIELDS})
        if len(self.items) > self.cap:
            self.items.pop(0)
