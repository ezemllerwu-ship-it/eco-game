# ============================================================
#  BERKELEY EARTH -> THE 11 REGIONS, 1850-2025
# ============================================================
# Run (Mac or Pi):   python3 make_regions.py
# The first run downloads 48 files (about 15 MB); later runs reuse them.
#
# 1. Downloads Berkeley Earth's land temperature record for each of the
#    lower 48 states into states/.
# 2. Turns each state's monthly numbers into yearly averages and averages
#    the states in each of the map's 11 regions (a simple mean of states).
# 3. Measures every year from the pre-industrial average (1850-1900), the
#    starting point the IPCC and the Paris Agreement use.
# 4. Berkeley Earth's state records end in December 2020 (last run in
#    January 2021), so 2021-2025 come from NOAA (../temperature/
#    numbers_by_year.csv), shifted so NOAA and Berkeley agree on average
#    over 1991-2020. That way there's no jump where the two meet.
# 5. Writes regions_annual_1850-2025.csv and puts the numbers into the
#    prediction model (its RAW list and first year Y0). The servo map reads
#    them from there (servo_map/convert_climate.py).
#
# Berkeley Earth: https://berkeleyearth.org

import csv
import json
import os
import re
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
STATES_DIR = os.path.join(HERE, "states")
OUTPUT = os.path.join(HERE, "regions_annual_1850-2025.csv")
NOAA = os.path.join(HERE, "..", "temperature", "numbers_by_year.csv")
MODEL = os.path.join(HERE, "..", "predictions", "climate_predictions.html")
URL = "https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/%s-TAVG-Trend.txt"

FIRST_YEAR = 1850
BASELINE = (1850, 1900)        # pre-industrial, both years included
LAST_BERKELEY = 2020           # the state files end here
LAST_YEAR = 2025               # NOAA fills LAST_BERKELEY+1 .. LAST_YEAR
OVERLAP = (1991, 2020)         # years used to line NOAA up with Berkeley

# The map's 11 regions, in order: (state, Berkeley Earth file name).
# Careful: the US state of Georgia is "georgia-(state)"; plain "georgia"
# is the country.
REGIONS = [
    [("ME", "maine"), ("NH", "new-hampshire"), ("VT", "vermont"), ("MA", "massachusetts"),
     ("RI", "rhode-island"), ("CT", "connecticut"), ("NY", "new-york"), ("PA", "pennsylvania"),
     ("NJ", "new-jersey"), ("DE", "delaware"), ("MD", "maryland")],
    [("WV", "west-virginia"), ("VA", "virginia"), ("KY", "kentucky"), ("TN", "tennessee"),
     ("NC", "north-carolina")],
    [("MS", "mississippi"), ("AL", "alabama"), ("GA", "georgia-(state)"), ("SC", "south-carolina"),
     ("FL", "florida")],
    [("TX", "texas"), ("OK", "oklahoma"), ("AR", "arkansas"), ("LA", "louisiana")],
    [("OH", "ohio"), ("IN", "indiana"), ("IL", "illinois"), ("MI", "michigan"), ("WI", "wisconsin")],
    [("MO", "missouri"), ("KS", "kansas"), ("NE", "nebraska"), ("IA", "iowa")],
    [("MN", "minnesota"), ("SD", "south-dakota"), ("ND", "north-dakota")],
    [("UT", "utah"), ("CO", "colorado"), ("AZ", "arizona"), ("NM", "new-mexico")],
    [("CA", "california"), ("NV", "nevada")],
    [("MT", "montana"), ("WY", "wyoming")],
    [("WA", "washington"), ("OR", "oregon"), ("ID", "idaho")],
]


def download(name):
    path = os.path.join(STATES_DIR, name + "-TAVG-Trend.txt")
    if not os.path.exists(path):
        os.makedirs(STATES_DIR, exist_ok=True)
        print("Downloading", name)
        request = urllib.request.Request(URL % name, headers={"User-Agent": "climate-map-builder"})
        with urllib.request.urlopen(request, timeout=60) as reply:
            data = reply.read()
        with open(path, "wb") as f:
            f.write(data)
    return path


