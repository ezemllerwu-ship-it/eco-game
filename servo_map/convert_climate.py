# ============================================================
#  CONVERT CLIMATE DATA -> SERVO POSITIONS
# ============================================================
# Run on the Mac or the Pi 4:   python3 convert_climate.py
#
# Reads   ../climate_data/temperature/numbers_by_year.csv
# Writes  pi4/servo_positions.csv   (one row per year, one column per region)
#
# A position is a number from 0 to 1000:
#     0    = the bottom of the stroke
#     1000 = the hard stop at the top
# Every region uses the SAME scale, so heights can be compared fairly.

import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "..", "climate_data", "temperature", "numbers_by_year.csv")
OUTPUT = os.path.join(HERE, "pi4", "servo_positions.csv")

# ----- Settings you can change -----
COLUMN = "10-yr avg change vs 1900-1929 (F)"
REGIONS = 11
FIRST_YEAR = 1930    # what the map shows with the knob turned all the way down
# The real data goes from -1.03 to +3.83. The scale is a bit wider so a
# normal move never hits the stop at the top or runs off the bottom.
BOTTOM_F = -1.5      # degrees F at position 0
TOP_F = 4.0          # degrees F at position 1000


def to_position(degrees):
    return round((degrees - BOTTOM_F) / (TOP_F - BOTTOM_F) * 1000)


def load_table():
    table = {}       # table[year][region] = degrees F
    with open(SOURCE, newline="") as f:
        for row in csv.DictReader(f):
            if row[COLUMN] == "":
                continue     # 1900-1908 have no 10-year average yet
            if int(row["Year"]) < FIRST_YEAR:
                continue
            table.setdefault(int(row["Year"]), {})[int(row["Group"])] = float(row[COLUMN])
    return table


def main():
    table = load_table()
    regions = list(range(1, REGIONS + 1))

    for year in sorted(table):
        missing = [r for r in regions if r not in table[year]]
        if missing:
            raise SystemExit("Year %d has no data for regions %s" % (year, missing))
        for r in regions:
            if not 0 <= to_position(table[year][r]) <= 1000:
                raise SystemExit("Region %d in %d is off the scale. Change BOTTOM_F / TOP_F."
                                 % (r, year))

    with open(OUTPUT, "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["year"] + ["region_%d" % r for r in regions])
        for year in sorted(table):
            out.writerow([year] + [to_position(table[year][r]) for r in regions])

    years = sorted(table)
    print("Wrote %d years (%d-%d) x %d regions to %s"
          % (len(years), years[0], years[-1], REGIONS, OUTPUT))
    print("Normal (0 F change) is position %d" % to_position(0))


if __name__ == "__main__":
    main()
