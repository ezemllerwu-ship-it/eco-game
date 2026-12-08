# ============================================================
#  PI 4 TOUCHSCREEN PANEL: a slider for every region + a year slider
# ============================================================
# Run:   python3 map_panel.py          (use this INSTEAD of run_map.py,
#                                        only one can talk to the Pico)
# Quit:  the Quit button, or Esc
#
#  - Every region slider goes from 1 (bottom) to 100 (top).
#  - Drag the YEAR slider (or turn the knob) and every region jumps to
#    that year's real climate data. Past 2025 it shows the prediction
#    model's forecast for today's path, marked FORECAST next to the year.
#  - Drag any REGION slider to set that one by hand.
#  - CALIBRATE sets up a servo. Tap the GP pin it's plugged into. A new
#    pin wiggles its servo, then you tap which region it is and whether
#    it's a normal servo (spins round) or a special one (goes to a set
#    position). The Pico keeps that in wiring.json, apart from the
#    calibrations, so next time that pin goes straight to calibrating.
#    "Reassign a pin" asks again, for a pin whose servo changed.
#      Then a short bump to check which way is up, then up to the top,
#    then TWO rounds of a timed trip down and a timed trip back up (you
#    start each one and tap when it gets there). The two rounds are
#    averaged. Trips start at full speed at once and stop dead.
#      Special servos do exactly the same: the Pico makes them pretend to
#    spin. They stop now and then to re-count; the stopwatch skips those.
#  - Nothing is sent to the Pico until you touch something, so starting
#    the panel never moves the servos on its own. (One exception: if the
#    Pico was left stuck in calibrate mode, it is told to leave it, and
#    leaving calibrate mode always re-homes.)
#  - Only one copy can run at a time (it also won't run next to run_map.py).

import csv
import os
import queue
import sys
import threading
import time
import tkinter as tk

import serial
from serial.tools import list_ports

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "servo_positions.csv")
PICO_USB_ID = 0x2E8A

KNOB_LOW = 40
KNOB_HIGH = 4055
KNOB_TOUCHED = 25            # knob change that counts as somebody turning it
YEAR_STEP = 10               # the year slider and knob move in 10-year steps
SETTLE_MS = 500              # wait this long after the last change before moving servos

BUMP_S = 0.4                 # the direction check drives UP for this long
BRAKE_MS = 300               # a dead stop: hold the "stand still" signal this long, then off
UP_TIMEOUT = 3.0             # a timed trip up gives up if nobody taps within 3x the trip down
MAX_RUN_S = 30               # other runs stop the servo by themselves after this long
SPREAD_WARN = 0.15           # the two timed rounds differ by more than 15%? say so
TAP_GUARD_S = 0.4            # taps this soon after a button appears are a bounce: ignored
ANSWER_MS = 3000             # how long to wait for the Pico to answer
KICKS_ALLOWED = 3            # restarts of the Pico's main.py allowed per minute

# Pins a servo may be plugged into (same list as the Pico's main.py).
# GP23-25 and GP29 run the Pico W's wireless, GP26 is the knob.
USABLE_PINS = list(range(23)) + [27, 28]
WIGGLE_US = 250              # picking a pin wiggles that servo: this hard,
WIGGLE_S = 0.25              #   this long one way, then the same back
SPECIAL_SLOWER = 3.5         # special servos stop to re-count now and then, so a run
                             # takes up to this many times longer by the clock (time
                             # limits only: the stopwatch itself skips the pauses)


# Pins 16 apart (GP2 and GP18, ...) share ONE signal inside the Pico, so
# two servos on them always move together.
def pwm_output(pin):
    return pin % 16

LOCK_FILE = "/tmp/climate-map.lock"     # shared with run_map.py

# The Settings screen. The Pico keeps the real values (and the same limits
# and defaults). Nothing is sent until the screen is closed with Save.
#   key, name, explanation, step per tap, lowest, highest, default, how to show it
SETTINGS = [
    ("run_us", "Speed",
     "How hard it drives at full speed. Change it and every servo must be calibrated again.",
     25, 150, 500, 400, lambda v: "%d" % v),
    ("accel_s", "Speed-up time",
     "Seconds from stopped to full speed. 0 = jumps straight to full speed.",
     0.05, 0.0, 2.0, 0.3, lambda v: "%.2f s" % v),
    ("decel_s", "Slow-down time",
     "Seconds from full speed to stopped. 0 = stops dead.",
     0.05, 0.0, 2.0, 0.3, lambda v: "%.2f s" % v),
    ("start_us", "Gentlest speed",
     "Slowest it drives while speeding up or slowing down. Too low and it hums without moving.",
     25, 50, 400, 150, lambda v: "%d" % v),
    ("down_adj", "Down travel",
     "Goes down too far? Lower this. Not far enough? Raise it. 100% = as calibrated.",
     1, 70, 130, 100, lambda v: "%d%%" % v),
    ("up_adj", "Up travel",
     "Goes up too far? Lower this. Not far enough? Raise it. 100% = as calibrated.",
     1, 70, 130, 100, lambda v: "%d%%" % v),
    ("home_push", "Homing push",
     "Homing drives up this much longer than a full trip, so it surely reaches the top stop. "
     "Only homing pushes; setting a slider to 100 doesn't.",
     0.05, 0.1, 1.0, 0.3, lambda v: "%d%%" % round(v * 100)),
    ("min_move", "Smallest move",
     "Changes smaller than this many slider steps are skipped, so it doesn't jitter.",
     5, 5, 100, 30, lambda v: "%.1f" % (v / 10)),
]
REDO = "#c9a227"             # calibrated at a different speed

# Same scale as convert_climate.py, only used to show degrees on screen
# (degrees F above the pre-industrial average, 1850-1900, like the prediction model)
BOTTOM_F = -1.5
TOP_F = 8.5

REGIONS = [
    ("Northeast",    "ME NH VT MA RI CT NY PA NJ DE MD"),
    ("Upper South",  "WV VA KY TN NC"),
    ("Southeast",    "MS AL GA SC FL"),
    ("South Central", "TX OK AR LA"),
    ("Great Lakes",  "OH IN IL MI WI"),
    ("Plains",       "MO KS NE IA"),
    ("North Plains", "MN SD ND"),
    ("Southwest",    "UT CO AZ NM"),
    ("California",   "CA NV"),
    ("Rockies",      "MT WY"),
    ("Northwest",    "WA OR ID"),
]

BG = "#15181d"
PANEL = "#20252c"
TEXT = "#e8ecf1"
DIM = "#8b95a3"
ACCENT = "#f08a3c"
TROUGH = "#2e353f"
GOOD = "#3fae6a"
DANGER = "#d23b3b"
FORECAST = "#6cb4ff"         # years the prediction model forecasts

BUTTON = dict(font=("DejaVu Sans", 15, "bold"), bd=0, padx=14, pady=14,
              bg=TROUGH, fg=TEXT, activebackground=ACCENT, activeforeground=BG)
TOP_BUTTON = dict(BUTTON, padx=10)      # a bit narrower, so the year slider has room


# forecast[i] is True for years the prediction model forecasts (not measured).
def load_positions():
    years, rows, forecast = [], [], []
    with open(DATA, newline="") as f:
        for row in csv.DictReader(f):
            years.append(int(row["year"]))
            rows.append([int(row["region_%d" % r]) for r in range(1, len(REGIONS) + 1)])
            forecast.append(row.get("forecast") == "1")
    return years, rows, forecast


