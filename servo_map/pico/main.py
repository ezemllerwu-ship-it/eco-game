# ============================================================
#  PICO 2 W: reads the knob, drives the 11 continuous servos
# ============================================================
# Copy main.py and motion.py onto the Pico. Set up each servo with the
# Calibrate button on the Pi's touchscreen panel. main.py only moves
# servos that have been set up.
#
# Stopping = no signal at all, so there is no "stand still" signal to tune.
#
# Talks to the Pi 4 over the USB cable, one line of text at a time:
#   Pi -> Pico   PING                 "I'm here"
#                POS p1 p2 ... p11    where each region should go (0-1000)
#                HOME                 go find the top again
#                OFF                  every servo off until the next POS or HOME
#                CAL ON               calibrate mode: stop everything, wait for CALPWM
#                CALPWM r us          send servo r this exact pulse (0 = no signal)
#                SAVE r rev up down   save servo r's setup (rev 0/1, seconds)
#                CLEARCAL             (calibrate mode) delete every servo's setup
#                CAL OFF              leave calibrate mode, re-home
#                SETTINGS?            send the settings
#                SET key value        change one setting (saved in settings.json;
#                                     a new run_us re-homes)
#                SET DEFAULTS         put every setting back to the default
#   Pico -> Pi   KNOB n               knob position (0-4095)
#                HOMING / HOMED       homing started / finished
#                ALL OFF              every servo is off
#                CAL ON run_us stop_us r r r   in calibrate mode (+ set-up regions;
#                                     "3*" = servo 3 was set up at another speed)
#                SETTINGS key=value ...
#                SAVED r / CLEARED / CAL OFF

import json
import os
import select
import sys
import time
from machine import ADC, PWM, Pin
from motion import Mover

# ----- Settings -----
SERVO_PINS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]   # region 1 = GP0 ... region 11 = GP10
KNOB_PIN = 26                # middle leg of the potentiometer (3.3 V max!)
STOP_US = 1500               # middle of the servo signal; up/down are either side
HOME_AT_ONCE = 2             # how many servos go up together (stalling uses a lot of power)
HOME_PAUSE_S = 0.5           # rest between homing groups
# Only homing pushes past the top into the stop (setting home_push).
# Sending a piece to 100 just drives it to the top like any other position.
# Home is the TOP: after homing every piece stays at the top until it is
# told where to go, then goes straight there.
PI_TIMEOUT_S = 3             # stop talking if the Pi goes quiet
TRIP_MIN_S = 1.0             # a saved trip time outside this range is a mistake:
TRIP_MAX_S = 60.0            #   it would make the servo stop far too early or too late
# Homing only happens at start-up, on the Home button, and after calibrating.

# ----- Settings you can change from the touchscreen (saved in settings.json) -----
#   run_us    full speed: how far from STOP_US to drive (100 was too weak to turn)
#   start_us  gentlest pulse, used while speeding up / slowing down
#   accel_s   seconds from stopped to full speed (0 = instant)
#   decel_s   seconds from full speed to stopped (0 = instant)
#   home_push homing drives up this much longer than a full trip (0.3 = 30%),
#             so it surely ends pressed into the top stop
#   min_move  smallest move, out of 1000
#   down_adj  % of the calibrated distance it really travels going down
#   up_adj    same going up (goes too far? lower it; not far enough? raise it)
SETTING_ORDER = ("run_us", "start_us", "accel_s", "decel_s", "home_push", "min_move",
                 "down_adj", "up_adj")
DEFAULTS = {"run_us": 400, "start_us": 150, "accel_s": 0.3, "decel_s": 0.3,
            "home_push": 0.3, "min_move": 30, "down_adj": 100, "up_adj": 100}
LIMITS = {"run_us": (150, 500), "start_us": (50, 400), "accel_s": (0.0, 2.0),
          "decel_s": (0.0, 2.0), "home_push": (0.1, 1.0), "min_move": (5, 100),
          "down_adj": (70, 130), "up_adj": (70, 130)}
WHOLE_NUMBERS = ("run_us", "start_us", "min_move", "down_adj", "up_adj")
CALIBRATED_AT = 400          # speed that calibrations without a saved speed were done at
CFG = dict(DEFAULTS)         # the settings in use; the Movers read this too


