# ============================================================
#  PICO 2 W: reads the knob, drives the 11 region servos
# ============================================================
# Copy main.py and motion.py onto the Pico. Set up each servo with the
# Calibrate button on the Pi's touchscreen panel. main.py only moves
# servos that have been set up.
#
# Servos can be plugged into any free pin. Which pin each region's servo
# is on, and which kind it is, is kept in wiring.json. The calibrations
# (trip times, or bottom/top pulses) are kept apart in calibration.json,
# so calibrating again or erasing calibrations never forgets the pins.
#
# Two kinds of servo:
#   normal (C)   continuous: spins round and round, can't tell where it is,
#                so its position is guessed from trip times (motion.py)
#   special (P)  knows where it is (each pulse = an exact spot). It pretends
#                to be a normal servo (see FakeSpin and PosServo): calibrated
#                the same way, runs the same code, but really is where the
#                code thinks it is
#
# Stopping a normal servo = no signal at all, so there is no "stand still"
# signal to tune.
#
# Talks to the Pi 4 over the USB cable, one line of text at a time:
#   Pi -> Pico   PING                 "I'm here"
#                POS p1 p2 ... p11    where each region should go (0-1000)
#                HOME                 go find the top again
#                OFF                  every servo off until the next POS or HOME
#                CAL ON               calibrate mode: stop everything, wait for CALPWM
#                CALPWM pin us        send pin GPx this exact pulse (0 = no signal;
#                                     a special servo's pin pretends to spin)
#                WIRE r pin kind      region r's servo is on GPpin, kind C or P
#                                     (saved in wiring.json)
#                SAVE r kind rev up down   save servo r's calibration (kind C/P,
#                                        rev 0/1, trip seconds)
#                CLEARCAL             (calibrate mode) delete every calibration
#                                     (the pins in wiring.json are kept)
#                CLEARWIRE            (calibrate mode) forget every pin and kind
#                                     (wiring.json; the calibrations are kept)
#                CAL OFF              leave calibrate mode, re-home
#                SETTINGS?            send the settings
#                SET key value        change one setting (saved in settings.json;
#                                     a new run_us re-homes)
#                SET DEFAULTS         put every setting back to the default
#   Pico -> Pi   KNOB n               knob position (0-4095)
#                HOMING / HOMED       homing started / finished
#                ALL OFF              every servo is off
#                CAL ON run_us stop_us r:pin:kind:state ...   in calibrate mode, + every
#                                     region with a pin or a calibration. state is
#                                     ok, redo (needs calibrating again) or new (pin
#                                     known, not calibrated). pin "-" = not known.
#                SETTINGS key=value ...
#                WIRED r / SAVED r / CLEARED / WIRECLEARED / CAL OFF
#                WIREFAIL r [SHARED other]   pin not saved (SHARED: it shares its
#                                     signal with region other's pin)
#                SAVEFAIL r           calibration not saved
#                PAUSE pin / GO pin   (calibrate mode) a special servo stopped to
#                                     re-count / carries on (stopwatch: don't count it)

import json
import os
import select
import sys
import time
from machine import ADC, PWM, Pin
from motion import Mover

# ----- Settings -----
REGIONS = 11
# Pins a servo may be plugged into. GP23-25 and GP29 belong to the Pico W's
# wireless chip, and GP26 is the knob.
USABLE_PINS = list(range(23)) + [27, 28]
KNOB_PIN = 26                # middle leg of the potentiometer (3.3 V max!)
PULSE_MIN = 500              # special servos: pulses never go outside these
PULSE_MAX = 2500
SPECIAL_US_PER_S = 800       #   how fast they "spin" (pulse us per second at full speed)
RECENTER_US = 900            #   pulse more than this from 1500? re-count:
RECENTER_HOLD_S = 0.5        #     hold still this long (let it catch up),
RECENTER_OFF_S = 2.0         #     signal off this long (it forgets its count;
                             #     0.5 s was too short: it jumped back),
                             #     then 1500 = where it is now, and carry on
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


