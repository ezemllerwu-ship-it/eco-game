# ============================================================
#  CONVERT CLIMATE DATA -> SERVO POSITIONS
# ============================================================
# Run on the Mac or the Pi 4:   python3 convert_climate.py
#
# Reads   ../climate_data/predictions/climate_predictions.html
#         (the prediction model: its past data (RAW), and its forecast)
# Writes  pi4/servo_positions.csv   (one row per year, one column per region,
#                                    then forecast = 1 for predicted years)
#
# PAST (1850-2025): Berkeley Earth's yearly temperature for each region (its
# state records, averaged into the 11 regions), measured from the
# pre-industrial average (1850-1900), the same starting point the model and
# the IPCC use. Berkeley's state records end in 2020, so 2021-2025 are NOAA's,
# lined up with Berkeley (see climate_data/berkeley_earth/make_regions.py).
# Each year is smoothed into a 10-year average, like the model's chart line
# (its ma10). 1850-1858 don't have 10 years behind them yet, so they average
# every year from 1850 up to them (1850 alone, then 1850-1851, and so on).
#
# FORECAST (2026-2100): the model's prediction for "Today's path" (the
# policies in place now, about 2.7 C of world warming by 2100). For each year
# it is the middle of the model's 300 random futures, the same line the model
# draws. To get it, this script runs the model's own code in Chromium or
# Chrome with no window, so the map always shows exactly what the model says.
#
# Change the model, run this again, and the map follows.
#
# A position is a number from 0 to 1000:
#     0    = the bottom of the stroke
#     1000 = the hard stop at the top
# Every region and every year uses the SAME scale, so heights compare fairly.

import csv
import html
import json
import os
import re
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "..", "climate_data", "predictions", "climate_predictions.html")
OUTPUT = os.path.join(HERE, "pi4", "servo_positions.csv")

# ----- Settings you can change -----
REGIONS = 11
FIRST_YEAR = 1850    # what the map shows with the knob turned all the way down
SMOOTH_YEARS = 10    # same as the model's 10-year average
FORECAST = True      # False = past only (then no browser is needed)
SEED = 1             # which of the model's random simulations to use. The model page
                     # shows "Simulation #..." under its chart; put that number here
                     # to match a run you saw. Different numbers differ by a few tenths.
# Past (1850-2025): -1.15 to +3.84 F above 1850-1900. Forecast (to 2100): up to
# about +7.8 F. The scale is a bit wider so a normal move never hits the stop at
# the top or runs off the bottom. Change these and change map_panel.py to match.
BOTTOM_F = -1.5      # degrees F above 1850-1900 at position 0
TOP_F = 8.5          # degrees F above 1850-1900 at position 1000 (100 positions per F)

# Where to look for a browser (the Pi has chromium, the Mac usually has Chrome)
BROWSERS = ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium"]
BROWSER_TIMEOUT_S = 120


def to_position(degrees):
    return round((degrees - BOTTOM_F) / (TOP_F - BOTTOM_F) * 1000)


def find(pattern, text, name):
    match = re.search(pattern, text, re.S)
    if match is None:
        raise SystemExit("Can't find %s in %s. Did the prediction model change?" % (name, SOURCE))
    return match.group(1)


def read_model():
    with open(SOURCE, encoding="utf-8") as f:
        return f.read()


# ----- the past -----

# Returns the first year and, for each region, its yearly degrees F above 1850-1900.
def load_past(page):
    raw = json.loads(find(r"const RAW = (\[.*?\]);", page, "RAW"))
    first = int(find(r"const Y0 = (\d+)", page, "Y0"))
    if len(raw) != REGIONS:
        raise SystemExit("The model has %d regions, the map needs %d." % (len(raw), REGIONS))
    # Each RAW line is "1: ME NH ...<tab>1850 value<tab>1851 value...",
    # in degrees F above 1850-1900.
    regions = [[float(x) for x in line.split("\t")[1:]] for line in raw]
    if len({len(r) for r in regions}) != 1:
        raise SystemExit("The regions in the model don't all have the same years.")
    return first, regions


# The average of this year and the ones just before it (the model's ma10).
# The first years don't have SMOOTH_YEARS behind them yet, so they average
# every year there is so far.
def smooth(values):
    n = SMOOTH_YEARS
    out = []
    for i in range(len(values)):
        span = values[max(0, i - n + 1):i + 1]
        out.append(sum(span) / len(span))
    return out


# ----- the forecast -----

# Runs inside the model, at the end of its own script, so it can use the model's
# own code. It writes what it found into the page, where we read it back.
EXPORT_JS = """
;(() => {
  let out;
  try {
    if (!SK.current) throw new Error("no 'current' (Today's path) plan in the model");
    makeRuns(%(seed)d); simulate("current");
    const r3 = v => v === null ? null : Math.round(v * 1000) / 1000;
    out = {ok: true, plan: SK.current.name, first: F0, regions: REG.length,
           middle: REG.map((R, r) => Array.from(quant("current", r).md, r3)),
           pastFirst: Y0, past10: REG.map(R => R.ma.map(r3))};
  } catch (e) { out = {ok: false, error: String((e && e.stack) || e)}; }
  const pre = document.createElement("pre");
  pre.id = "servo-map-export";
  pre.textContent = JSON.stringify(out);
  document.body.appendChild(pre);
})();
"""


