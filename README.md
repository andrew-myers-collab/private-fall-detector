> **WARNING:** This is a hobby reference design, not a medical device and not a medical alert system. It
can miss a fall and it can alarm when no fall happened. It calls no one; it only sounds a local alarm. Do
not rely on it in place of a listed personal emergency response system or medical advice.

# falldetect

[![ci](https://github.com/andrew-myers-collab/private-fall-detector/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/private-fall-detector/actions/workflows/ci.yml)

## Problem
Many people who live alone fear a fall that they cannot report. Most fall alert products send motion data to a
cloud service. `falldetect` is a local-only fall detector for a waist-worn 3-axis accelerometer. It uses
threshold rules, a 30 s pre-alarm with a cancel button, and a loud local alarm. It has no radio or network code.

## Privacy design
- The repository has no radio or network code. Nothing calls a person, a phone or a server.
- The firmware keeps no motion data. Each sample goes through the rules and then the firmware discards it.
- The firmware keeps a RAM log of 50 events maximum. Each entry has `t_s` (time since boot), `id`, `peak_g`
  and `angle_deg` only. A power cycle erases it.

| Test | What it proves |
|---|---|
| PRV001 | An AST scan finds no import of `socket`, `urllib`, `http`, `wifi`, `socketpool`, `_bleio` or `ssl` in any `.py` file. |
| PRV002 | The firmware has no write-mode `open(` and no `storage.remount`, so it cannot write files. |
| PRV003 | The event log keeps 50 entries maximum and only the four fields above. |
| PRV004 | `analyze` writes no file unless you give `-o`. |
| columns | Generated CSV files have only the `t_s,ax,ay,az,button` columns. |

## How it works
Input: 50 Hz samples in g, with gravity, device on the waist, +z up when you stand.
m = sqrt(ax² + ay² + az²). The gravity estimate gvec is a 0.5 Hz first-order low-pass on each axis.

| Rule | Condition |
|---|---|
| CAL001 | Mean gvec over the first 5 s gives the upright reference u. |
| CAL002 | Refuse calibration when the SD of m in those 5 s is more than 0.05 g. |
| FAL001 | Free fall: m < 0.6 g for 4 samples (0.08 s) or more. |
| FAL002 | Impact: m ≥ 2.5 g within 1.0 s after a free fall, or m ≥ 3.0 g alone. Peak in the next 0.2 s; impacts within 2 s merge. |
| FAL003 | Posture: angle between mean gvec at [t_i-2, t_i-1] s and [t_i+2, t_i+3] s is 50° or more. No pre-window: use u. |
| FAL004 | Stillness: SD of m over [t_i+2, t_i+4] s is less than 0.08 g. |
| FALL | FAL002 and FAL003 and FAL004, decided at t_i + 4 s. |
| PRE001 | Pre-alarm for 30 s: soft beep 0.2 s every 2 s, light on. |
| CAN001 | A button press in the pre-alarm cancels. |
| ALM001 | No press: loud alarm 0.5 s on / 0.5 s off, light at 1 flash/s (WCAG 2.2 SC 2.3.1 allows 3 maximum). |
| ALM002 | Hold the button 3 s to stop the alarm. |
| LIE001 | Long lie: off by default (`LONG_LIE_S = 0`), because lying in bed trips it. |

All thresholds are in `falldetect/config.py`. They are project starting values in the style of Bourke et al.
(2007). They are not validated thresholds. The core (`signal.py`, `rules.py`, `state.py`, `config.py`) imports
only `math`, so the firmware runs the same code.

## Quick start
Python 3.12 or later. Standard library only.

```
python -m falldetect demo                                  # generate the synthetic set and score it
python -m falldetect analyze samples/fall_forward.csv      # one file, text output
python -m falldetect analyze samples/fall_forward.csv --format json -o report.json
python -m falldetect generate my-set --seed 7              # another synthetic set
python -m unittest discover -s tests -t .                  # tests
```
Exit codes: `analyze` 0 = no event, 1 = at least one FALL, 2 = usage or CSV error.
`evaluate` and `demo` 0 = every file matches its expected outcome, 1 = otherwise.

## Sample output
`python -m falldetect demo`:
```
drop_device.csv  alarm  expected alarm  OK
fall_backward.csv  alarm  expected alarm  OK
fall_cancelled.csv  cancelled  expected cancelled  OK
fall_forward.csv  alarm  expected alarm  OK
fall_lateral.csv  alarm  expected alarm  OK
fall_no_freefall.csv  alarm  expected alarm  OK
fall_then_move.csv  none  expected none  OK
jump.csv  none  expected none  OK
lie_in_bed.csv  none  expected none  OK
run_stairs.csv  none  expected none  OK
sit_down.csv  none  expected none  OK
slow_slide.csv  none  expected none  OK
stumble.csv  none  expected none  OK
walk.csv  none  expected none  OK
confusion: tp 5  fp 1  tn 6  fn 2
14 file(s): 14 OK
Synthetic data only; not real-world accuracy.
```

`python -m falldetect analyze samples/fall_forward.csv`:
```
samples/fall_forward.csv: FALL at 14.00 s (impact 4.2 g, angle 85 deg, still) -> ALARM at 44.00 s
```

Confusion table on the synthetic set (a "positive" is any FALL, cancelled or not):

| | Detected | Not detected |
|---|---|---|
| Real fall (7) | tp 5 | fn 2 |
| No fall (7) | fp 1 | tn 6 |

The `confusion` object in `analyze --format json` counts only file names that are in `falldetect/expected.py`.

## Known false alerts and misses
The synthetic set includes these cases on purpose, so that the limits are visible:
- `drop_device.csv` (false alert): a dropped device has free fall, a 6 g impact, lands flat and stays still.
  The rules cannot tell this from a fall.
- `fall_then_move.csv` (miss): a person falls and then moves an arm (SD 0.15 g). FAL004 fails, so no alarm.
- `slow_slide.csv` (miss): a slow slide from a chair to the floor has a 1.5 g peak only. FAL002 fails.
- Long lie (LIE001) can find the slow slide, but it is off because it also alarms when a person lies in bed.

## Firmware and wiring
`firmware/code.py` is for CircuitPython 9 or later. Copy these files to the board:
- `firmware/code.py` and `firmware/accel.py` to the root of `CIRCUITPY`.
- `falldetect/__init__.py`, `config.py`, `signal.py`, `rules.py`, `state.py` to `CIRCUITPY/lib/falldetect/`.

Parts:
- Power: a LiPo battery or a USB power bank only. Do not connect mains power.
- Accelerometer: any 3-axis I2C accelerometer that can sample at 50 Hz, on SDA/SCL.
- Buzzer: a piezo buzzer on `D5` (PWM). Loud and soft use different duty cycles.
- Light: an LED with a series resistor on `D6`. Status LED red on `D10`, green on `D11` (both on = amber).
- Button: a momentary button from `D9` to GND (internal pull-up).
- Battery sense: `A2` through a 2:1 divider. Below 3.4 V for 30 s gives one chirp per minute.

Set `I2C_ADDR`, `DATA_REG`, `LSB_PER_G` and `INIT_WRITES` in `firmware/accel.py` from the data sheet of your
sensor. While they are `None`, the firmware prints `CONFIG: set accel constants from the data sheet` and stays
in fault (amber). To calibrate, stand upright and hold the button for 5 s. Three chirps mean CAL002 refused the
calibration; stand still and try again.

## What listed systems meet
UL 1637, Home Health Care Signaling Equipment (5th edition, 2017), is the standard that listed home health care
signaling systems meet. This project claims none of it. IEC 60601-1-11:2015+A1:2020 describes the home healthcare
environment that real home medical devices must survive; this project was not tested against it.

## Human verification status
Not done. A person must do these steps before the repository is public:
- [ ] Set the accelerometer constants from the data sheet; check +z reads 1.00 +/- 0.05 g when upright.
- [ ] Bench test: 50 runs each of walking, sitting, lying in bed, stairs; record false pre-alarms.
- [ ] Falls only with a test dummy or padded drop rig onto a crash mat, never a person; record per direction.
- [ ] Buzzer heard from another room; cancel button easy to find by touch; 24 h battery; chirp heard.
- [ ] Privacy review: read the firmware and confirm no data leaves the device and nothing is stored.
- [ ] Confirm the threshold values against Bourke et al. (2007) and current published fall-detection studies.

## Limits
- No accuracy figure applies to real use. The confusion table shows only how the rules act on synthetic data.
- The thresholds are starting values, not validated values.
- The firmware was not run on hardware by this project. Pin names and the sensor byte order may need changes.
- No gyroscope, no machine learning, no health measures.

## References
1. UL 1637, Home Health Care Signaling Equipment, 5th edition (2017).
2. IEC 60601-1-11:2015+A1:2020, home healthcare environment. Not verified.
3. Bourke, O'Brien, Lyons, "Evaluation of a threshold-based tri-axial accelerometer fall detection algorithm",
   Gait & Posture 26(2), 2007. Not verified.
4. W3C WCAG 2.2 (Recommendation, October 2023), SC 2.3.1 Three Flashes or Below Threshold.

All data is synthetic. No file in this repository comes from a real person or a real device.

## License
MIT. See `LICENSE`.