def set_setting(key, value):
    if value != value:
        return                   # nan: ignore it
    low, high = LIMITS[key]
    value = max(low, min(high, value))
    CFG[key] = int(round(value)) if key in WHOLE_NUMBERS else value
    if CFG["start_us"] > CFG["run_us"]:
        CFG["start_us"] = CFG["run_us"]


def load_settings():
    try:
        with open("settings.json") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    # A damaged file must not stop main.py from starting: bad values are skipped.
    for key in SETTING_ORDER:
        if key in saved:
            try:
                set_setting(key, float(saved[key]))
            except (TypeError, ValueError):
                print("settings.json: bad %s, using the default" % key)


def save_settings():
    with open("settings.json", "w") as f:
        json.dump(CFG, f)


def settings_line():
    parts = []
    for key in SETTING_ORDER:
        v = CFG[key]
        parts.append(("%s=%d" % (key, v)) if key in WHOLE_NUMBERS else ("%s=%.3f" % (key, v)))
    return "SETTINGS " + " ".join(parts)


class Servo:
    def __init__(self, pin, cal):
        self.pwm = PWM(Pin(pin))
        self.pwm.freq(50)
        self.pwm.duty_ns(0)
        self.sign = -1 if cal["reverse"] else 1
        self.mover = Mover(cal["up_s"], cal["down_s"], CFG)
        self.us = 0                      # pulse being sent now (0 = none)

    # speed: -1 (full down) ... 0 (off) ... 1 (full up)
    def drive(self, speed):
        if speed == 0:
            us = 0                       # no signal = stopped, can't creep
        else:
            way = 1 if speed > 0 else -1
            low, high = CFG["start_us"], CFG["run_us"]
            us = STOP_US + self.sign * way * int(low + abs(speed) * (high - low))
        if us != self.us:
            self.pwm.duty_ns(us * 1000)
            self.us = us

    def off(self):
        self.pwm.duty_ns(0)
        self.us = 0

    # Stop right where it is and forget the target.
    def halt(self):
        self.off()
        self.mover.stop()


def load_calibration():
    try:
        with open("calibration.json") as f:
            cal = json.load(f)
    except (OSError, ValueError):
        return {}
    return cal if isinstance(cal, dict) else {}


def trip_ok(seconds):
    return TRIP_MIN_S <= seconds <= TRIP_MAX_S     # also False for nan


# A broken entry must never crash main.py or drive a servo with nonsense
# timings, so anything that doesn't look right is skipped.
def good_setup(c):
    try:
        return trip_ok(float(c["up_s"])) and trip_ok(float(c["down_s"]))
    except (KeyError, TypeError, ValueError):
        return False


# Trip times only hold at the speed they were measured at. Faster than that,
# the guessed position falls behind and the piece runs past the bottom.
def same_speed(c):
    try:
        return int(c.get("run_us", CALIBRATED_AT)) == CFG["run_us"]
    except (AttributeError, TypeError, ValueError):
        return False


def load_servos():
    cal = load_calibration()
    if not cal:
        print("No calibration.json. Calibrate first.")
        return {}
    servos = {}
    for region, pin in enumerate(SERVO_PINS, 1):
        c = cal.get(str(region))
        if c is None:
            continue
        if not good_setup(c):
            print("Servo %d setup looks wrong, skipped. Calibrate it again." % region)
        elif not same_speed(c):
            print("Servo %d was set up at another speed, skipped. Calibrate it again." % region)
        else:
            servos[region] = Servo(pin, {"reverse": bool(c.get("reverse")),
                                         "up_s": float(c["up_s"]),
                                         "down_s": float(c["down_s"])})
    return servos


