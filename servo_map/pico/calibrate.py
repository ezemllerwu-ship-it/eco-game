# ============================================================
#  CALIBRATE: run this in Thonny, once for each servo
# ============================================================
# It finds three things and saves them in calibration.json on the Pico:
#   1. the exact signal where the servo stands still
#   2. which direction is up
#   3. how many seconds a full trip takes, up and down
#
# Keep a hand on the power switch. Nothing stops it at the BOTTOM but you.

import json
import time
from machine import PWM, Pin

SERVO_PINS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
RUN_US = 100        # MUST match main.py


def load():
    try:
        with open("calibration.json") as f:
            return json.load(f)
    except OSError:
        return {}


def timed_run(pwm, us, stop_us, message):
    input("Press Enter to START. " + message)
    pwm.duty_ns(us * 1000)
    start = time.ticks_us()
    input("Press Enter the moment it gets there... ")
    seconds = time.ticks_diff(time.ticks_us(), start) / 1000000
    pwm.duty_ns(stop_us * 1000)
    return seconds


def calibrate(region):
    pwm = PWM(Pin(SERVO_PINS[region - 1]))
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

    if up_s < 1 or down_s < 1:
        print("That trip was under 1 second, too fast to be accurate. Not saved.")
        return
    cal = load()
    cal[str(region)] = {"stop_us": stop_us, "reverse": reverse,
                        "up_s": round(up_s, 3), "down_s": round(down_s, 3)}
    with open("calibration.json", "w") as f:
        json.dump(cal, f)
    print("Saved region %d: up %.2f s, down %.2f s" % (region, up_s, down_s))


if __name__ == "__main__":
    print("Calibrated so far:", sorted(int(k) for k in load()))
    calibrate(int(input("Which region (1-11)? ")))