# Pins 16 apart (GP2 and GP18, ...) share ONE signal inside the Pico: they
# always send exactly the same pulses, so two servos on them can't move apart.
def pwm_output(pin):
    return pin % 16


def pin_of(c):
    try:
        pin = int(c["pin"])
    except (KeyError, TypeError, ValueError, IndexError):
        return None
    return pin if pin in USABLE_PINS else None


# A normal (continuous) servo: spins, can't tell where it is.
class Servo:
    positional = False

    def __init__(self, pin, cal):
        self.pwm = PWM(Pin(pin))
        self.pwm.freq(50)
        self.pwm.duty_ns(0)
        self.sign = -1 if cal["reverse"] else 1
        self.mover = Mover(cal["up_s"], cal["down_s"], CFG)
        self.us = 0                      # pulse being sent now (0 = none)

    def set_target(self, target):
        self.mover.set_target(target)

    def update(self, dt):
        self.drive(self.mover.tick(dt))

    # True when we don't know where it is (it must be homed before moving).
    def lost(self):
        return self.mover.pos is None

    def forget(self):
        self.mover.pos = None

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

    # Pressed against the top stop (end of homing).
    def homed(self):
        self.mover.homed()

    def busy(self):
        return False


# A special servo, made to act exactly like a normal one: same calibration
# (bump, timed trips), same code (Mover, homing, everything). It's told
# "spin at this speed" like any servo, and pretends to: it spins at
# SPECIAL_US_PER_S at full speed, by being sent the position it would have
# spun to. So the guessed position a normal servo can only hope for is
# where this one really is.
#
# These servos go to an exact spot for each pulse, but only within a few
# turns. They count from wherever they are when their signal starts, though,
# so they have no real limit: when the pulse gets near the end of the range,
# hold still a moment, cut the signal (it forgets its count), and start again
# at 1500 = right here. (A short pause in long moves.)
#
# Its calibration is a normal one (reverse, up_s, down_s): reverse means a
# bigger pulse goes down, and the whole trip is SPECIAL_US_PER_S x the trip time.
class PosServo(Servo):
    positional = True

    def __init__(self, pin, cal):
        Servo.__init__(self, pin, cal)
        self.up_sign = self.sign
        self.span = SPECIAL_US_PER_S * (cal["up_s"] + cal["down_s"]) / 2
        self.cmd = 0.0          # speed it was told to spin at (-1 ... 1)
        self.vpos = None        # where it would have spun to (0-1000 like Mover.pos)
        self.ref = None         # vpos where it was when its count last started at 1500
        self.timer = 0.0
        self.held = 0.0         # vpos it was held at for the re-count
        # It may have had a signal a moment ago (before calibrating, or a
        # restart), so wait until it has surely forgotten that count.
        self.phase, self.timer, self.limp = "off", RECENTER_OFF_S, True

    def drive(self, speed):
        self.cmd = speed        # emulate() turns this into pulses

    # True while re-counting: the servo is paused, so everything waits for it
    # (its Mover here, and the homing timer).
    def busy(self):
        return self.phase is not None

    def update(self, dt):
        if self.phase is not None:
            return              # re-counting: the Mover waits too
        Servo.update(self, dt)  # the Mover, exactly like a normal servo
        if self.mover.pos is not None:
            self.vpos = self.mover.pos

    def homed(self):
        self.mover.homed()
        self.vpos = 1000.0
        # Stop pushing into the top, and count from here: top = 1500.
        self.held = 1000.0
        self.send(0)
        self.phase, self.timer, self.limp = "off", RECENTER_OFF_S, False

    def send(self, us):
        if us != self.us:
            self.pwm.duty_ns(us * 1000)
            self.us = us

    def pulse_at(self, vpos):
        return STOP_US + self.up_sign * (vpos - self.ref) * self.span / 1000

    # Call every loop, BEFORE update / homing (like a real servo: it moves
    # at the speed it was given last time).
    def emulate(self, dt):
        m = self.mover
        # Re-counting: the servo is paused, so its position doesn't change.
        if self.phase == "hold":
            self.timer -= dt
            if self.timer <= 0:
                self.send(0)                 # signal off: it forgets its count
                self.phase, self.timer, self.limp = "off", RECENTER_OFF_S, False
            return
        if self.phase == "off":
            self.timer -= dt
            if self.timer > 0:
                return
            self.phase = None
            if self.limp:                    # switched off (ALL OFF): it has forgotten
                self.limp = False            # its count now; stay limp until it has
                return                       # to move, then count from there
            self.ref = self.held             # it counts from where it stopped
            self.vpos = self.held
            self.send(STOP_US)
            return
        if self.vpos is None:
            if not self.cmd:
                return
            self.vpos = 0.0 if m.pos is None else m.pos   # just started (homing)
            self.ref = None
        if self.cmd and dt > 0:
            way = 1 if self.cmd > 0 else -1
            self.vpos += way * m.real_speed(abs(self.cmd)) * m.rate(way) * dt
        if self.ref is None:                 # no signal yet: it counts from here
            if not self.cmd:
                return                       # (stays limp until it has to move)
            self.ref = self.vpos
            self.send(STOP_US)
            return
        p = self.pulse_at(self.vpos)
        if abs(p - STOP_US) > RECENTER_US:
            p = max(PULSE_MIN, min(PULSE_MAX, p))
            # the vpos of the pulse actually sent (in case it was cut to the range)
            self.held = self.ref + (p - STOP_US) * 1000 / (self.up_sign * self.span)
            self.send(int(p + 0.5))
            self.phase, self.timer = "hold", RECENTER_HOLD_S
            return
        self.send(int(p + 0.5))

    # Its count only resets after RECENTER_OFF_S without a signal. A signal
    # sooner would make it jump back to its old count, so wait like a re-count
    # (busy: the Mover and homing wait too), then stay limp.
    def off(self):
        self.pwm.duty_ns(0)
        self.us = 0
        self.cmd = 0.0
        self.ref = None         # next signal starts its count again (from vpos)
        self.phase, self.timer, self.limp = "off", RECENTER_OFF_S, True

    def forget(self):
        self.mover.pos = None
        self.vpos = None


