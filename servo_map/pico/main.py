# ============================================================
#  PICO 2 W: reads the knob, drives the 11 continuous servos
# ============================================================
# Copy main.py, motion.py and calibrate.py onto the Pico with Thonny.
# Run calibrate.py FIRST. main.py only moves servos that are calibrated.
#
# Talks to the Pi 4 over the USB cable, one line of text at a time:
#   Pi -> Pico   PING                 "I'm here"
#                POS p1 p2 ... p11    where each region should go (0-1000)
#                HOME                 go find the hard stops again
#   Pico -> Pi   KNOB n               knob position (0-4095)
#                HOMING / HOMED       homing started / finished

import json
import select
import sys
import time
from machine import ADC, PWM, Pin
from motion import Mover

# ----- Settings -----
SERVO_PINS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]   # region 1 = GP0 ... region 11 = GP10
KNOB_PIN = 26                # middle leg of the potentiometer (3.3 V max!)
RUN_US = 100                 # speed. MUST match calibrate.py
MIN_MOVE = 30                # smallest move, out of 1000
HOME_AT_ONCE = 2             # how many servos go up together (stalling uses a lot of power)
HOME_EXTRA = 1.3             # run 30% longer than a full trip so it surely hits the stop
MIDDLE = 500                 # where every piece goes after homing (0-1000)
MIDDLE_HOLD_S = 2            # wait there this long before following the knob
HOME_PAUSE_S = 0.5           # rest between homing groups
REHOME_AFTER_MOVES = 12      # after this many moves by any servo, re-home when...
REHOME_IDLE_S = 20           # ...nobody has touched the knob for this long
REHOME_MUST_MOVES = 25       # after this many, re-home as soon as everything is still
KNOB_TOUCHED = 25            # knob change that counts as somebody touching it (0-4095)
PI_TIMEOUT_S = 3             # stop talking if the Pi goes quiet
STOP_HOLD_S = 0.2            # send "stop" this long, then no signal at all


class Servo:
    def __init__(self, pin, cal):
        self.pwm = PWM(Pin(pin))
        self.pwm.freq(50)
        self.pwm.duty_ns(0)
        self.stop_us = cal["stop_us"]
        self.sign = -1 if cal["reverse"] else 1
        self.mover = Mover(cal["up_s"], cal["down_s"], MIN_MOVE)
        self.driving = 0
        self.stopped_for = 0.0

    def drive(self, direction, dt):
        if direction != 0:
            self.pwm.duty_ns((self.stop_us + self.sign * direction * RUN_US) * 1000)
        elif self.driving != 0:
            self.pwm.duty_ns(self.stop_us * 1000)
            self.stopped_for = 0.0
        elif self.stopped_for < STOP_HOLD_S:
            self.stopped_for += dt
            if self.stopped_for >= STOP_HOLD_S:
                self.pwm.duty_ns(0)      # no signal = can't creep
        self.driving = direction

    def off(self):
        self.pwm.duty_ns(0)


def load_servos():
    try:
        with open("calibration.json") as f:
            cal = json.load(f)
    except OSError:
        print("No calibration.json. Run calibrate.py first.")
        return {}
    servos = {}
    for region, pin in enumerate(SERVO_PINS, 1):
        if str(region) in cal:
            servos[region] = Servo(pin, cal[str(region)])
    return servos


class Homing:
    # 1. Drives servos UP for a set time, a few at a time, into the top stop.
    # 2. Then moves them all to the middle together.
    def __init__(self, servos):
        self.servos = servos
        self.groups = []
        regions = sorted(servos)
        for i in range(0, len(regions), HOME_AT_ONCE):
            self.groups.append([servos[r] for r in regions[i:i + HOME_AT_ONCE]])
        self.group = None
        self.timer = 0.0
        self.to_middle = False

    # How long to drive up. If we roughly know where it is, the trip is shorter.
    def seconds_up(self, mover):
        trip = HOME_EXTRA
        if mover.pos is not None:
            trip = min(trip, (1000 - mover.pos) / 1000 + 0.35)
        return trip * mover.up_s

    # Returns True when every servo has been homed and is in the middle.
    def tick(self, dt):
        if self.to_middle:
            moving = False
            for s in self.servos.values():
                s.mover.set_target(MIDDLE)
                s.drive(s.mover.tick(dt), dt)
                moving = moving or s.mover.dir != 0
            if moving:
                self.timer = MIDDLE_HOLD_S
            self.timer -= dt
            return self.timer <= 0

        self.timer -= dt
        # Everything not homing right now must be stopped.
        for s in self.servos.values():
            if self.group is None or s not in self.group:
                s.drive(0, dt)
        if self.group is not None:
            for s in self.group:
                if self.timer > 0:
                    s.drive(1, dt)
                else:
                    s.drive(0, dt)
                    s.mover.homed()
            if self.timer > 0:
                return False
            self.group = None
            self.timer = HOME_PAUSE_S
        if self.timer > 0:
            return False
        if not self.groups:
            self.to_middle = True
            self.timer = MIDDLE_HOLD_S
            return False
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


def main():
    servos = load_servos()
    adc = ADC(KNOB_PIN)
    pi = Pi()
    knob = read_knob(adc)
    sent_knob = None
    since_sent = 0.0
    rest_knob = knob
    idle_for = 0.0
    targets = None           # newest positions from the Pi
    homing = Homing(servos)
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
                if words[0] == "POS" and len(words) == len(SERVO_PINS) + 1:
                    try:
                        targets = [int(w) for w in words[1:]]
                    except ValueError:
                        continue
                elif words[0] == "HOME" and homing is None:
                    homing = Homing(servos)
                    pi.say("HOMING")

            # ----- the knob -----
            knob += (read_knob(adc) - knob) * 0.2     # smooth out the jitter
            since_sent += dt
            if sent_knob is None or abs(knob - sent_knob) > 6 or since_sent > 0.5:
                pi.say("KNOB %d" % knob)
                sent_knob = knob
                since_sent = 0.0

            # ----- the servos -----
            if homing is not None:
                if homing.tick(dt):
                    homing = None
                    pi.say("HOMED")
            else:
                for region, s in servos.items():
                    if targets is not None:
                        s.mover.set_target(targets[region - 1])
                    s.drive(s.mover.tick(dt), dt)

            # ----- fix drift: find the hard stops again now and then -----
            if abs(knob - rest_knob) > KNOB_TOUCHED:
                rest_knob = knob
                idle_for = 0.0
            idle_for += dt
            if homing is None and servos:
                moves = max(s.mover.moves for s in servos.values())
                still = all(s.mover.dir == 0 for s in servos.values())
                idle = moves >= REHOME_AFTER_MOVES and idle_for > REHOME_IDLE_S
                if still and (idle or moves >= REHOME_MUST_MOVES):
                    homing = Homing(servos)
                    pi.say("HOMING")

            time.sleep_ms(5)
    finally:
        for s in servos.values():
            s.off()


if __name__ == "__main__":
    main()
