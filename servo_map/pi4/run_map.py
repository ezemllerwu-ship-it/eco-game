# ============================================================
#  PI 4: turns the knob into a year, sends positions to the Pico
# ============================================================
# First time:   sudo apt install python3-serial
# Run:          python3 run_map.py
# Stop:         Ctrl+C

import csv
import os
import sys
import time
import serial
from serial.tools import list_ports

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "servo_positions.csv")
PICO_USB_ID = 0x2E8A        # Raspberry Pi's USB id

KNOB_LOW = 40               # the knob never quite reaches 0 or 4095,
KNOB_HIGH = 4055            # so anything past these counts as the end


def load_positions():
    years, rows = [], []
    with open(DATA, newline="") as f:
        reader = csv.reader(f)
        next(reader)        # skip the header
        for row in reader:
            years.append(int(row[0]))
            rows.append([int(x) for x in row[1:]])
    return years, rows


# Turns a knob reading into a row number. It is a little "sticky" so a
# noisy knob sitting between two years doesn't flip back and forth.
class YearPicker:
    def __init__(self, count):
        self.count = count
        self.index = None

    def update(self, knob):
        part = (knob - KNOB_LOW) / (KNOB_HIGH - KNOB_LOW)
        exact = max(0.0, min(1.0, part)) * (self.count - 1)
        if self.index is None or abs(exact - self.index) > 0.7 or exact in (0, self.count - 1):
            self.index = round(exact)
        return self.index


def find_pico():
    if len(sys.argv) > 1:
        return sys.argv[1]          # or name the port yourself
    for port in list_ports.comports():
        if port.vid == PICO_USB_ID:
            return port.device
    return None


def talk(link, years, rows):
    picker = YearPicker(len(years))
    shown = None
    text = b""
    next_ping = 0
    while True:
        if time.monotonic() > next_ping:
            link.write(b"PING\n")
            next_ping = time.monotonic() + 1
        text += link.read(link.in_waiting or 1)
        while b"\n" in text:
            line, text = text.split(b"\n", 1)
            words = line.decode("ascii", "ignore").split()
            if len(words) == 2 and words[0] == "KNOB" and words[1].isdigit():
                index = picker.update(int(words[1]))
                # Sent on every KNOB message (not just when the year changes) so a
                # Pico that was just reset gets its positions back on its own.
                link.write(("POS " + " ".join(map(str, rows[index])) + "\n").encode())
                if index != shown:
                    print("Year", years[index], rows[index], flush=True)
                    shown = index
            elif words:
                print("Pico:", " ".join(words), flush=True)


def main():
    years, rows = load_positions()
    print("Loaded %d years, %d-%d" % (len(years), years[0], years[-1]), flush=True)
    while True:
        port = find_pico()
        if port is None:
            print("Waiting for the Pico...", flush=True)
            time.sleep(2)
            continue
        try:
            with serial.Serial(port, 115200, timeout=0.1) as link:
                print("Connected to", port, flush=True)
                talk(link, years, rows)
        except (serial.SerialException, OSError) as problem:
            print("Lost the Pico:", problem, flush=True)
            time.sleep(2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
