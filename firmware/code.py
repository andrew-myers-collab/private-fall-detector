"""CircuitPython 9+ firmware for the local fall alert aid. Not a medical device.

No radio, no network, no file writes. Events stay in a RAM log of 50 entries.
Copy falldetect/{__init__,config,signal,rules,state}.py to CIRCUITPY/lib/falldetect/ and
this file plus accel.py to CIRCUITPY/. Change the pin names below to suit your board.
"""
import time

import analogio
import board
import busio
import digitalio
import pwmio

import accel
from falldetect.rules import CalibrationError, Detector
from falldetect.state import ALARM, MONITOR, Alert, EventLog

BUZZER_PIN = board.D5
LIGHT_PIN = board.D6
BUTTON_PIN = board.D9       # to GND, internal pull-up
STATUS_RED_PIN = board.D10  # red + green on = amber (fault)
STATUS_GREEN_PIN = board.D11
BATTERY_PIN = board.A2      # through a 2:1 divider
BATTERY_LOW_V = 3.4
SOFT, LOUD = 2000, 32768    # buzzer duty cycles
DT = 0.02                   # 50 Hz


def out_pin(pin):
    p = digitalio.DigitalInOut(pin)
    p.direction = digitalio.Direction.OUTPUT
    return p


buzzer = pwmio.PWMOut(BUZZER_PIN, frequency=2700, duty_cycle=0)
light = out_pin(LIGHT_PIN)
red = out_pin(STATUS_RED_PIN)
green = out_pin(STATUS_GREEN_PIN)
button = digitalio.DigitalInOut(BUTTON_PIN)
button.switch_to_input(pull=digitalio.Pull.UP)
battery = analogio.AnalogIn(BATTERY_PIN)


def pressed():
    return not button.value


def chirp(duty=SOFT, s=0.05):
    buzzer.duty_cycle = duty
    time.sleep(s)
    buzzer.duty_cycle = 0


def fault(message):
    # Stay here with the amber light on.
    print(message)
    red.value = green.value = True
    while True:
        time.sleep(1)


def battery_v():
    return battery.value / 65535 * battery.reference_voltage * 2


def calibrate(i2c):
    """CAL001: hold the button 5 s while standing. CAL002 refusal gives three chirps."""
    while True:
        green.value = int(time.monotonic() * 2) % 2 == 0  # slow blink: waiting
        if not pressed():
            time.sleep(0.05)
            continue
        det = Detector()
        t0 = time.monotonic()
        try:
            while pressed() and not det.calibrated:
                det.update(time.monotonic() - t0, *accel.read(i2c))
                time.sleep(DT)
        except CalibrationError as e:
            print(e)
            for _ in range(3):
                chirp()
                time.sleep(0.1)
            continue
        if det.calibrated:
            green.value = True
            chirp()
            return det


def main():
    if not accel.configured():
        fault("CONFIG: set accel constants from the data sheet")
    i2c = busio.I2C(board.SCL, board.SDA, frequency=400000)
    try:
        accel.init(i2c)
        accel.read(i2c)
    except Exception as e:
        fault("SENSOR: %s" % e)
    det = calibrate(i2c)
    alert, log = Alert(), EventLog()
    boot = time.monotonic()
    low_since, last_chirp = None, None
    next_t = time.monotonic()
    while True:
        t = time.monotonic() - boot  # t_s since boot, the only time kept
        for ev in det.update(t, *accel.read(i2c)):
            log.add(ev)
            alert.trigger(t)
        change = alert.step(t, pressed())
        if change:
            log.add({"t_s": round(t, 2), "id": change})
        beep, loud, lit = alert.outputs(t)
        buzzer.duty_cycle = (LOUD if loud else SOFT) if beep else 0
        light.value = lit
        if alert.state == MONITOR:
            v = battery_v()
            if v >= BATTERY_LOW_V:
                low_since = None
            elif low_since is None:
                low_since = t
            elif t - low_since >= 30 and (last_chirp is None or t - last_chirp >= 60):
                last_chirp = t
                chirp()
        red.value = alert.state == ALARM
        next_t += DT
        time.sleep(max(0.0, next_t - time.monotonic()))


main()
