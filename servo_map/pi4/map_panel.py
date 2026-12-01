# ============================================================
#  PI 4 TOUCHSCREEN PANEL: a slider for every region + a year slider
# ============================================================
# Run:   python3 map_panel.py          (use this INSTEAD of run_map.py,
#                                        only one can talk to the Pico)
# Quit:  the Quit button, or Esc
#
#  - Every region slider goes from 1 (bottom) to 100 (top).
#  - Drag the YEAR slider (or turn the knob) and every region jumps to
#    that year's real climate data.
#  - Drag any REGION slider to set that one by hand.
#  - CALIBRATE sets up a servo: spin up to the top, down until you say
#    stop, then it goes back up by itself.
#  - Nothing is sent to the Pico until you touch something, so starting
#    the panel never moves the servos on its own.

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

BACK_UP_EXTRA = 1.3          # after setup, drive up 30% longer than the trip down

# Same scale as convert_climate.py, only used to show degrees on screen
BOTTOM_F = -1.5
TOP_F = 4.0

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

BUTTON = dict(font=("DejaVu Sans", 15, "bold"), bd=0, padx=14, pady=14,
              bg=TROUGH, fg=TEXT, activebackground=ACCENT, activeforeground=BG)


def load_positions():
    years, rows = [], []
    with open(DATA, newline="") as f:
        reader = csv.reader(f)
        next(reader)
        for row in reader:
            years.append(int(row[0]))
            rows.append([int(x) for x in row[1:]])
    return years, rows


# The Pico works in 0-1000. The screen shows 1-100.
def to_slider(pico):
    return round(1 + pico * 99 / 1000)


def to_pico(slider):
    return round((slider - 1) * 1000 / 99)


def to_degrees(slider):
    return BOTTOM_F + to_pico(slider) / 1000 * (TOP_F - BOTTOM_F)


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

    def send_positions(self, positions):
        with self.lock:
            self.positions = list(positions)
            self.dirty = True

    def command(self, text):
        self.commands.put(text)

    def home(self):
        self.command("HOME")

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
                with serial.Serial(port, 115200, timeout=0.02) as link:
                    while not self.commands.empty():     # drop stale commands
                        self.commands.get_nowait()
                    self.events.put(("status", "Connected to Pico on " + port))
                    self.talk(link)
            except (serial.SerialException, OSError) as problem:
                self.events.put(("status", "Lost the Pico: %s" % problem))
                time.sleep(2)

    def talk(self, link):
        text = b""
        next_ping = 0
        next_kick = 0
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
            while b"\n" in text:
                line, text = text.split(b"\n", 1)
                words = line.decode("ascii", "ignore").split()
                if len(words) == 2 and words[0] == "KNOB" and words[1].isdigit():
                    self.events.put(("knob", int(words[1])))
                elif words and (words[0].startswith(">>>") or "NameError" in words[0]):
                    # The Pico is sitting at its >>> prompt instead of running
                    # main.py. Ctrl-C then Ctrl-D restarts main.py.
                    if now > next_kick:
                        link.write(b"\x03\x04")
                        next_kick = now + 5
                        self.events.put(("status", "Connected - the Pico was at its prompt, "
                                                   "restarting its main.py..."))
                elif words:
                    self.events.put(("pico", " ".join(words)))