class Homing:
    # Drives servos UP for a set time, a few at a time, into the top stop.
    # The top is home: each piece stays there until it's told where to go.
    def __init__(self, servos):
        self.servos = servos
        self.groups = []
        regions = sorted(servos)
        for i in range(0, len(regions), HOME_AT_ONCE):
            self.groups.append([servos[r] for r in regions[i:i + HOME_AT_ONCE]])
        self.group = None
        self.timer = 0.0

    # How long to drive up: a full trip plus home_push, so it surely ends
    # pressed into the top stop. If we roughly know where it is, shorter.
    def seconds_up(self, mover):
        push = CFG["home_push"]
        trip = 1 + push
        if mover.pos is not None:
            trip = min(trip, (1000 - mover.pos) / 1000 + max(push, 0.35))
        # One full trip up, with up_adj counted (at 130 the real trip is 30%
        # longer than calibrated, and homing must still reach the top).
        return trip * 1000 / mover.rate(1)

    # Returns True when every servo has been homed (is at the top).
    def tick(self, dt):
        self.timer -= dt
        # Everything not homing right now must be stopped.
        for s in self.servos.values():
            if self.group is None or s not in self.group:
                s.drive(0)
        if self.group is not None:
            for s in self.group:
                if self.timer > 0:
                    s.drive(1)
                else:
                    s.drive(0)
                    s.mover.homed()
            if self.timer > 0:
                return False
            self.group = None
            self.timer = HOME_PAUSE_S
        if self.timer > 0:
            return False
        if not self.groups:
            return True                  # all at the top
        self.group = self.groups.pop(0)
        self.timer = max(self.seconds_up(s.mover) for s in self.group)
        return False


class Pi:
    def __init__(self):
        self.poll = select.poll()
        self.poll.register(sys.stdin, select.POLLIN)
        self.text = ""
        self.quiet_for = 999.0

    # Returns every complete line that has arrived.
    def lines(self, dt):
        self.quiet_for += dt
        found = []
        while self.poll.poll(0):
            ch = sys.stdin.read(1)
            if not ch:
                break
            if ch in "\r\n":
                if self.text:
                    found.append(self.text)
                    self.quiet_for = 0.0
                self.text = ""
            elif len(self.text) < 120:
                self.text += ch
        return found

    # Only talk while the Pi is listening, so printing can never block
    # the loop while servos are moving.
    def say(self, message):
        if self.quiet_for < PI_TIMEOUT_S:
            print(message)


def read_knob(adc):
    total = 0
    for _ in range(16):
        total += adc.read_u16()
    return total / 16 / 16           # 0-4095


# Calibrate mode: the Pi drives one servo by hand from the touchscreen.
class Calibrator:
    def __init__(self):
        self.pwms = {}

    def pulse(self, region, us):
        if not 1 <= region <= len(SERVO_PINS):
            return
        if region not in self.pwms:
            p = PWM(Pin(SERVO_PINS[region - 1]))
            p.freq(50)
            self.pwms[region] = p
        self.pwms[region].duty_ns(max(0, min(2500, us)) * 1000)

    def all_off(self):
        for p in self.pwms.values():
            p.duty_ns(0)

    def save(self, region, reverse, up_s, down_s):
        cal = load_calibration()
        # Trip times depend on the speed, so remember which speed this was.
        cal[str(region)] = {"reverse": reverse, "up_s": up_s, "down_s": down_s,
                            "run_us": CFG["run_us"]}
        with open("calibration.json", "w") as f:
            json.dump(cal, f)

    def clear(self):
        self.all_off()
        try:
            os.remove("calibration.json")
        except OSError:
            pass                     # already gone


# Set-up regions for the Pi, "3*" if servo 3 was set up at a different speed.
def calibrated_list():
    cal = load_calibration()
    out = []
    for r in sorted((k for k in cal if k.isdigit()), key=int):
        if not good_setup(cal[r]):
            out.append(r + "*")          # broken entry: needs redoing too
        else:
            out.append(r if same_speed(cal[r]) else r + "*")
    return " ".join(out)