# The Pico works in 0-1000. The screen shows 1-100.
def to_slider(pico):
    return round(1 + pico * 99 / 1000)


def to_pico(slider):
    return round((slider - 1) * 1000 / 99)


def to_degrees(slider):
    return BOTTOM_F + to_pico(slider) / 1000 * (TOP_F - BOTTOM_F)


# Two programs talking to the Pico at once would fight (each sends its own
# positions), so only one may run. Returns the open lock, or None if taken.
def take_lock():
    try:
        import fcntl
    except ImportError:
        return True                  # not Linux: no lock
    f = open(LOCK_FILE, "a")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


# ------------------------------------------------------------
#  Talks to the Pico in the background so the screen never freezes
# ------------------------------------------------------------
class PicoLink(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.lock = threading.Lock()
        self.positions = None        # None = don't send anything yet
        self.dirty = False
        self.commands = queue.Queue()
        self.events = queue.Queue()  # ("status", text) / ("knob", n) / ("pico", text)
        self.calibrating = False     # the Calibrate screen is open

    def send_positions(self, positions):
        with self.lock:
            self.positions = list(positions)
            self.dirty = True

    def command(self, text):
        self.commands.put(text)

    def home(self):
        self.command("HOME")

    # Every servo off, and stop resending positions so they stay off.
    def all_off(self):
        with self.lock:
            self.positions = None
            self.dirty = False
        self.command("OFF")

    def find_port(self):
        if len(sys.argv) > 1:
            return sys.argv[1]
        for port in list_ports.comports():
            if port.vid == PICO_USB_ID:
                return port.device
        return None

    def run(self):
        while True:
            port = self.find_port()
            if port is None:
                self.events.put(("status", "Waiting for the Pico (USB)..."))
                time.sleep(2)
                continue
            try:
                # write_timeout: if the Pico stops reading, give up and reconnect
                # instead of freezing here forever.
                with serial.Serial(port, 115200, timeout=0.02, write_timeout=1) as link:
                    while not self.commands.empty():     # drop stale commands
                        self.commands.get_nowait()
                    if not self.calibrating:
                        # If the panel was closed on the Calibrate screen, the Pico
                        # is still in calibrate mode and would ignore every slider.
                        # (Ignored by a Pico that isn't in calibrate mode.)
                        self.command("CAL OFF")
                    self.events.put(("status", "Connected to Pico on " + port))
                    self.talk(link)
            except (serial.SerialException, OSError) as problem:
                self.events.put(("status", "Lost the Pico: %s" % problem))
                time.sleep(2)

    def talk(self, link):
        text = b""
        next_ping = 0
        next_kick = 0
        kicks = []                   # when main.py was last restarted
        while True:
            now = time.monotonic()
            while True:
                try:
                    link.write((self.commands.get_nowait() + "\n").encode())
                except queue.Empty:
                    break
            with self.lock:
                positions = self.positions
                dirty, self.dirty = self.dirty, False
            # Resend once a second too, so a Pico that was reset catches up.
            if positions is not None and (dirty or now > next_ping):
                link.write(("POS " + " ".join(map(str, positions)) + "\n").encode())
            if now > next_ping:
                link.write(b"PING\n")
                next_ping = now + 1

            text += link.read(link.in_waiting or 1)
            if len(text) > 4096:
                text = text[-1024:]      # never-ending line: keep only the end
            while b"\n" in text:
                line, text = text.split(b"\n", 1)
                words = line.decode("ascii", "ignore").split()
                if len(words) == 2 and words[0] == "KNOB" and words[1].isdigit():
                    self.events.put(("knob", int(words[1])))
                elif words and (words[0].startswith(">>>") or "NameError" in words[0]):
                    # The Pico is sitting at its >>> prompt instead of running
                    # main.py. Ctrl-C then Ctrl-D restarts main.py. But if main.py
                    # keeps crashing, stop: every restart re-homes the servos.
                    kicks = [t for t in kicks if now - t < 60]
                    if len(kicks) >= KICKS_ALLOWED:
                        if now > next_kick:
                            next_kick = now + 5
                            self.events.put(("status", "The Pico's main.py keeps crashing. "
                                                       "Open it in Thonny to see the error."))
                    elif now > next_kick:
                        link.write(b"\x03\x04")
                        kicks.append(now)
                        next_kick = now + 5
                        self.events.put(("status", "Connected - the Pico was at its prompt, "
                                                   "restarting its main.py..."))
                elif words:
                    self.events.put(("pico", " ".join(words)))


# ------------------------------------------------------------
#  Calibrate screen: bump to find which way is up, up to the top, then
#  twice: down until told to stop (timed), up until told to stop (timed)
# ------------------------------------------------------------
class CalibrateScreen:
    def __init__(self, panel):
        self.panel = panel
        self.link = panel.link
        self.root = panel.root
        self.region = None
        self.pin = None              # GP pin of the servo being set up
        self.kind = "C"              # "C" normal (spins round), "P" special (set position)
        self.reverse = False
        self.stop_us = 1500          # the Pico tells us its real values
        self.run_us = 100
        # What the Pico has saved: region -> {"pin": n or None, "kind": "C"/"P",
        # "redo": True if it needs doing again}
        self.setups = {}
        self.paused_at = None        # special servo: re-counting since (stopwatch waits)
        self.paused_s = 0.0          # special servo: seconds of re-counting in this run
        self.recounting = False      # special servo: the Pico said PAUSE (not GO yet)
        self.buttons_at = 0.0        # when set_buttons last put up new buttons
        self.step = None
        self.started = None          # when the current run started
        self.auto_job = None         # timer that stops a run nobody tapped for
        self.answer_job = None       # timer for "the Pico didn't answer"
        self.tick_job = None         # timer that updates the stopwatch
        self.brake_job = None        # timer that turns the signal off after a dead stop
        self.downs = []              # timed trips down, one per round
        self.ups = []                # timed trips up, one per round
        self.down_s = 0.0
        self.up_s = 0.0
        self.run_button = None

        self.frame = tk.Frame(self.root, bg=BG)
        header = tk.Frame(self.frame, bg=PANEL)
        header.pack(side="top", fill="x", padx=8, pady=(8, 4))
        self.title = tk.Label(header, text="Calibrate", font=("DejaVu Sans", 24, "bold"),
                              bg=PANEL, fg=ACCENT)
        self.title.pack(side="left", padx=14, pady=10)
        tk.Button(header, text="Back", command=self.close, **BUTTON).pack(side="right", padx=(4, 10))
        tk.Button(header, text="STOP", command=self.emergency_stop,
                  font=("DejaVu Sans", 18, "bold"), bd=0, padx=30, pady=12,
                  bg=DANGER, fg="white", activebackground="#ff5555",
                  activeforeground="white").pack(side="right", padx=4)

        self.instructions = tk.Label(self.frame, font=("DejaVu Sans", 19), bg=BG, fg=TEXT,
                                     wraplength=1180, justify="center")
        self.instructions.pack(side="top", pady=(22, 6))
        self.info = tk.Label(self.frame, text="", font=("DejaVu Sans", 30, "bold"),
                             bg=BG, fg=ACCENT)
        self.info.pack(side="top", pady=4)
        self.buttons = tk.Frame(self.frame, bg=BG)
        self.buttons.pack(side="top", expand=True)

    # ----- helpers -----
    # Every pulse is a dead start: full speed at once, no speeding up.
    def pulse(self, us):
        if self.brake_job is not None:           # a new command beats a pending "off"
            self.root.after_cancel(self.brake_job)
            self.brake_job = None
        if self.pin is not None:
            self.link.command("CALPWM %d %d" % (self.pin, us))

    # A dead stop: the "stand still" signal makes the servo brake hard,
    # where no signal at all lets it coast on a little. Then signal off.
    def brake(self):
        self.pulse(self.stop_us)

        def off():
            self.brake_job = None
            self.pulse(0)
        self.brake_job = self.root.after(BRAKE_MS, off)

    def up_us(self):
        return self.stop_us + (-self.run_us if self.reverse else self.run_us)

    def down_us(self):
        return self.stop_us + (self.run_us if self.reverse else -self.run_us)

    def say(self, text, info=""):
        self.instructions.config(text=text)
        self.info.config(text=info)

    def set_buttons(self, buttons, columns=None, big=False):
        for w in self.buttons.winfo_children():
            w.destroy()
        for c in range(8):           # undo the pin grid's equal-width columns
            self.buttons.columnconfigure(c, uniform="", weight=0)
        columns = columns or max(1, len(buttons))
        self.buttons_at = time.monotonic()
        made = []
        for n, (label, action, color) in enumerate(buttons):
            # New buttons often appear right where the last tap was: a tap
            # that comes too soon after is a bounce, so it's ignored.
            def tapped(action=action):
                if time.monotonic() - self.buttons_at >= TAP_GUARD_S:
                    action()
            b = tk.Button(self.buttons, text=label, command=tapped,
                          font=("DejaVu Sans", 28 if big else 20, "bold"), bd=0,
                          padx=60 if big else 26, pady=40 if big else 26,
                          bg=color or TROUGH, fg=TEXT, activebackground=ACCENT,
                          activeforeground=BG, wraplength=320)
            b.grid(row=n // columns, column=n % columns, padx=12, pady=10, sticky="nsew")
            made.append(b)
        return made

    def cancel(self):
        self.started = None
        if self.auto_job is not None:
            self.root.after_cancel(self.auto_job)
            self.auto_job = None

    # Start timing a run. If nobody taps within `limit` seconds, stop it.
    def start_run(self, limit=MAX_RUN_S, on_timeout=None):
        self.cancel()
        self.started = time.monotonic()
        # Still re-counting after the last stop? Then it waits: not moving yet.
        self.paused_at = self.started if self.recounting else None
        self.paused_s = 0.0
        if self.kind == "P":
            limit *= SPECIAL_SLOWER
        self.auto_job = self.root.after(int(limit * 1000), on_timeout or self.run_too_long)
        if self.tick_job is None:
            self.tick()

    # Seconds since the run started, not counting a special servo's re-count
    # pauses (it isn't moving then).
    def elapsed(self):
        now = time.monotonic()
        paused = self.paused_s + (now - self.paused_at if self.paused_at is not None else 0)
        return now - self.started - paused

    def run_too_long(self):
        self.auto_job = None
        self.cancel()
        self.pulse(0)
        self.step = "too_long"
        self.say("Nobody tapped, so it stopped by itself after %d s.\n"
                 "Nothing was saved. Let's start again from the top." % MAX_RUN_S)
        self.set_buttons([("Start again", self.show_up, ACCENT)], big=True)

    # A tap that comes right after the run started is a bounce from the
    # button that was just there (they sit in the same spot): ignore it.
    def bounced(self):
        return self.started is None or time.monotonic() - self.started < TAP_GUARD_S

    def wait_for_answer(self, step, message):
        if self.answer_job is not None:
            self.root.after_cancel(self.answer_job)

        def check():
            self.answer_job = None
            if self.step == step:
                self.say(message)
        self.answer_job = self.root.after(ANSWER_MS, check)

    def tick(self):
        if self.started is not None:
            self.info.config(text="%.1f s%s" % (self.elapsed(), "  (re-counting...)"
                                                if self.paused_at is not None else ""))
            self.tick_job = self.root.after(100, self.tick)
        else:
            self.tick_job = None

    # ----- opening / closing -----
    def open(self):
        self.region = None
        self.pin = None
        self.step = "waiting"
        self.title.config(text="Calibrate")
        self.say("Talking to the Pico...")
        self.set_buttons([])
        self.link.command("CAL ON")
        self.wait_for_answer("waiting", "The Pico didn't answer.\n\n"
                                        "It needs the new main.py with calibrate mode. Tap Back.")

    def close(self):
        self.cancel()
        self.pulse(0)
        self.step = None
        self.link.command("CAL OFF")
        self.panel.show_main()

    def emergency_stop(self):
        self.cancel()
        self.pulse(0)
        self.link.command("OFF")     # in calibrate mode: cuts EVERY servo's signal
        if self.pin is None:
            return
        self.step = "stopped"
        self.say("Stopped. GP%d has no signal now." % self.pin)
        if self.region is not None and self.wired_pin(self.region) == self.pin:
            again = ("Start this servo again", self.start_kind, None)
        else:
            again = ("Wiggle it again", self.wiggle, None)    # still finding its region
        self.set_buttons([again, ("Pick another pin", self.show_pick, None)])

    # ----- answers from the Pico -----
    def handle(self, words):
        if words[:2] == ["CAL", "ON"] and len(words) >= 4:
            self.run_us = int(words[2])
            self.stop_us = int(words[3])
            # "3:17:C:ok" = region 3, normal servo on GP17, set up. The last part
            # is ok / redo (needs doing again) / new (pin known, not set up yet).
            # A "-" pin = the pin isn't known yet.
            self.setups = {}
            for w in words[4:]:
                parts = w.split(":")
                if len(parts) != 4 or not parts[0].isdigit():
                    continue
                self.setups[int(parts[0])] = {
                    "pin": int(parts[1]) if parts[1].isdigit() else None,
                    "kind": parts[2], "state": parts[3]}
            if self.step == "waiting":
                self.show_pick()
        elif words[0] == "WIRED" and len(words) == 2 and self.step == "wiring":
            self.wired()
        elif words[0] == "WIREFAIL" and self.step == "wiring":
            self.step = "wire_failed"
            if len(words) == 4 and words[2] == "SHARED" and words[3].isdigit():
                self.say(self.shared_text(self.pin, int(words[3])))
            else:
                self.say("The Pico wouldn't take GP%d for this servo." % self.pin)
            self.set_buttons([("Pick another pin", self.show_pick, ACCENT)], big=True)
        elif words[0] == "SAVED" and len(words) == 2 and self.step == "saving":
            self.show_saved()
        elif words[0] == "SAVEFAIL" and self.step == "saving":
            self.step = "save_failed"
            self.say("The Pico said those times don't look right, so nothing was saved.\n"
                     "Each trip must take 1 to 60 seconds. Let's start again from the top.",
                     "down %.1f s   up %.1f s" % (self.down_s, self.up_s))
            self.set_buttons([("Start again", self.show_up, ACCENT)], big=True)
        # A special servo stopped to re-count / carries on: the stopwatch waits.
        elif words[0] in ("PAUSE", "GO") and len(words) == 2 and words[1] == str(self.pin):
            now = time.monotonic()
            self.recounting = words[0] == "PAUSE"
            if self.recounting:
                if self.started is not None and self.paused_at is None:
                    self.paused_at = now
            elif self.paused_at is not None:
                self.paused_s += now - self.paused_at
                self.paused_at = None
        elif words == ["CLEARED"] and self.step == "clearing":
            self.show_cleared()
        elif words == ["WIRECLEARED"] and self.step == "clearing_wire":
            self.show_wire_cleared()

    # ----- what's set up where -----
    def done_count(self):
        return sum(1 for s in self.setups.values() if s["state"] == "ok")

    def wired_pin(self, region):
        return self.setups.get(region, {}).get("pin")

    def region_on(self, pin):
        for r, s in self.setups.items():
            if s["pin"] == pin:
                return r
        return None

    # The region whose pin shares a signal with `pin` (but isn't `pin`), or None.
    def sharing(self, pin, ignore_region=None):
        for r, s in self.setups.items():
            other = s["pin"]
            if (r != ignore_region and other is not None and other != pin
                    and pwm_output(other) == pwm_output(pin)):
                return r
        return None

    def shared_text(self, pin, region):
        other = self.setups.get(region, {}).get("pin")
        return ("GP%d and GP%s (servo %d, %s) share ONE signal inside the Pico,\n"
                "so they would always move together. Plug this servo into a free pin\n"
                "that doesn't share (pins 16 apart share, like GP2 and GP18)."
                % (pin, other if other is not None else "?", region, REGIONS[region - 1][0]))

    # ----- the steps -----
    # Pick a pin. A pin that already belongs to a region goes straight to
    # calibrating it (the Pico keeps the pins in wiring.json, apart from the
    # calibrations). A new pin wiggles its servo, then you say which region
    # it is. "Reassign a pin" makes a pin that belongs to a region ask again.
    def show_pick(self, changing=False):
        self.cancel()
        self.pulse(0)
        self.region = None
        self.pin = None
        self.step = "pick"
        self.title.config(text="Calibrate")
        if changing:
            text = ("Reassign: tap a pin. Its servo wiggles, then you say which region\n"
                    "it is and which type (normal or special) again.")
        else:
            text = ("Which pin? Servo power ON, hand on the switch. A new pin wiggles its\n"
                    "servo, then you say which region it is. A known pin starts calibrating.")
            if any(s["state"] == "redo" for s in self.setups.values()):
                text += "\nYellow = needs setting up again."
            lost = sorted(r for r, s in self.setups.items() if s["pin"] is None)
            if lost:
                text += ("\nNo pin yet for servo %s: tap the pin it's plugged into."
                         % " or ".join(str(r) for r in lost))
        self.say(text, "%d of 11 done" % self.done_count())
        buttons = []
        for pin in USABLE_PINS:
            r = self.region_on(pin)
            share = self.sharing(pin)
            if r is not None:
                s = self.setups[r]
                label = "GP%d\n%d %s%s" % (pin, r, REGIONS[r - 1][0] if 1 <= r <= 11 else "?",
                                           " ★" if s["kind"] == "P" else "")
                if changing:
                    color, action = ACCENT, (lambda p=pin: self.try_pin(p))
                else:
                    color = {"ok": GOOD, "redo": REDO}.get(s["state"])
                    action = lambda r=r: self.choose(r)
            elif share is not None:
                label = "GP%d\nshares GP%s" % (pin, self.setups[share]["pin"])
                color, action = None, (lambda p=pin: self.try_pin(p))
            else:
                label, color, action = "GP%d\n–" % pin, None, (lambda p=pin: self.try_pin(p))
            buttons.append((label, action, color))
        if changing:
            buttons.append(("Cancel", self.show_pick, None))
        else:
            buttons.append(("Reassign\npin or type", lambda: self.show_pick(changing=True), None))
            buttons.append(("Remove all\ncalibrations", lambda: self.ask_twice("clear"), DANGER))
            buttons.append(("Reset all\npins & types", lambda: self.ask_twice("wire"), DANGER))
        columns = 6
        made = self.set_buttons(buttons, columns=columns)
        for c in range(columns):
            self.buttons.columnconfigure(c, uniform="pin", weight=1)
        for b in made:
            b.config(font=("DejaVu Sans", 13, "bold"), padx=6, pady=6)
            b.grid_configure(padx=4, pady=4)
        if not changing:
            self.danger_buttons = {"clear": made[-2], "wire": made[-1]}

    # Two taps, so one stray touch can't wipe every setup.
    def ask_twice(self, which):
        self.show_pick()             # only one button may be waiting for its 2nd tap
        button = self.danger_buttons[which]
        action = self.do_clear if which == "clear" else self.do_clear_wiring
        asked = time.monotonic()

        def confirm():
            if time.monotonic() - asked >= TAP_GUARD_S:      # not a bounce of the 1st tap
                action()
        button.config(text="Tap again to\nERASE all", command=confirm, bg="#ff5555")
        self.auto_job = self.root.after(4000, self.show_pick)    # changed your mind

    def do_clear_wiring(self):
        self.cancel()
        self.step = "clearing_wire"
        self.say("Forgetting every pin and type...")
        self.set_buttons([])
        self.link.command("CLEARWIRE")
        self.wait_for_answer("clearing_wire", "The Pico didn't answer, nothing was reset.\n\n"
                                              "It needs the new main.py. Tap Back.")

    # Calibrations are kept: a servo given its pin again (same type) is set up again.
    def show_wire_cleared(self):
        self.setups = {r: dict(s, pin=None, state="redo") for r, s in self.setups.items()
                       if s["state"] != "new"}
        self.show_pick()
        self.say("Every pin and type was reset. Tap each pin to say which region it is.\n"
                 "(Calibrations are kept: same type again = no need to recalibrate.)",
                 "%d of 11 done" % self.done_count())

    def do_clear(self):
        self.cancel()
        self.step = "clearing"
        self.say("Erasing every calibration...")
        self.set_buttons([])
        self.link.command("CLEARCAL")
        self.wait_for_answer("clearing", "The Pico didn't answer, nothing was erased.\n\n"
                                         "It needs the new main.py. Tap Back.")

    # The pins are kept: only the calibrations are gone.
    def show_cleared(self):
        self.setups = {r: dict(s, state="new") for r, s in self.setups.items()
                       if s["pin"] is not None}
        self.show_pick()
        self.say("All calibrations removed (the pins are kept).\n"
                 "Every servo needs setting up again.", "0 of 11 done")

    # A pin that belongs to a region was tapped: straight to calibrating.
    def choose(self, region):
        s = self.setups[region]
        self.region = region
        self.pin = s["pin"]
        self.kind = s["kind"]
        self.title.config(text="Servo %d: %s (GP%d%s)" % (region, REGIONS[region - 1][0],
                                                         self.pin, " ★" if self.kind == "P" else ""))
        self.start_kind()

    # A new pin (or one being reassigned): wiggle it, then ask which region.
    def try_pin(self, pin):
        self.cancel()
        self.pulse(0)
        self.region = None
        self.pin = pin
        self.recounting = False
        self.title.config(text="GP%d" % pin)
        self.wiggle()

    # A little each way (equal time, so it ends about where it started).
    def wiggle(self):
        self.step = "wiggle"
        self.say("Watch the map: the servo on GP%d wiggles..." % self.pin)
        self.set_buttons([])
        self.pulse(self.stop_us + WIGGLE_US)

        def back():
            self.pulse(self.stop_us - WIGGLE_US)
            self.auto_job = self.root.after(int(WIGGLE_S * 1000), done)

        def done():
            self.auto_job = None
            self.pulse(0)
            self.show_which_region()
        # auto_job, so STOP (or Back) also cancels the rest of the wiggle
        self.auto_job = self.root.after(int(WIGGLE_S * 1000), back)

    def show_which_region(self):
        self.step = "which_region"
        self.say("Which region is the servo on GP%d? (It just wiggled.)\n"
                 "Nothing moved? Check its wire, or pick another pin." % self.pin)
        buttons = []
        for i, (name, _) in enumerate(REGIONS, 1):
            s = self.setups.get(i)
            note = ""
            if s is not None and s["pin"] == self.pin:
                note = "\n(this pin)"
            elif s is not None and s["pin"] is not None:
                note = "\n(now GP%d)" % s["pin"]
            buttons.append(("%d %s%s" % (i, name, note), lambda i=i: self.choose_region(i),
                            GOOD if s is not None and s["pin"] == self.pin else None))
        buttons.append(("Wiggle again", self.wiggle, ACCENT))
        buttons.append(("Nothing moved", self.show_pick, None))
        made = self.set_buttons(buttons, columns=5)
        for b in made:
            b.config(font=("DejaVu Sans", 14, "bold"), padx=8, pady=12, width=16)

    def choose_region(self, region):
        # A pin that shares its signal with ANOTHER region's pin can't work.
        # (Sharing with this region's old pin is fine: that one is replaced.)
        share = self.sharing(self.pin, ignore_region=region)
        if share is not None:
            self.step = "shared"
            self.say(self.shared_text(self.pin, share))
            self.set_buttons([("Pick another pin", self.show_pick, ACCENT)], big=True)
            return
        self.region = region
        self.title.config(text="Servo %d: %s (GP%d)" % (region, REGIONS[region - 1][0], self.pin))
        self.ask_kind()

    # Asked once, with the pin (it's kept in wiring.json too).
    def ask_kind(self):
        self.step = "which_kind"
        self.say("What kind of servo is servo %d?\n"
                 "Normal ones just spin. Special ones (the better kind) know where they\n"
                 "are: each signal is an exact spot, even many turns away." % self.region)
        self.set_buttons([("Normal\nspins round", lambda: self.save_wire("C"), None),
                          ("Special ★\ngoes to a position", lambda: self.save_wire("P"), None)])

    def save_wire(self, kind):
        self.kind = kind
        self.step = "wiring"
        self.say("Saving: servo %d is on GP%d..." % (self.region, self.pin))
        self.set_buttons([])
        self.link.command("WIRE %d %d %s" % (self.region, self.pin, kind))
        self.wait_for_answer("wiring", "The Pico didn't answer, so the pin wasn't saved.\n\n"
                                       "Tap Back, then open Calibrate again.")

    # The Pico saved the pin: remember it here too, then calibrate.
    def wired(self):
        old = self.setups.get(self.region)
        for r, s in self.setups.items():
            if r != self.region and s["pin"] == self.pin:
                s["pin"] = None              # the Pico took this pin off that servo
        # Same servo on a new pin: its calibration still holds. Another kind: redo.
        if old is None or old["state"] == "new":
            state = "new"
        elif old["kind"] != self.kind:
            state = "redo"
        else:
            state = old["state"]
        self.setups[self.region] = {"pin": self.pin, "kind": self.kind, "state": state}
        self.title.config(text="Servo %d: %s (GP%d%s)" % (self.region, REGIONS[self.region - 1][0],
                                                         self.pin, " ★" if self.kind == "P" else ""))
        self.start_kind()

    # Saved as the wrong type: save the other type (same pin) and start over.
    def switch_kind(self):
        self.cancel()
        self.pulse(0)
        self.save_wire("P" if self.kind == "C" else "C")

    def start_kind(self):
        self.cancel()
        self.pulse(0)
        self.reverse = False
        self.recounting = False
        self.show_bump()             # special servos too: they pretend to spin

    # Step 1: a short bump UP, to check which way is up before any long run
    def show_bump(self, switched=False):
        self.cancel()
        self.step = "bump"
        self.pulse(0)
        if switched:
            text = ("Switched direction.\n"
                    "Tap Bump again to check that it goes UP now.")
        else:
            text = ("Step 1 of 6: Put the piece near the MIDDLE.\n"
                    "Tap Bump: it moves for a moment. Watch which way it goes.")
        self.say(text)
        if self.kind == "P":
            wrong = "Wrong type? It's a NORMAL servo (just spins)"
        else:
            wrong = "Wrong type? It's a SPECIAL servo ★ (knows where it is)"
        made = self.set_buttons([("Bump", self.bump, ACCENT),
                                 (wrong, self.switch_kind, None)], columns=1, big=True)
        made[1].config(font=("DejaVu Sans", 14, "bold"), padx=20, pady=10, wraplength=700)

    def bump(self):
        self.step = "bumping"
        self.say("Bump...")
        self.set_buttons([])
        self.pulse(self.up_us())
        # auto_job, so STOP (or Back) also cancels the end of the bump
        self.auto_job = self.root.after(int(BUMP_S * 1000), self.after_bump)

    def after_bump(self):
        self.auto_job = None
        self.brake()
        self.step = "bump_check"
        self.say("Did it go UP?")
        self.set_buttons([("Yes, UP ✓", self.show_up, GOOD),
                          ("No, DOWN ↺", self.bump_wrong_way, None),
                          ("Bump again", self.bump, None)])

    def bump_wrong_way(self):
        self.reverse = not self.reverse
        self.show_bump(switched=True)

    # Step 2: spin up to the top (the gears slip free there, so it's safe).
    # Not timed: it only gets the piece to a known place. Every "Start
    # again" comes back here, and the timed rounds start over.
    def show_up(self):
        self.step = "up"
        self.pulse(0)
        self.downs = []
        self.ups = []
        self.say("Step 2 of 6: Tap Start. The piece spins UP to the top.\n"
                 "Tap 'At the top' when it gets there.")
        self.set_buttons([("Start ▲", self.start_up, ACCENT)], big=True)

    def start_up(self):
        self.pulse(self.up_us())
        self.say("Going UP... Tap 'At the top' when it gets there.\n"
                 "Going DOWN instead? Tap 'Wrong way'.")
        self.set_buttons([("At the top ✓", self.at_top, GOOD),
                          ("Wrong way ↺", self.wrong_way, None)], big=True)
        self.start_run()

    def wrong_way(self):
        if self.bounced():
            return
        self.reverse = not self.reverse
        self.pulse(self.up_us())
        self.say("Switched direction. It should be going UP now.\n"
                 "Tap 'At the top' when it gets there.")
        self.start_run()

    def at_top(self):
        if self.bounced():
            return
        self.cancel()
        self.brake()
        self.show_down()

    # Steps 3-6: two rounds of (down until told to stop, up until told to
    # stop), all timed. The rounds are averaged, so one late tap counts half.
    def show_down(self):
        self.step = "down"
        self.say("Step %d of 6 (round %d of 2): Tap Start. The piece goes DOWN.\n"
                 "Tap 'At the bottom' when it reaches the bottom.\n"
                 "Nothing else stops it, so keep a hand on the power switch!"
                 % (3 + 2 * len(self.downs), len(self.downs) + 1))
        self.run_button = self.set_buttons([("Start ▼", self.start_down, ACCENT)], big=True)[0]

    def start_down(self):
        self.pulse(self.down_us())
        self.run_button.config(text="At the bottom ■", command=self.at_bottom, bg=DANGER)
        self.start_run()

    def at_bottom(self):
        if self.bounced():
            return
        seconds = self.elapsed()
        self.cancel()
        self.brake()
        if seconds < 1:
            self.too_fast(seconds)
            return
        self.down_s = seconds            # the timed trip up's time limit uses this
        self.downs.append(seconds)
        self.show_back_up()

    def show_back_up(self):
        self.step = "back_up"
        self.say("Trip down took %.1f s.\n"
                 "Step %d of 6 (round %d of 2): Tap Start. The piece goes back UP "
                 "from the bottom.\nTap 'At the top' the moment it gets there."
                 % (self.downs[-1], 4 + 2 * len(self.ups), len(self.downs)))
        self.run_button = self.set_buttons([("Start ▲", self.start_back_up, ACCENT)],
                                           big=True)[0]

    def start_back_up(self):
        self.pulse(self.up_us())
        self.run_button.config(text="At the top ✓", command=self.at_top_again, bg=GOOD)
        self.start_run(limit=self.down_s * UP_TIMEOUT, on_timeout=self.missed_top)

    def at_top_again(self):
        if self.bounced():
            return
        seconds = self.elapsed()
        self.cancel()
        self.brake()
        if seconds < 1:
            # Saving this would make the Pico think pieces fly up, and later
            # drive them past the bottom.
            self.too_fast(seconds)
            return
        self.ups.append(seconds)
        if len(self.ups) < 2:
            self.show_down()             # round 2: it's at the top again, ready
        else:
            self.finish()

    def too_fast(self, seconds):
        self.step = "too_fast"
        self.say("That was under 1 second, too fast to time properly.\n"
                 "Let's start again from the top.", "%.2f s" % seconds)
        self.set_buttons([("Start again", self.show_up, ACCENT)], big=True)

    def missed_top(self):
        self.auto_job = None
        self.cancel()
        self.brake()
        self.step = "missed"
        self.say("Nobody tapped 'At the top', so it stopped.\n"
                 "Nothing was saved. Let's start again from the top.")
        self.set_buttons([("Start again", self.show_up, ACCENT)], big=True)

    # Both rounds done: average them. If they disagree a lot, one tap was
    # probably off, so offer to do it again.
    def finish(self):
        self.down_s = sum(self.downs) / len(self.downs)
        self.up_s = sum(self.ups) / len(self.ups)
        runs = ("Round 1: down %.2f s, up %.2f s\nRound 2: down %.2f s, up %.2f s"
                % (self.downs[0], self.ups[0], self.downs[1], self.ups[1]))

        def spread(a, b):
            return abs(a - b) / ((a + b) / 2)
        if max(spread(*self.downs), spread(*self.ups)) > SPREAD_WARN:
            self.step = "far_apart"
            self.say(runs + "\n\nThe two rounds are more than %d%% apart, so one tap was "
                     "probably early or late.\nDo it again, or save the average anyway?"
                     % round(SPREAD_WARN * 100),
                     "average: down %.2f s   up %.2f s" % (self.down_s, self.up_s))
            self.set_buttons([("Do it again", self.show_up, ACCENT),
                              ("Save average", self.save, None)])
        else:
            self.save()

    def save(self):
        self.step = "saving"
        self.say("Saving the average of both rounds...",
                 "down %.2f s   up %.2f s" % (self.down_s, self.up_s))
        self.link.command("SAVE %d %s %d %.3f %.3f" % (self.region, self.kind,
                                                       1 if self.reverse else 0,
                                                       self.up_s, self.down_s))
        self.wait_for_answer("saving", "The Pico didn't answer, so this servo may not be saved.\n\n"
                                       "Tap Back, then open Calibrate again to check.")

    def show_saved(self):
        self.step = "saved"
        self.setups[self.region] = {"pin": self.pin, "kind": self.kind, "state": "ok"}
        saved = ("Saved the average of both rounds: down %.2f s, up %.2f s."
                 % (self.down_s, self.up_s))
        self.say("Servo %d (GP%d) is set up ✓  1 = bottom, 100 = top.\n%s\n\n"
                 "When you tap Done, every set-up servo goes up to the top (its home)."
                 % (self.region, self.pin, saved), "%d of 11 done" % self.done_count())
        self.set_buttons([("Set up another", self.show_pick, None),
                          ("Done", self.close, GOOD)])


# ------------------------------------------------------------
#  Settings screen: speed, speed-up / slow-down time and more
# ------------------------------------------------------------
# Taps only change the numbers on screen. Nothing reaches the Pico until
# you tap Save: then only the settings that really changed are sent, and
# the Pico saves them. Changing the speed re-homes once, at that moment.
# (So turning the speed down and back up to where it was does nothing.)
class SettingsScreen:
    def __init__(self, panel):
        self.panel = panel
        self.link = panel.link
        self.root = panel.root
        self.values = {}             # what the Pico says it's using (saved)
        self.edits = None            # what's on screen while it's open
        self.is_open = False
        self.value_labels = {}

        self.frame = tk.Frame(self.root, bg=BG)
        header = tk.Frame(self.frame, bg=PANEL)
        header.pack(side="top", fill="x", padx=8, pady=(8, 4))
        tk.Label(header, text="Settings", font=("DejaVu Sans", 24, "bold"),
                 bg=PANEL, fg=ACCENT).pack(side="left", padx=14, pady=10)
        tk.Button(header, text="Save", command=self.save, font=("DejaVu Sans", 15, "bold"),
                  bd=0, padx=24, pady=14, bg=GOOD, fg=TEXT, activebackground=ACCENT,
                  activeforeground=BG).pack(side="right", padx=(4, 10))
        tk.Button(header, text="Cancel", command=self.cancel, **BUTTON).pack(side="right", padx=4)
        tk.Button(header, text="Defaults", command=self.defaults,
                  **BUTTON).pack(side="right", padx=4)

        self.note = tk.Label(self.frame, text="", font=("DejaVu Sans", 13), bg=BG, fg=DIM,
                             wraplength=1200, justify="left")
        self.note.pack(side="top", fill="x", padx=18, pady=(2, 0))

        rows = tk.Frame(self.frame, bg=BG)
        rows.pack(side="top", fill="both", expand=True, padx=8)
        rows.columnconfigure(1, weight=1)
        small = dict(BUTTON, pady=8)
        for n, (key, name, explain, *_rest) in enumerate(SETTINGS):
            rows.rowconfigure(n, weight=1)
            tk.Label(rows, text=name, font=("DejaVu Sans", 16, "bold"), bg=BG, fg=TEXT,
                     anchor="w", width=15).grid(row=n, column=0, sticky="w", padx=(10, 6))
            tk.Label(rows, text=explain, font=("DejaVu Sans", 11), bg=BG, fg=DIM,
                     anchor="w", justify="left", wraplength=580).grid(row=n, column=1, sticky="w")
            hold = dict(repeatdelay=450, repeatinterval=110)     # hold a button to keep going
            tk.Button(rows, text="−", command=lambda k=key: self.change(k, -1), width=3,
                      **hold, **small).grid(row=n, column=2, padx=6, pady=2)
            value = tk.Label(rows, text="–", width=7, font=("DejaVu Sans", 19, "bold"),
                             bg=BG, fg=ACCENT)
            value.grid(row=n, column=3)
            tk.Button(rows, text="+", command=lambda k=key: self.change(k, +1), width=3,
                      **hold, **small).grid(row=n, column=4, padx=(6, 10), pady=2)
            self.value_labels[key] = value

    @staticmethod
    def spec(key):
        for row in SETTINGS:
            if row[0] == key:
                return row
        return None

    def open(self):
        self.is_open = True
        self.edits = None
        self.note.config(text="Talking to the Pico...", fg=DIM)
        self.link.command("SETTINGS?")
        self.root.after(ANSWER_MS, self.check_answer)

    def check_answer(self):
        if self.is_open and self.edits is None:
            self.note.config(text="The Pico didn't answer. It needs the new main.py "
                                  "(or isn't plugged in). Tap Cancel.", fg=DANGER)

    # The settings that differ from what the Pico is using.
    def changed(self):
        if self.edits is None:
            return {}
        return {k: v for k, v in self.edits.items() if self.values.get(k) != v}

    def save(self):
        changes = self.changed()
        # Speed last, so the re-home it causes already uses the other new settings.
        for key in sorted(changes, key=lambda k: k == "run_us"):
            self.link.command("SET %s %s" % (key, changes[key]))
        self.values.update(changes)
        self.is_open = False
        if "run_us" in changes:
            self.panel.status.config(text="Settings saved. Speed changed: re-homing. Servos set up "
                                          "at another speed need calibrating again (yellow).")
        elif changes:
            self.panel.status.config(text="Settings saved.")
        else:
            self.panel.status.config(text="No settings changed.")
        self.panel.show_main()

    def cancel(self):
        self.is_open = False
        self.edits = None
        self.panel.status.config(text="Settings not changed.")
        self.panel.show_main()

    def change(self, key, direction):
        if self.edits is None:
            return                   # don't know the Pico's values yet
        _key, _name, _explain, step, lo, hi, _default, _show = self.spec(key)
        v = self.edits[key] + direction * step
        v = round(max(lo, min(hi, v)) / step) * step      # land exactly on a step
        v = int(round(v)) if isinstance(step, int) else round(v, 3)
        self.edits[key] = v
        # The gentlest speed can't be above full speed (the Pico enforces this too).
        if self.edits["start_us"] > self.edits["run_us"]:
            self.edits["start_us"] = self.edits["run_us"]
        self.show_values()

    def defaults(self):
        if self.edits is None:
            return
        for key, _name, _explain, _step, _lo, _hi, default, _show in SETTINGS:
            self.edits[key] = default
        self.show_values()

    # SETTINGS run_us=400 start_us=150 ...
    def handle(self, words):
        for w in words[1:]:
            key, _, value = w.partition("=")
            row = self.spec(key)
            if row is None:
                continue
            try:
                v = float(value)
            except ValueError:
                continue
            self.values[key] = int(round(v)) if isinstance(row[3], int) else round(v, 3)
        if self.is_open and self.edits is None and all(r[0] in self.values for r in SETTINGS):
            self.edits = dict(self.values)
            self.show_values()

    def show_values(self):
        if self.edits is None:
            return
        changes = self.changed()
        for key, *_rest, show in SETTINGS:
            self.value_labels[key].config(text=show(self.edits[key]),
                                          fg=TEXT if key in changes else ACCENT)
        if "run_us" in changes:
            self.note.config(text="Speed changed: when you Save, the pieces re-home, and servos "
                                  "set up at another speed stop until you calibrate them again.",
                             fg=REDO)
        elif changes:
            self.note.config(text="White numbers are changed. Nothing is used until you tap Save.",
                             fg=DIM)
        else:
            self.note.config(text="Nothing is used until you tap Save. Hold − or + to keep going.",
                             fg=DIM)


# ------------------------------------------------------------
#  The main screen
# ------------------------------------------------------------
class Panel:
    def __init__(self, root, years, rows, forecast, link):
        self.root = root
        self.years = years
        self.forecast = forecast
        self.steps = [y for y in years if (y - years[0]) % YEAR_STEP == 0]   # 1850, 1860...
        self.rows = [[to_slider(p) for p in row] for row in rows]   # 1-100
        self.link = link
        self.positions = list(self.rows[0])
        self.year_index = 0
        self.knob_on = True
        self.knob_rest = None        # knob reading we last acted on
        self.connected = False
        self.stopped = False         # ALL OFF pressed: knob is ignored until a finger moves something
        self.send_job = None         # pending "move the servos" timer
        self.touched = False         # positions have been sent at least once
        self.label_before_off = None # year label to put back after ALL OFF
        self.sliders = []
        self.value_labels = []

        root.title("Climate Map")
        root.configure(bg=BG)
        root.attributes("-fullscreen", True)
        root.bind("<Escape>", lambda e: self.quit())
        root.protocol("WM_DELETE_WINDOW", self.quit)

        self.build_status()
        self.build_top()
        self.build_regions()
        self.cal = CalibrateScreen(self)
        self.settings = SettingsScreen(self)
        self.show_year(0, send=False)
        self.year_label.config(text="Ready", fg=DIM)
        self.kind_label.config(text="")
        self.root.after(50, self.poll_link)

    # ----- top bar: year slider + buttons -----
    def build_top(self):
        top = self.top = tk.Frame(self.root, bg=PANEL)
        top.pack(side="top", fill="x", padx=8, pady=(8, 4))

        self.year_label = tk.Label(top, text="", width=7, font=("DejaVu Sans", 28, "bold"),
                                   bg=PANEL, fg=ACCENT)
        self.year_label.pack(side="left", padx=(12, 4))
        # MEASURED or FORECAST, so nobody mistakes a prediction for a record
        self.kind_label = tk.Label(top, text="", width=12, justify="left", anchor="w",
                                   font=("DejaVu Sans", 11, "bold"), bg=PANEL, fg=DIM)
        self.kind_label.pack(side="left", padx=(0, 4))

        self.year_var = tk.IntVar(value=self.years[0])
        self.year_slider = tk.Scale(
            top, from_=self.steps[0], to=self.steps[-1], resolution=YEAR_STEP,
            orient="horizontal",
            variable=self.year_var, command=self.on_year_slider, showvalue=0,
            width=56, sliderlength=70, bd=0, highlightthickness=0,
            bg=PANEL, fg=TEXT, troughcolor=TROUGH, activebackground=ACCENT)
        self.year_slider.pack(side="left", fill="x", expand=True, padx=8, pady=10)

        tk.Button(top, text="Quit", command=self.quit, **TOP_BUTTON).pack(side="right", padx=(4, 10))
        tk.Button(top, text="ALL OFF", command=self.on_all_off,
                  font=("DejaVu Sans", 15, "bold"), bd=0, padx=10, pady=14,
                  bg=DANGER, fg="white", activebackground="#ff5555",
                  activeforeground="white").pack(side="right", padx=4)
        tk.Button(top, text="Calibrate", command=self.show_calibrate, **TOP_BUTTON).pack(side="right", padx=4)
        tk.Button(top, text="Settings", command=self.show_settings, **TOP_BUTTON).pack(side="right", padx=4)
        tk.Button(top, text="Home", command=self.on_home, **TOP_BUTTON).pack(side="right", padx=4)
        self.knob_button = tk.Button(top, text="Knob: ON", command=self.toggle_knob, **TOP_BUTTON)
        self.knob_button.pack(side="right", padx=4)

    # ----- one tall slider per region, 1 (bottom) to 100 (top) -----
    def build_regions(self):
        grid = self.grid = tk.Frame(self.root, bg=BG)
        grid.pack(side="top", fill="both", expand=True, padx=8, pady=4)
        for i, (name, states) in enumerate(REGIONS):
            grid.columnconfigure(i, weight=1, uniform="r")
            grid.rowconfigure(2, weight=1)
            tk.Label(grid, text=name, font=("DejaVu Sans", 11, "bold"),
                     bg=BG, fg=TEXT).grid(row=0, column=i, pady=(2, 0))
            value = tk.Label(grid, text="", font=("DejaVu Sans", 13, "bold"), bg=BG, fg=ACCENT)
            value.grid(row=1, column=i)
            s = tk.Scale(grid, from_=100, to=1, resolution=1, orient="vertical",
                         showvalue=0, width=58, sliderlength=60, bd=0, highlightthickness=0,
                         bg=BG, troughcolor=TROUGH, activebackground=ACCENT,
                         command=lambda v, i=i: self.on_region_slider(i, v))
            s.grid(row=2, column=i, sticky="ns", pady=4)
            tk.Label(grid, text=states, wraplength=95,
                     font=("DejaVu Sans", 9), bg=BG, fg=DIM).grid(row=3, column=i, pady=(0, 2))
            self.sliders.append(s)
            self.value_labels.append(value)

    def build_status(self):
        self.status = tk.Label(self.root, text="Starting...", anchor="w",
                               font=("DejaVu Sans", 11), bg=BG, fg=DIM)
        self.status.pack(side="bottom", fill="x", padx=16, pady=(0, 6))

    # ----- switching screens -----
    def show_calibrate(self):
        if not self.connected:
            self.status.config(text="Can't calibrate: the Pico isn't connected.")
            return
        self.link.calibrating = True
        self.top.pack_forget()
        self.grid.pack_forget()
        self.cal.frame.pack(side="top", fill="both", expand=True)
        self.cal.open()

    def show_settings(self):
        self.top.pack_forget()
        self.grid.pack_forget()
        self.settings.frame.pack(side="top", fill="both", expand=True)
        self.settings.open()

    def show_main(self):
        self.link.calibrating = False
        self.cal.frame.pack_forget()
        self.settings.frame.pack_forget()
        self.top.pack(side="top", fill="x", padx=8, pady=(8, 4))
        self.grid.pack(side="top", fill="both", expand=True, padx=8, pady=4)

    # ----- what happens when things move -----
    # Servos only move once things have stayed put for SETTLE_MS, so dragging
    # a slider doesn't make them chase every value on the way.
    def send(self):
        if self.send_job is not None:
            self.root.after_cancel(self.send_job)
        self.send_job = self.root.after(SETTLE_MS, self.send_now)

    def send_now(self):
        self.send_job = None
        self.touched = True
        self.link.send_positions([to_pico(v) for v in self.positions])

    # Quitting on the Calibrate screen: stop the servo and take the Pico out
    # of calibrate mode first, or it stays there and ignores the next panel.
    def quit(self):
        if self.cal.step is not None:
            self.cal.close()
            self.root.after(400, self.root.destroy)     # let the commands go out
        else:
            self.root.destroy()

    def show_year(self, index, send=True):
        self.year_index = index
        self.positions = list(self.rows[index])
        self.year_label.config(text=str(self.years[index]), fg=ACCENT)
        if self.forecast[index]:
            self.kind_label.config(text="FORECAST\ntoday's path", fg=FORECAST)
        else:
            self.kind_label.config(text="MEASURED", fg=DIM)
        if self.year_var.get() != self.years[index]:
            self.year_var.set(self.years[index])
        for i, s in enumerate(self.sliders):
            s.set(self.positions[i])
            self.update_value(i)
        if send:
            self.send()

    def on_year_slider(self, value):
        # Nearest 10-year step (never crashes if the data starts on an odd year)
        year = min(self.steps, key=lambda y: abs(y - float(value)))
        index = self.years.index(year)
        if index != self.year_index or self.year_label.cget("fg") != ACCENT:
            self.stopped = False
            self.show_year(index)

    def on_region_slider(self, i, value):
        value = int(float(value))
        if value == self.positions[i]:
            return                   # we moved it ourselves, not a finger
        self.stopped = False
        self.positions[i] = value
        self.update_value(i)
        self.year_label.config(text="Manual", fg=TEXT)
        self.kind_label.config(text="")
        self.send()

    def update_value(self, i):
        v = self.positions[i]
        self.value_labels[i].config(text="%d  %+.1f°F" % (v, to_degrees(v)))

    def on_knob(self, knob):
        if self.knob_rest is None:
            self.knob_rest = knob    # first reading: remember it, don't jump
            return
        if not self.knob_on or self.stopped or self.cal.step is not None:
            # Keep up with it while it's ignored, so switching back on
            # doesn't make the map jump to wherever the knob drifted.
            self.knob_rest = knob
            return
        if abs(knob - self.knob_rest) <= KNOB_TOUCHED:
            return
        self.knob_rest = knob
        part = (knob - KNOB_LOW) / (KNOB_HIGH - KNOB_LOW)
        year = self.steps[round(max(0.0, min(1.0, part)) * (len(self.steps) - 1))]
        index = self.years.index(year)
        if index != self.year_index:
            self.show_year(index)

    def toggle_knob(self):
        self.knob_on = not self.knob_on
        self.knob_button.config(text="Knob: ON" if self.knob_on else "Knob: OFF")

    def on_home(self):
        was_stopped, self.stopped = self.stopped, False
        self.link.home()
        if was_stopped and self.touched:
            # ALL OFF forgot the positions. Send them again so after homing the
            # pieces go back to what the sliders show (not stay at the top).
            self.send_now()
            if self.label_before_off is not None:
                self.year_label.config(text=self.label_before_off[0], fg=self.label_before_off[1])
        self.status.config(text="Homing... (the pieces go up to the top, then to where the "
                                "sliders say)")

    def on_all_off(self):
        if self.send_job is not None:
            self.root.after_cancel(self.send_job)
            self.send_job = None
        if not self.stopped:
            self.label_before_off = (self.year_label.cget("text"), self.year_label.cget("fg"))
        self.stopped = True
        self.link.all_off()
        self.year_label.config(text="ALL OFF", fg=DANGER)
        self.status.config(text="All servos OFF. Move a slider or tap Home to start again.")

    def poll_link(self):
        try:
            while True:
                try:
                    kind, value = self.link.events.get_nowait()
                except queue.Empty:
                    break
                try:
                    self.handle_event(kind, value)
                except Exception as problem:
                    # One odd message must not stop the panel listening for good.
                    self.status.config(text="Panel error on %r: %s" % (value, problem))
        finally:
            self.root.after(50, self.poll_link)

    def handle_event(self, kind, value):
        if kind == "knob":
            self.on_knob(value)
        elif kind == "status":
            self.connected = value.startswith("Connected")
            self.status.config(text=value)
        elif kind == "pico":
            words = value.split()
            if not words:
                return
            if words[0] == "SETTINGS":
                self.settings.handle(words)
                return                   # too long for the status bar
            if self.cal.step is not None and words[0] in ("CAL", "SAVED", "SAVEFAIL", "CLEARED",
                                                          "WIRED", "WIREFAIL", "WIRECLEARED",
                                                          "PAUSE", "GO"):
                self.cal.handle(words)
            if words[0] in ("PAUSE", "GO"):
                return                   # (not worth showing)
            self.status.config(text="Pico: " + value)


def main():
    lock = take_lock()
    if lock is None:
        print("The map panel (or run_map.py) is already running. Only one may talk "
              "to the Pico.", file=sys.stderr)
        sys.exit(1)
    years, rows, forecast = load_positions()
    link = PicoLink()
    link.start()
    root = tk.Tk()
    Panel(root, years, rows, forecast, link)
    root.mainloop()


if __name__ == "__main__":
    main()