# Returns {year: mean temperature anomaly in C} for years with all 12 months.
def yearly(path, name):
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    # The region's name is on its own line after "for the region:"
    try:
        title = next(lines[i + 2] for i, l in enumerate(lines) if "for the region:" in l)
    except StopIteration:
        raise SystemExit("%s doesn't look like a Berkeley Earth regional file." % path)
    words = title.strip("% ").lower()
    expected = name.replace("-(state)", "").replace("-", " ")
    if not words.startswith(expected):
        raise SystemExit("%s is for %r, not %s." % (path, title.strip("% "), expected))
    months = {}
    for line in lines:
        if line.startswith("%") or not line.strip():
            continue
        parts = line.split()
        year, month, anomaly = int(parts[0]), int(parts[1]), float(parts[2])
        if anomaly == anomaly:          # skip NaN
            months.setdefault(year, []).append(anomaly)
    return {y: sum(v) / 12 for y, v in months.items() if len(v) == 12}


def mean(values):
    values = list(values)
    return sum(values) / len(values)


def load_noaa():
    noaa = {}         # noaa[region][year] = F vs 1900-1929
    with open(NOAA, newline="") as f:
        for row in csv.DictReader(f):
            noaa.setdefault(int(row["Group"]), {})[int(row["Year"])] = float(row["Change vs 1900-1929 (F)"])
    return noaa


def main():
    noaa = load_noaa()
    years = list(range(FIRST_YEAR, LAST_YEAR + 1))
    series = []           # series[r][year] = F above 1850-1900
    sources = {}          # year -> where it came from
    for r, states in enumerate(REGIONS, 1):
        per_state = [yearly(download(name), name) for _, name in states]
        region = {}
        for y in range(FIRST_YEAR, LAST_BERKELEY + 1):
            missing = [s for (s, _), d in zip(states, per_state) if y not in d]
            if missing:
                raise SystemExit("Berkeley Earth has no full year %d for %s." % (y, missing))
            region[y] = mean(d[y] for d in per_state) * 1.8          # C -> F
        base = mean(region[y] for y in range(BASELINE[0], BASELINE[1] + 1))
        region = {y: v - base for y, v in region.items()}
        # NOAA for the last years, lined up with Berkeley over the overlap
        shift = (mean(region[y] for y in range(OVERLAP[0], OVERLAP[1] + 1))
                 - mean(noaa[r][y] for y in range(OVERLAP[0], OVERLAP[1] + 1)))
        for y in range(LAST_BERKELEY + 1, LAST_YEAR + 1):
            region[y] = noaa[r][y] + shift
        series.append(region)
    for y in years:
        sources[y] = "Berkeley Earth" if y <= LAST_BERKELEY else "NOAA (lined up with Berkeley Earth)"

    labels = [" ".join(s for s, _ in states) for states in REGIONS]
    with open(OUTPUT, "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["Group", "States", "Year", "Change vs 1850-1900 (F)", "Source"])
        for r, region in enumerate(series):
            for y in years:
                out.writerow([r + 1, labels[r].replace(" ", ", "), y, "%.2f" % region[y], sources[y]])
    print("Wrote", OUTPUT)

    # Put the numbers into the prediction model.
    with open(MODEL, encoding="utf-8") as f:
        page = f.read()
    if "PI_OFF[" in page:
        raise SystemExit("The model still adds PI_OFF to its data. These numbers are already "
                         "measured from 1850-1900, so take that out of the model first.")
    raw = ["%d: %s\t%s" % (r + 1, labels[r], "\t".join("%.2f" % region[y] for y in years))
           for r, region in enumerate(series)]
    page, n1 = re.subn(r"const RAW = \[.*?\];", lambda m: "const RAW = " + json.dumps(raw) + ";",
                       page, count=1, flags=re.S)
    page, n2 = re.subn(r"const Y0 = \d+", "const Y0 = %d" % FIRST_YEAR, page, count=1)
    yl = re.search(r"YL = (\d+)", page)
    if n1 != 1 or n2 != 1 or yl is None:
        raise SystemExit("Couldn't find RAW / Y0 / YL in the model. Did it change?")
    if int(yl.group(1)) != LAST_YEAR:
        raise SystemExit("The model's last measured year is %s, this data ends in %d."
                         % (yl.group(1), LAST_YEAR))
    with open(MODEL, "w", encoding="utf-8") as f:
        f.write(page)
    print("Updated the model's data: %d-%d, %d regions" % (FIRST_YEAR, LAST_YEAR, len(series)))


if __name__ == "__main__":
    main()