def load_json(name):
    try:
        with open(name) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_json(name, data):
    with open(name, "w") as f:
        json.dump(data, f)


def load_calibration():
    return load_json("calibration.json")


def load_wiring():
    return load_json("wiring.json")


# Region r's wiring as {"pin": n, "kind": "C"/"P"}, or None if not known.
def wire_of(wiring, r):
    w = wiring.get(str(r))
    pin = pin_of(w)
    if pin is None:
        return None
    return {"pin": pin, "kind": kind_of(w)}


# Calibrations from before wiring.json kept the pin inside: move it out.
def move_old_pins():
    cal = load_calibration()
    wiring = load_wiring()
    moved = False
    for k, c in cal.items():
        if isinstance(c, dict) and "pin" in c:
            if pin_of(c) is not None and wire_of(wiring, k) is None:
                wiring[k] = {"pin": pin_of(c), "kind": kind_of(c)}
            del c["pin"]
            moved = True
    if moved:
        save_json("wiring.json", wiring)     # pins first, so none can be lost
        save_json("calibration.json", cal)


def trip_ok(seconds):
    return TRIP_MIN_S <= seconds <= TRIP_MAX_S     # also False for nan


def kind_of(c):
    return "P" if isinstance(c, dict) and c.get("kind") == "P" else "C"


# Trip times only hold at the speed they were measured at. Faster than that,
# the guessed position falls behind and the piece runs past the bottom.
def same_speed(c):
    try:
        return int(c.get("run_us", CALIBRATED_AT)) == CFG["run_us"]
    except (AttributeError, TypeError, ValueError):
        return False


