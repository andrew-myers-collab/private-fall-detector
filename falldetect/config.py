"""Project starting values in the style of Bourke et al. 2007. These are not validated thresholds."""
FS = 50                 # sample rate, Hz
FREEFALL_G = 0.6        # FAL001: m below this is free fall
FREEFALL_MIN_S = 0.08   # FAL001: minimum free fall time (4 samples)
IMPACT_G = 2.5          # FAL002: impact after free fall
IMPACT_ALONE_G = 3.0    # FAL002: impact without free fall
IMPACT_WINDOW_S = 1.0   # FAL002: time from free fall end to impact
PEAK_SEARCH_S = 0.2     # FAL002: peak search after the first impact sample
MERGE_S = 2.0           # FAL002: merge impacts closer than this
ANGLE_DEG = 50          # FAL003: posture change
STILL_SD_G = 0.08       # FAL004: stillness limit
PREALARM_S = 30         # PRE001: time to cancel
ALARM_HOLD_S = 3.0      # ALM002: hold time to stop the alarm
CAL_S = 5               # CAL001: calibration time
CAL_SD_G = 0.05         # CAL002: refuse calibration above this SD
LONG_LIE_S = 0          # LIE001: 0 = off (lying in bed trips it)
LIE_ANGLE_DEG = 60      # LIE001: angle from upright
LOG_MAX = 50            # PRV003: RAM log size