# ------------------------------------------------------------
#  Calibrate screen: up to the top, down until told to stop, back up
# ------------------------------------------------------------
class CalibrateScreen:
    def __init__(self, panel):
        self.panel = panel
        self.link = panel.link
        self.root = panel.root
        self.region = None
        self.reverse = False
        self.stop_us = 1500          # the Pico tells us its real values
        self.run_us = 100
        self.done = set()
        self.step = None
        self.started = None          # when the current run started
        self.auto_job = None         # timer for the automatic trip back up
        self.down_s = 0.0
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
    def pulse(self, us):
        if self.region is not None:
            self.link.command("CALPWM %d %d" % (self.region, us))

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
        columns = columns or max(1, len(buttons))
        made = []
        for n, (label, action, color) in enumerate(buttons):
            b = tk.Button(self.buttons, text=label, command=action,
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

    def tick(self):
        if self.started is not None:
            self.info.config(text="%.1f s" % (time.monotonic() - self.started))
            self.root.after(100, self.tick)

    # ----- opening / closing -----
    def open(self):
        self.region = None
        self.step = "waiting"
        self.title.config(text="Calibrate")
        self.say("Talking to the Pico...")
        self.set_buttons([])
        self.link.command("CAL ON")
        self.root.after(3000, self.check_answer)

    def check_answer(self):
        if self.step == "waiting":
            self.say("The Pico didn't answer.\n\nIt needs the new main.py with calibrate mode. "
                     "Tap Back.")

    def close(self):
        self.cancel()
        self.pulse(0)
        self.step = None
        self.link.command("CAL OFF")
        self.panel.show_main()

    def emergency_stop(self):
        self.cancel()
        self.pulse(0)
        if self.region is None:
            return
        self.step = "stopped"
        self.say("Stopped. Servo %d has no signal now." % self.region)
        self.set_buttons([("Start this servo again", lambda: self.choose(self.region), None),
                          ("Pick another servo", self.show_pick, None)])

    # ----- answers from the Pico -----
    def handle(self, words):
        if words[:2] == ["CAL", "ON"] and len(words) >= 4:
            self.run_us = int(words[2])
            self.stop_us = int(words[3])
            self.done = set(words[4:])
            if self.step == "waiting":
                self.show_pick()
        elif words[0] == "SAVED" and len(words) == 2 and self.step == "saving":
            self.show_saved()

    # ----- the steps -----
    def show_pick(self):
        self.cancel()
        self.pulse(0)
        self.region = None
        self.step = "pick"
        self.title.config(text="Calibrate")
        self.say("Which servo? Turn the servo power ON and keep a hand on the switch.",
                 "%d of 11 done" % len(self.done))
        buttons = []
        for i, (name, _) in enumerate(REGIONS, 1):
            ok = str(i) in self.done
            buttons.append(("%d %s%s" % (i, name, "  ✓" if ok else ""),
                            lambda i=i: self.choose(i), GOOD if ok else None))
        for b in self.set_buttons(buttons, columns=4):
            b.config(font=("DejaVu Sans", 15, "bold"), padx=10, pady=16, width=14)

    def choose(self, region):
        self.cancel()
        self.region = region
        self.reverse = False
        self.title.config(text="Servo %d: %s" % (region, REGIONS[region - 1][0]))
        self.show_up()

    # Step 1: spin up to the top (the gears slip free there, so it's safe)
    def show_up(self):
        self.step = "up"
        self.pulse(0)
        self.say("Step 1 of 2: Tap Start. The piece spins UP to the top.\n"
                 "Tap 'At the top' when it gets there.")
        self.set_buttons([("Start ▲", self.start_up, ACCENT)], big=True)

    def start_up(self):
        self.pulse(self.up_us())
        self.started = time.monotonic()
        self.say("Going UP... Tap 'At the top' when it gets there.\n"
                 "Going DOWN instead? Tap 'Wrong way'.")
        self.set_buttons([("At the top ✓", self.at_top, GOOD),
                          ("Wrong way ↺", self.wrong_way, None)], big=True)
        self.tick()

    def wrong_way(self):
        self.reverse = not self.reverse
        self.pulse(self.up_us())
        self.started = time.monotonic()
        self.say("Switched direction. It should be going UP now.\n"
                 "Tap 'At the top' when it gets there.")

    def at_top(self):
        self.cancel()
        self.pulse(0)
        self.show_down()

    # Step 2: spin down until told to stop. This trip is timed.
    def show_down(self):
        self.step = "down"
        self.say("Step 2 of 2: Tap Start. The piece goes DOWN.\n"
                 "Tap 'At the bottom' when it reaches the bottom.\n"
                 "Nothing else stops it, so keep a hand on the power switch!")
        self.run_button = self.set_buttons([("Start ▼", self.start_down, ACCENT)], big=True)[0]

    def start_down(self):
        self.pulse(self.down_us())
        self.started = time.monotonic()
        self.run_button.config(text="At the bottom ■", command=self.at_bottom, bg=DANGER)
        self.tick()

    def at_bottom(self):
        if self.started is None:
            return
        self.down_s = time.monotonic() - self.started
        self.cancel()
        self.pulse(0)
        if self.down_s < 1:
            self.step = "too_fast"
            self.say("That was under 1 second, too fast to time properly.\n"
                     "Let's start again from the top.", "%.2f s" % self.down_s)
            self.set_buttons([("Start again", self.show_up, ACCENT)], big=True)
        else:
            self.back_up()

    # Then it drives back up by itself, a bit longer than the trip down.
    def back_up(self):
        self.step = "back_up"
        self.say("Trip down took %.1f s. Going back UP to the top by itself..." % self.down_s)
        self.set_buttons([])
        self.pulse(self.up_us())
        self.started = time.monotonic()
        self.tick()
        self.auto_job = self.root.after(int(self.down_s * BACK_UP_EXTRA * 1000), self.save)

    def save(self):
        self.auto_job = None
        self.started = None
        self.pulse(0)
        self.step = "saving"
        self.say("Saving...")
        # Up and down are taken as the same speed.
        self.link.command("SAVE %d %d %.3f %.3f" % (self.region, 1 if self.reverse else 0,
                                                   self.down_s, self.down_s))

    def show_saved(self):
        self.step = "saved"
        self.done.add(str(self.region))
        self.say("Servo %d is set up ✓  1 = bottom, 100 = top.\n\n"
                 "When you tap Done, every set-up servo goes to the top, then to the middle."
                 % self.region, "%d of 11 done" % len(self.done))
        self.set_buttons([("Set up another", self.show_pick, None),
                          ("Done", self.close, GOOD)])


# ------------------------------------------------------------
#  The main screen
# ------------------------------------------------------------
class Panel:
    def __init__(self, root, years, rows, link):
        self.root = root
        self.years = years
        self.steps = [y for y in years if (y - years[0]) % YEAR_STEP == 0]   # 1930, 1940...
        self.rows = [[to_slider(p) for p in row] for row in rows]   # 1-100
        self.link = link
        self.positions = list(self.rows[0])
        self.year_index = 0
        self.knob_on = True
        self.knob_rest = None        # knob reading we last acted on
        self.connected = False
        self.send_job = None         # pending "move the servos" timer
        self.sliders = []
        self.value_labels = []

        root.title("Climate Map")
        root.configure(bg=BG)
        root.attributes("-fullscreen", True)
        root.bind("<Escape>", lambda e: root.destroy())

        self.build_status()
        self.build_top()
        self.build_regions()
        self.cal = CalibrateScreen(self)
        self.show_year(0, send=False)
        self.year_label.config(text="Touch a slider", fg=DIM)
        self.root.after(50, self.poll_link)

    # ----- top bar: year slider + buttons -----
    def build_top(self):
        top = self.top = tk.Frame(self.root, bg=PANEL)
        top.pack(side="top", fill="x", padx=8, pady=(8, 4))

        self.year_label = tk.Label(top, text="", width=12, font=("DejaVu Sans", 28, "bold"),
                                   bg=PANEL, fg=ACCENT)
        self.year_label.pack(side="left", padx=(12, 4))

        self.year_var = tk.IntVar(value=self.years[0])
        self.year_slider = tk.Scale(
            top, from_=self.steps[0], to=self.steps[-1], resolution=YEAR_STEP,
            orient="horizontal",
            variable=self.year_var, command=self.on_year_slider, showvalue=0,
            width=56, sliderlength=70, bd=0, highlightthickness=0,
            bg=PANEL, fg=TEXT, troughcolor=TROUGH, activebackground=ACCENT)
        self.year_slider.pack(side="left", fill="x", expand=True, padx=8, pady=10)

        tk.Button(top, text="Quit", command=self.root.destroy, **BUTTON).pack(side="right", padx=(4, 10))
        tk.Button(top, text="Calibrate", command=self.show_calibrate, **BUTTON).pack(side="right", padx=4)
        tk.Button(top, text="Home", command=self.on_home, **BUTTON).pack(side="right", padx=4)
        self.knob_button = tk.Button(top, text="Knob: ON", command=self.toggle_knob, **BUTTON)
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
        self.top.pack_forget()
        self.grid.pack_forget()
        self.cal.frame.pack(side="top", fill="both", expand=True)
        self.cal.open()

    def show_main(self):
        self.cal.frame.pack_forget()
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
        self.link.send_positions([to_pico(v) for v in self.positions])

    def show_year(self, index, send=True):
        self.year_index = index
        self.positions = list(self.rows[index])
        self.year_label.config(text=str(self.years[index]), fg=ACCENT)
        if self.year_var.get() != self.years[index]:
            self.year_var.set(self.years[index])
        for i, s in enumerate(self.sliders):
            s.set(self.positions[i])
            self.update_value(i)
        if send:
            self.send()

    def on_year_slider(self, value):
        index = self.years.index(int(float(value)))
        if index != self.year_index or self.year_label.cget("fg") != ACCENT:
            self.show_year(index)

    def on_region_slider(self, i, value):
        value = int(float(value))
        if value == self.positions[i]:
            return                   # we moved it ourselves, not a finger
        self.positions[i] = value
        self.update_value(i)
        self.year_label.config(text="Manual", fg=TEXT)
        self.send()

    def update_value(self, i):
        v = self.positions[i]
        self.value_labels[i].config(text="%d  %+.1f°F" % (v, to_degrees(v)))

    def on_knob(self, knob):
        if self.knob_rest is None:
            self.knob_rest = knob    # first reading: remember it, don't jump
            return
        if not self.knob_on or self.cal.step is not None or abs(knob - self.knob_rest) <= KNOB_TOUCHED:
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
        self.link.home()
        self.status.config(text="Homing... (the pieces go up to the top, then to the middle)")

    def poll_link(self):
        try:
            while True:
                kind, value = self.link.events.get_nowait()
                if kind == "knob":
                    self.on_knob(value)
                elif kind == "status":
                    self.connected = value.startswith("Connected")
                    self.status.config(text=value)
                elif kind == "pico":
                    words = value.split()
                    if self.cal.step is not None and words[0] in ("CAL", "SAVED"):
                        self.cal.handle(words)
                    self.status.config(text="Pico: " + value)
        except queue.Empty:
            pass
        self.root.after(50, self.poll_link)


def main():
    years, rows = load_positions()
    link = PicoLink()
    link.start()
    root = tk.Tk()
    Panel(root, years, rows, link)
    root.mainloop()


if __name__ == "__main__":
    main()