# A broken entry must never crash main.py or drive a servo with nonsense
# numbers, so anything that doesn't look right is skipped. c is the
# calibration, w the wiring (or None). Returns what's wrong, or None.
def setup_problem(c, w):
    if w is None:
        return "its pin isn't set"
    if not isinstance(c, dict):
        return "setup looks wrong"
    if kind_of(c) != w["kind"]:
        return "calibrated as the other kind of servo"
    try:
        if kind_of(c) == "P" and "up_s" not in c:
            return "set up the old way"
        if not (trip_ok(float(c["up_s"])) and trip_ok(float(c["down_s"]))):
            return "trip times look wrong"
    except (KeyError, TypeError, ValueError):
        return "setup looks wrong"
    # (A special servo's pretend speed doesn't change with the speed setting.)
    if kind_of(c) == "C" and not same_speed(c):
        return "set up at another speed"
    return None


def load_servos():
    cal = load_calibration()
    if not cal:
        print("No calibration.json. Calibrate first.")
        return {}
    wiring = load_wiring()
    servos = {}
    outputs = {}                         # signal inside the Pico -> region using it
    for key in sorted((k for k in cal if k.isdigit()), key=int):
        region = int(key)
        c = cal[key]
        if not 1 <= region <= REGIONS:
            continue
        w = wire_of(wiring, key)
        problem = setup_problem(c, w)
        if problem:
            print("Servo %d: %s, skipped. Calibrate it again." % (region, problem))
            continue
        pin = w["pin"]
        if pwm_output(pin) in outputs:
            print("Servo %d: GP%d shares its signal with servo %d's pin, skipped. "
                  "Move it to another pin." % (region, pin, outputs[pwm_output(pin)]))
            continue
        outputs[pwm_output(pin)] = region
        made = PosServo if kind_of(c) == "P" else Servo
        servos[region] = made(pin, {"reverse": bool(c.get("reverse")),
                                    "up_s": float(c["up_s"]),
                                    "down_s": float(c["down_s"])})
    return servos


# Every servo homes the same way (special ones too: they act like normal ones).
def start_homing(servos):
    return Homing(servos)


class Homing:
    # Drives servos UP for a set time, a few at a time, into the top stop.
    # The top is home: each piece stays there until it's told where to go.
    def __init__(self, servos):
        self.servos = servos
        self.groups = []
        # Special servos home in their own groups: their timer waits while
        # they re-count, and a normal servo must not keep pushing meanwhile.
        for special in (False, True):
            regions = [r for r in sorted(servos) if servos[r].positional == special]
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
        if not (self.group and any(s.busy() for s in self.group)):
            self.timer -= dt             # (paused while a servo re-counts)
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
                    s.homed()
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