def main():
    load_settings()
    servos = load_servos()
    adc = ADC(KNOB_PIN)
    pi = Pi()
    knob = read_knob(adc)
    sent_knob = None
    since_sent = 0.0
    targets = None           # newest positions from the Pi
    homing = Homing(servos)
    calib = None             # a Calibrator while in calibrate mode
    all_off = False          # True after OFF: nothing moves until POS or HOME
    last = time.ticks_us()

    try:
        while True:
            now = time.ticks_us()
            dt = time.ticks_diff(now, last) / 1000000
            last = now

            # ----- messages from the Pi -----
            for line in pi.lines(dt):
                words = line.split()
                if not words:
                    continue
                try:
                    if words[0] == "POS" and len(words) == len(SERVO_PINS) + 1:
                        targets = [int(w) for w in words[1:]]
                        if all_off and calib is None:
                            all_off = False
                            # Stopped in the middle of homing? Then we don't
                            # know where it is: home again first.
                            if any(s.mover.pos is None for s in servos.values()):
                                homing = Homing(servos)
                                pi.say("HOMING")
                    elif words[0] == "HOME" and (homing is None or all_off) and calib is None:
                        all_off = False
                        # Home is pressed when the pieces look wrong, so don't
                        # trust the guessed positions: do a full-length trip up.
                        for s in servos.values():
                            s.halt()
                            s.mover.pos = None
                        homing = Homing(servos)
                        pi.say("HOMING")
                    elif words == ["OFF"]:
                        if calib is not None:
                            calib.all_off()
                        else:
                            if homing is not None:
                                # Half-homed pieces could be anywhere.
                                for s in servos.values():
                                    s.mover.pos = None
                            homing = None
                            targets = None
                            all_off = True
                            for s in servos.values():
                                s.halt()
                        pi.say("ALL OFF")
                    elif words == ["SETTINGS?"]:
                        pi.say(settings_line())
                    elif words[0] == "SET" and calib is None and (
                            words == ["SET", "DEFAULTS"]
                            or (len(words) == 3 and words[1] in LIMITS)):
                        old_speed = CFG["run_us"]
                        if words[1] == "DEFAULTS":
                            CFG.update(DEFAULTS)
                        else:
                            set_setting(words[1], float(words[2]))
                        save_settings()
                        pi.say(settings_line())
                        if CFG["run_us"] != old_speed:
                            # Trip times belong to one speed: stop everything,
                            # only keep servos set up at the new speed, and home
                            # those (the panel only sends this when its Settings
                            # screen is closed, and only if the speed really changed).
                            for s in servos.values():
                                s.halt()
                            servos = load_servos()
                            targets = None
                            all_off = False
                            homing = Homing(servos)
                            pi.say("HOMING")
                    elif words == ["CLEARCAL"] and calib is not None:
                        calib.clear()
                        pi.say("CLEARED")
                    elif words == ["CAL", "ON"]:
                        if calib is None:
                            for s in servos.values():
                                s.off()
                            servos = {}
                            homing = None
                            calib = Calibrator()
                        pi.say("CAL ON %d %d %s" % (CFG["run_us"], STOP_US, calibrated_list()))
                    elif words == ["CAL", "OFF"] and calib is not None:
                        calib.all_off()
                        calib = None
                        all_off = False
                        servos = load_servos()
                        homing = Homing(servos)
                        pi.say("CAL OFF")
                        pi.say("HOMING")
                    elif words[0] == "CALPWM" and calib is not None and len(words) == 3:
                        calib.pulse(int(words[1]), int(words[2]))
                    elif words[0] == "SAVE" and calib is not None and len(words) == 5:
                        r = int(words[1])
                        up_s, down_s = float(words[3]), float(words[4])
                        if 1 <= r <= len(SERVO_PINS) and trip_ok(up_s) and trip_ok(down_s):
                            calib.save(r, words[2] == "1", up_s, down_s)
                            pi.say("SAVED %d" % r)
                        else:
                            pi.say("SAVEFAIL %d" % r)
                except (ValueError, OSError) as problem:
                    # A bad line, or the flash couldn't be written. Keep running:
                    # crashing here would leave the Pico at its >>> prompt.
                    pi.say("ERROR %s" % problem)
                    continue

            # ----- calibrate mode: only the Pi's hand controls run -----
            if calib is not None:
                if pi.quiet_for > PI_TIMEOUT_S:
                    calib.all_off()          # Pi went quiet: never leave a servo running
                time.sleep_ms(5)
                continue

            # ----- the knob -----
            knob += (read_knob(adc) - knob) * 0.2     # smooth out the jitter
            since_sent += dt
            if sent_knob is None or abs(knob - sent_knob) > 6 or since_sent > 0.5:
                pi.say("KNOB %d" % knob)
                sent_knob = knob
                since_sent = 0.0

            # ----- the servos -----
            if all_off:
                pass                         # everything stays off
            elif homing is not None:
                if homing.tick(dt):
                    homing = None
                    pi.say("HOMED")
            else:
                for region, s in servos.items():
                    if targets is not None:
                        s.mover.set_target(targets[region - 1])
                    s.drive(s.mover.tick(dt))

            time.sleep_ms(5)
    finally:
        for s in servos.values():
            s.off()
        if calib is not None:
            calib.all_off()


if __name__ == "__main__":
    main()
