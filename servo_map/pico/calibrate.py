# ============================================================
#  CALIBRATE (OLD WAY): run this in Thonny, once for each servo
# ============================================================
# Easier: use the Calibrate button on the Pi's touchscreen instead.
# Stop main.py first (Ctrl-C in Thonny) so only one thing drives the servos.
#
# It finds three things and saves them in calibration.json on the Pico:
#   1. the exact signal where the servo stands still
#   2. which direction is up
#   3. how many seconds a full trip takes, up and down
#
# Keep a hand on the power switch. Nothing stops it at the BOTTOM but you.

# Only for NORMAL (spinning) servos. Set up special (positional) servos on
# the touchscreen.

import json
import time
from machine import PWM, Pin

USABLE_PINS = list(range(23)) + [27, 28]    # same as main.py


# Trips MUST be timed at the speed main.py drives at, or main.py's guess
# of where each piece is will be wrong (and it can run past the bottom).
def speed_in_use():
    try:
        with open("settings.json") as f:
            return int(json.load(f).get("run_us", 400))
    except (OSError, ValueError, AttributeError, TypeError):
        return 400                   # main.py's default


RUN_US = speed_in_use()


def load(name="calibration.json"):
    try:
        with open(name) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def timed_run(pwm, us, stop_us, message):
    input("Press Enter to START. " + message)
    pwm.duty_ns(us * 1000)
    start = time.ticks_us()
    input("Press Enter the moment it gets there... ")
    seconds = time.ticks_diff(time.ticks_us(), start) / 1000000
    pwm.duty_ns(stop_us * 1000)
    return seconds


def calibrate(region, pin):
    pwm = PWM(Pin(pin))
    pwm.freq(50)
    stop_us = 1500
    try:
        # 1. find the standing-still signal
        while True:
            pwm.duty_ns(stop_us * 1000)
            key = input("stop = %d us. Creeping? type + or - to nudge, Enter if still: " % stop_us)
            if key == "":
                break
            stop_us += 2 * key.count("+") - 2 * key.count("-")

        # 2. which way is up
        input("Put the piece near the MIDDLE. Press Enter for a short bump. ")
        pwm.duty_ns((stop_us + RUN_US) * 1000)
        time.sleep(0.4)
        pwm.duty_ns(stop_us * 1000)
        reverse = input("Did it go UP? (y/n): ").strip().lower().startswith("n")
        up = stop_us + (-RUN_US if reverse else RUN_US)
        down = stop_us + (RUN_US if reverse else -RUN_US)

        # 3. time the trip (the first run just gets it to the top)
        timed_run(pwm, up, stop_us, "It goes UP to the hard stop.")
        down_s = timed_run(pwm, down, stop_us, "It goes DOWN. Stop it at the bottom of the stroke.")
        up_s = timed_run(pwm, up, stop_us, "It goes UP to the hard stop.")
    finally:
        pwm.duty_ns(0)

    if up_s < 1 or down_s < 1 or up_s > 60 or down_s > 60:
        print("Each trip must take 1 to 60 seconds to be accurate. Not saved.")
        return
    # The pin goes in wiring.json (like the touchscreen does), the rest in calibration.json.
    wiring = load("wiring.json")
    for k in list(wiring):               # one pin drives one servo
        if k != str(region) and isinstance(wiring[k], dict) and wiring[k].get("pin") == pin:
            del wiring[k]
    wiring[str(region)] = {"pin": pin, "kind": "C"}
    with open("wiring.json", "w") as f:
        json.dump(wiring, f)
    cal = load()
    cal[str(region)] = {"kind": "C", "stop_us": stop_us, "reverse": reverse,
                        "run_us": RUN_US, "up_s": round(up_s, 3), "down_s": round(down_s, 3)}
    with open("calibration.json", "w") as f:
        json.dump(cal, f)
    print("Saved region %d (GP%d): up %.2f s, down %.2f s" % (region, pin, up_s, down_s))


if __name__ == "__main__":
    print("Calibrated so far:", sorted(int(k) for k in load()))
    region = int(input("Which region (1-11)? "))
    pin = int(input("Which GP pin is its servo plugged into? GP"))
    if pin not in USABLE_PINS:
        print("GP%d can't drive a servo (GP23-25 and GP29 run the wireless, GP26 is the knob)."
              % pin)
    else:
        calibrate(region, pin)