# Calibrate mode, special servo: pretends to be a normal one, so it's
# calibrated the same way. A "spin" pulse (away from 1500, full speed at
# run_us away) makes it move steadily, SPECIAL_US_PER_S at full speed, by
# sending it positions. 1500 or 0 = stand still (it keeps its signal, so it
# holds the piece). It re-counts like PosServo, and tells the Pi
# (PAUSE pin, then GO pin) so the stopwatch doesn't count the pauses.
class FakeSpin:
    def __init__(self, pwm, pin, say):
        self.pwm, self.pin, self.say = pwm, pin, say
        self.speed = 0.0
        self.pos = 0.0          # where it has spun to, in pulse us
        self.ref = None         # pos where its count last started at 1500 (None: no signal)
        self.phase = None       # None, "hold" or "off" while re-counting
        self.timer = 0.0
        self.held = 0.0
        self.limp = False       # True: switched off (STOP), don't restart the signal
        self.paused = False     # told the Pi PAUSE
        self.us = 0

    def send(self, us):
        if us != self.us:
            self.pwm.duty_ns(us * 1000)
            self.us = us

    def set(self, us):
        was = self.speed
        if us == 0 or us == STOP_US:
            self.speed = 0.0
        else:
            self.speed = max(-1.0, min(1.0, (us - STOP_US) / CFG["run_us"]))
        # Stopped: re-count, so its count starts again from where it REALLY
        # is. (Run on into a stop, a normal servo just slips; this one's count
        # would run on past the stop, and the next trip would start late.)
        if was and not self.speed and self.ref is not None and self.phase is None:
            self.held = self.pos
            self.phase, self.timer = "hold", RECENTER_HOLD_S
            self.pause()

    def pause(self):
        if not self.paused:
            self.paused = True
            self.say("PAUSE %d" % self.pin)

    def go(self):
        if self.paused:
            self.paused = False
            self.say("GO %d" % self.pin)

    def tick(self, dt):
        if self.phase == "hold":
            self.timer -= dt
            if self.timer <= 0:
                self.send(0)                 # signal off: it forgets its count
                self.phase, self.timer = "off", RECENTER_OFF_S
            return
        if self.phase == "off":
            if self.limp and self.speed:
                self.pause()                 # told to move, but it must wait
            self.timer -= dt
            if self.timer > 0:
                return
            self.phase = None
            if self.limp:
                self.limp = False
            else:
                self.ref = self.held         # it counts from where it stopped
                self.pos = self.held
                self.send(STOP_US)
            self.go()
            return
        if self.speed and dt > 0:
            self.pos += self.speed * SPECIAL_US_PER_S * dt
        if self.ref is None:                 # no signal yet: it counts from here
            if self.speed:
                self.ref = self.pos
                self.send(STOP_US)
            return
        p = STOP_US + self.pos - self.ref
        if abs(p - STOP_US) > RECENTER_US:
            p = max(PULSE_MIN, min(PULSE_MAX, p))
            self.held = self.ref + p - STOP_US
            self.send(int(p + 0.5))
            self.phase, self.timer = "hold", RECENTER_HOLD_S
            self.pause()
            return
        self.send(int(p + 0.5))

    # Signal really off (STOP, leaving calibrate mode). Its count only
    # resets after RECENTER_OFF_S, so it waits that long before moving again.
    def off(self):
        self.speed = 0.0
        if self.phase == "off" and self.limp:
            return                           # already off and waiting
        if self.us == 0 and self.ref is None and self.phase is None:
            return                           # never had a signal
        self.send(0)
        self.ref = None
        self.phase, self.timer, self.limp = "off", RECENTER_OFF_S, True
        self.go()


# Calibrate mode: the Pi drives one servo by hand from the touchscreen.
class Calibrator:
    def __init__(self, say):
        self.say = say
        self.pwms = {}
        self.fakes = {}                      # special servo's pin -> its FakeSpin
        self.kinds = {}                      # pin -> "C" / "P" (from wiring.json)
        self.read_kinds()

    def read_kinds(self):
        self.kinds = {}
        for w in load_wiring().values():
            pin = pin_of(w)
            if pin is not None:
                self.kinds[pin] = w.get("kind", "C") if isinstance(w, dict) else "C"
        # A pin that's no longer a special servo: stop pretending on it.
        for pin in list(self.fakes):
            if self.kinds.get(pin) != "P":
                self.fakes[pin].send(0)
                del self.fakes[pin]

    def pulse(self, pin, us):
        if pin not in USABLE_PINS:
            return
        if pin not in self.pwms:
            p = PWM(Pin(pin))
            p.freq(50)
            self.pwms[pin] = p
        if self.kinds.get(pin) == "P":
            if pin not in self.fakes:
                self.fakes[pin] = FakeSpin(self.pwms[pin], pin, self.say)
            self.fakes[pin].set(us)
            return
        self.pwms[pin].duty_ns(max(0, min(PULSE_MAX, us)) * 1000)

    def tick(self, dt):
        for f in self.fakes.values():
            f.tick(dt)

    def all_off(self):
        for pin, p in self.pwms.items():
            if pin in self.fakes:
                self.fakes[pin].off()
            else:
                p.duty_ns(0)

    def save(self, region, entry):
        cal = load_calibration()
        cal[str(region)] = entry
        save_json("calibration.json", cal)

    # Region r's servo is on this pin. One pin drives one servo, so any
    # other region that was on this pin loses it (its calibration stays,
    # but it won't move until it gets a pin again).
    def wire(self, region, pin, kind):
        wiring = load_wiring()
        for k in list(wiring):
            if k != str(region) and pin_of(wiring[k]) == pin:
                del wiring[k]
        wiring[str(region)] = {"pin": pin, "kind": kind}
        save_json("wiring.json", wiring)
        self.read_kinds()

    # Only the calibrations: wiring.json (the pins) is kept.
    def clear(self):
        self.all_off()
        try:
            os.remove("calibration.json")
        except OSError:
            pass                     # already gone

    # Only the pins and kinds: calibration.json is kept.
    def clear_wiring(self):
        self.all_off()
        try:
            os.remove("wiring.json")
        except OSError:
            pass                     # already gone
        self.read_kinds()