def find_browser():
    for name in BROWSERS:
        path = shutil.which(name) or (name if os.path.isfile(name) else None)
        if path:
            return path
    raise SystemExit("Can't find Chromium or Chrome to run the prediction model.\n"
                     "On the Pi:  sudo apt install chromium\n"
                     "Or set FORECAST = False for the past only.")


# The model's code sits in one big { ... } block, so the export goes just inside it.
def add_export(page):
    end = page.rindex("</script>")
    start = page.rindex("<script>", 0, end) + len("<script>")
    body = page[start:end]
    if body.strip().startswith("{") and body.rstrip().endswith("}"):
        at = start + body.rstrip().rindex("}")
    else:
        at = end
    page = page[:at] + EXPORT_JS % {"seed": SEED} + page[at:]
    # Fonts don't change the numbers; leaving them out means no internet is needed.
    return re.sub(r"<link[^>]*fonts\.(googleapis|gstatic)\.com[^>]*>", "", page)


# Returns (plan name, first year, middle line per region, the model's own 10-year past line).
def load_forecast(page):
    browser = find_browser()
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "model.html")
        with open(copy, "w", encoding="utf-8") as f:
            f.write(add_export(page))
        try:
            result = subprocess.run(
                [browser, "--headless", "--disable-gpu", "--no-first-run",
                 "--no-default-browser-check", "--user-data-dir=" + os.path.join(tmp, "profile"),
                 "--dump-dom", "file://" + copy],
                capture_output=True, text=True, timeout=BROWSER_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            raise SystemExit("The browser took over %d s to run the model." % BROWSER_TIMEOUT_S)
    match = re.search(r'<pre id="servo-map-export">(.*?)</pre>', result.stdout, re.S)
    if match is None:
        raise SystemExit("The model ran but gave no forecast. Browser said:\n"
                         + result.stderr[-1500:])
    out = json.loads(html.unescape(match.group(1)))
    if not out["ok"]:
        raise SystemExit("The model stopped with an error:\n" + out["error"])
    if out["regions"] != REGIONS:
        raise SystemExit("The model has %d regions, the map needs %d." % (out["regions"], REGIONS))
    return out["plan"], out["first"], out["middle"], out["pastFirst"], out["past10"]


# ----- putting it together -----

def check_and_add(rows, year, degrees, forecast):
    for r, d in enumerate(degrees, 1):
        if not 0 <= to_position(d) <= 1000:
            raise SystemExit("Region %d in %d is %+.2f F, off the scale. "
                             "Change BOTTOM_F / TOP_F." % (r, year, d))
    rows.append([year] + [to_position(d) for d in degrees] + [1 if forecast else 0])


def main():
    page = read_model()
    first, regions = load_past(page)
    smoothed = [smooth(r) for r in regions]

    rows = []
    for i in range(len(regions[0])):
        year = first + i
        if year < FIRST_YEAR:
            continue
        check_and_add(rows, year, [s[i] for s in smoothed], False)
    if not rows:
        raise SystemExit("The model has no years from %d on." % FIRST_YEAR)
    last_past = rows[-1][0]

    if FORECAST:
        plan, start, middle, past_first, past10 = load_forecast(page)
        # The model's own past line must match ours, or something is out of step.
        # (The model draws no line before 1909; the map averages what there is.)
        for r in range(REGIONS):
            for i, v in enumerate(past10[r]):
                ours = smoothed[r][past_first - first + i]
                if v is not None and abs(v - ours) > 0.01:
                    raise SystemExit("The model's past for region %d in %d doesn't match (%s vs %s)."
                                     % (r + 1, past_first + i, v, ours))
        if start != last_past + 1:
            raise SystemExit("The forecast starts in %d but the past ends in %d." % (start, last_past))
        for i in range(len(middle[0])):
            check_and_add(rows, start + i, [middle[r][i] for r in range(REGIONS)], True)

    with open(OUTPUT, "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["year"] + ["region_%d" % r for r in range(1, REGIONS + 1)] + ["forecast"])
        out.writerows(rows)

    print("Wrote %d years (%d-%d) x %d regions to %s"
          % (len(rows), rows[0][0], rows[-1][0], REGIONS, OUTPUT))
    print("  measured: %d-%d" % (rows[0][0], last_past))
    if FORECAST:
        print("  forecast: %d-%d, \"%s\", simulation #%d" % (start, rows[-1][0], plan, SEED))
    print("Pre-industrial (0 F above 1850-1900) is position %d" % to_position(0))


if __name__ == "__main__":
    main()