# Every region with a pin or a calibration, for the Pi: "3:17:C:ok" = region
# 3 is a normal servo on GP17 and calibrated. See CAL ON at the top.
def setup_list():
    cal = load_calibration()
    wiring = load_wiring()
    keys = set(k for k in cal if k.isdigit()) | set(k for k in wiring if k.isdigit())
    out = []
    outputs = set()                      # same rule as load_servos: first one wins
    for r in sorted(keys, key=int):
        w = wire_of(wiring, r)
        if r not in cal:
            state = "new"
        elif setup_problem(cal[r], w):
            state = "redo"
        elif pwm_output(w["pin"]) in outputs:
            state = "redo"               # shares a signal: won't be driven
        else:
            state = "ok"
        if w is not None and state != "new":
            outputs.add(pwm_output(w["pin"]))
        out.append("%s:%s:%s:%s" % (r, "-" if w is None else w["pin"],
                                    w["kind"] if w else kind_of(cal.get(r)), state))
    return " ".join(out)


# The region (other than this one) whose pin shares a signal with `pin`, or None.
def shared_with(region, pin):
    for k, w in load_wiring().items():
        other = pin_of(w)
        if (k != str(region) and other is not None and other != pin
                and pwm_output(other) == pwm_output(pin)):
            return k
    return None


# The calibration entry a SAVE line describes, or None if it doesn't look right.
# Normal and special servos are calibrated (and saved) the same way.
def save_entry(words):
    kind = words[2]
    if kind in ("C", "P") and len(words) == 6:
        up_s, down_s = float(words[4]), float(words[5])
        if trip_ok(up_s) and trip_ok(down_s):
            # Trip times depend on the speed, so remember which speed this was.
            return {"kind": kind, "reverse": words[3] == "1",
                    "up_s": up_s, "down_s": down_s, "run_us": CFG["run_us"]}
    return None


def main():
    load_settings()
    try:
        move_old_pins()
    except OSError as problem:
        print("Couldn't move the pins into wiring.json:", problem)
    servos = load_servos()
    adc = ADC(KNOB_PIN)
    pi = Pi()
    knob = read_knob(adc)
    sent_knob = None
    since_sent = 0.0
    targets = None           # newest positions from the Pi
    homing = start_homing(servos)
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
                    if words[0] == "POS" and len(words) == REGIONS + 1:
                        targets = [int(w) for w in words[1:]]
                        if all_off and calib is None:
                            all_off = False
                            # Stopped in the middle of homing? Then we don't
                            # know where it is: home again first.
                            if any(s.lost() for s in servos.values()):
                                homing = start_homing(servos)
                                pi.say("HOMING")
                    elif words[0] == "HOME" and (homing is None or all_off) and calib is None:
                        all_off = False
                        # Home is pressed when the pieces look wrong, so don't
                        # trust the guessed positions: do a full-length trip up.
                        for s in servos.values():
                            s.halt()
                            s.forget()
                        homing = start_homing(servos)
                        pi.say("HOMING")
                    elif words == ["OFF"]:
                        if calib is not None:
                            calib.all_off()
                        else:
                            if homing is not None:
                                # Half-homed pieces could be anywhere.
                                for s in servos.values():
                                    s.forget()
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
                            homing = start_homing(servos)
                            pi.say("HOMING")
                    elif words == ["CLEARCAL"] and calib is not None:
                        calib.clear()
                        pi.say("CLEARED")
                    elif words == ["CLEARWIRE"] and calib is not None:
                        calib.clear_wiring()
                        pi.say("WIRECLEARED")
                    elif words == ["CAL", "ON"]:
                        if calib is None:
                            for s in servos.values():
                                s.off()
                            servos = {}
                            homing = None
                            calib = Calibrator(pi.say)
                        pi.say("CAL ON %d %d %s" % (CFG["run_us"], STOP_US, setup_list()))
                    elif words == ["CAL", "OFF"] and calib is not None:
                        calib.all_off()
                        calib = None
                        all_off = False
                        servos = load_servos()
                        homing = start_homing(servos)
                        pi.say("CAL OFF")
                        pi.say("HOMING")
                    elif words[0] == "CALPWM" and calib is not None and len(words) == 3:
                        calib.pulse(int(words[1]), int(words[2]))
                    elif words[0] == "WIRE" and calib is not None and len(words) == 4:
                        r, pin, kind = int(words[1]), int(words[2]), words[3]
                        other = shared_with(r, pin)
                        if not 1 <= r <= REGIONS or pin not in USABLE_PINS or kind not in ("C", "P"):
                            pi.say("WIREFAIL %d" % r)
                        elif other is not None:
                            pi.say("WIREFAIL %d SHARED %s" % (r, other))
                        else:
                            calib.wire(r, pin, kind)
                            pi.say("WIRED %d" % r)
                    elif words[0] == "SAVE" and calib is not None and len(words) in (5, 6):
                        r = int(words[1])
                        entry = save_entry(words)
                        w = wire_of(load_wiring(), r)
                        # Its pin must be known, and be for the same kind of servo.
                        if (not 1 <= r <= REGIONS or entry is None or w is None
                                or w["kind"] != entry["kind"]):
                            pi.say("SAVEFAIL %d" % r)
                        else:
                            calib.save(r, entry)
                            pi.say("SAVED %d" % r)
                except (ValueError, OSError) as problem:
                    # A bad line, or the flash couldn't be written. Keep running:
                    # crashing here would leave the Pico at its >>> prompt.
                    pi.say("ERROR %s" % problem)
                    continue

            # ----- calibrate mode: only the Pi's hand controls run -----
            if calib is not None:
                if pi.quiet_for > PI_TIMEOUT_S:
                    calib.all_off()          # Pi went quiet: never leave a servo running
                calib.tick(dt)               # special servos pretend to spin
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
                for s in servos.values():    # everything stays off (special servos
                    if s.positional:         # count how long they've been off)
                        s.emulate(dt)
            elif homing is not None:
                for s in servos.values():
                    if s.positional:
                        s.emulate(dt)        # special servos: turn speeds into pulses
                if homing.tick(dt):
                    homing = None
                    pi.say("HOMED")
            else:
                for region, s in servos.items():
                    if s.positional:
                        s.emulate(dt)
                    if targets is not None:
                        s.set_target(targets[region - 1])
                    s.update(dt)

            time.sleep_ms(5)
    finally:
        for s in servos.values():
            s.off()
        if calib is not None:
            calib.all_off()


if __name__ == "__main__":
    main()
