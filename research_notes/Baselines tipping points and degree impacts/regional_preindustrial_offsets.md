# Regional pre-industrial offsets: how much each of 11 US regions warmed from 1850–1900 to 1900–1929

All numbers below were computed by me on 2026-12-03 from the raw data rows in the files listed (PowerShell scripts, no summarizer). Periods are inclusive calendar years, all 12 months: "1850–1900" = Jan 1850–Dec 1900 (612 months), "1900–1929" = Jan 1900–Dec 1929 (360 months). As in the simulator's existing number, 1900 sits in both periods. °F differences = °C × 1.8.

Data files used:
- Berkeley Earth regional TAVG files, `https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/<name>-TAVG-Trend.txt`. All 48 state files and the contiguous-US file say "This analysis was run on 06-Jan-2021", so they have not been updated since. Monthly anomalies are in °C relative to Jan 1951–Dec 1980. The uncertainty column is a 95% confidence interval for "statistical noise and spatial undersampling effects" (file header). Example: [contiguous US file](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/contiguous-united-states-TAVG-Trend.txt)
- Berkeley Earth global land+ocean: [Land_and_Ocean_complete.txt](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Global/Land_and_Ocean_complete.txt) (land analysis run 04-Jan-2025)
- HadCRUT5 global annual: [HadCRUT.5.0.2.0 summary series](https://www.metoffice.gov.uk/hadobs/hadcrut5/data/HadCRUT.5.0.2.0/analysis/diagnostics/HadCRUT.5.0.2.0.analysis.summary_series.global.annual.csv)
- NOAAGlobalTemp via Climate at a Glance: [global land+ocean annual 1850–1935](https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/global/time-series/globe/land_ocean/12/12/1850-1935/data.csv)
- NOAA nClimGrid via Climate at a Glance: [contiguous-US annual](https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/national/time-series/110/tavg/12/12/1895-1935/data.csv), plus 48 statewide files with the pattern `https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/statewide/time-series/{1..48}/tavg/12/12/1895-1929/data.csv` (codes 1–48 run alphabetically from Alabama to Wyoming; I checked every file's header)
- GHCN-Monthly v4 TAVG station data, adjusted (qcf) and unadjusted (qcu), version v4.0.1.20261203: [NCEI GHCNm v4 directory](https://www.ncei.noaa.gov/pub/data/ghcn/v4/) (`ghcnm.tavg.latest.qcf.tar.gz`, `ghcnm.tavg.latest.qcu.tar.gz`)

Scripts and intermediate CSVs (so the work can be redone) are in the session scratchpad: `C:\Users\ezeml\AppData\Local\Temp\claude\s\977372324399\scratchpad\scripts\` (calc.ps1, regions.ps1, ghcn.ps1, ghcn_regions.ps1, compare.ps1) and `...\scratchpad\state_results.csv`, `ghcn_qcf.csv`, `ghcn_qcu.csv`. The scratchpad can be wiped, so copy them if you need to keep them.

## Q1. Berkeley Earth state and regional warming, 1850–1900 to 1900–1929 (and a re-check of the +0.42°F national value)

### Takeaway
The simulator's national number checks out. Berkeley's contiguous-US file gives 1850–1900 = −0.5336°C and 1900–1929 = −0.3016°C, a difference of **+0.232°C = +0.418°F**. That national figure hides a clear east–west split. The Northern Plains warmed most (+0.81°F), the East and Central regions about +0.46 to +0.61°F, and the West least: California & Nevada +0.01°F, Pacific Northwest +0.18°F, Southwest +0.27°F, Northern Rockies +0.28°F. The simple mean of the 11 regions is +0.426°F, almost the same as the current single shift.

### Cited Findings
**File naming.** State files are lowercase with hyphens for spaces: `maine-TAVG-Trend.txt`, `new-york-TAVG-Trend.txt`, `north-dakota-TAVG-Trend.txt`, `rhode-island-...`, `west-virginia-...`. The US state of Georgia is **`georgia-(state)-TAVG-Trend.txt`** (header name "Georgia (state)", area 153,786.52 km², about 361 stations). Plain `georgia-TAVG-Trend.txt` is the country in the Caucasus (area 70,490.74 km², latitude 41.04–43.58, about 50 stations), and its 1850–1900 → 1900–1929 change is +0.039°C, so using it by mistake would give a very wrong number. — [Berkeley Georgia (state) file](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/georgia-(state)-TAVG-Trend.txt); [Berkeley Georgia (country) file](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/georgia-TAVG-Trend.txt)
- Quirk: the "Latitude Range" lines in several state headers are clearly wrong. Kentucky says 36.50–36.58, Alabama 30.22–30.90, Georgia (state) 30.36–32.14. The Area and station-count lines look plausible. I used only the Area values (for area weighting). — same files

**Contiguous US re-check:** mean 1850–1900 = −0.5336°C (612 of 612 months present), mean 1900–1929 = −0.3016°C, difference = **+0.2320°C = +0.418°F**. This matches the simulator's −0.534 / −0.302 / +0.23°C (+0.42°F). Two cross-checks agree: the area-weighted mean of the 48 state differences is also +0.232°C, and the simple mean of the 48 states is +0.254°C. — [Berkeley contiguous US](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/contiguous-united-states-TAVG-Trend.txt)

**Per-state results.** Every state has all 612 of 612 months for 1850–1900 and all 360 of 360 for 1900–1929, so no state has a coverage gap in the published series. "First" is the first year with a non-NaN monthly value, and "full from" is the first year after which every year through 1929 has 12 months. Units are °C anomalies vs 1951–1980. Unc = mean of the 95% CI column: "mo" uses the monthly column and "yr" the annual (12-month) column, both averaged over 1850–1900. — computed from each `<state>-TAVG-Trend.txt` in [Berkeley Regional/TAVG](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/contiguous-united-states-TAVG-Trend.txt)

| Region | State (file) | First / full from | Mean 1850–1900 | Mean 1900–1929 | Diff °C | Diff °F | Unc mo / yr 1850–1900 | Mean 1850–79 | Mean 1880–99 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | maine | 1750/1781 | −0.7413 | −0.4826 | 0.2587 | 0.466 | 0.861 / 0.435 | −0.829 | −0.637 |
| 1 | new-hampshire | 1750/1781 | −0.7033 | −0.4423 | 0.2609 | 0.470 | 0.819 / 0.409 | −0.816 | −0.569 |
| 1 | vermont | 1750/1781 | −0.6896 | −0.4339 | 0.2557 | 0.460 | 0.808 / 0.407 | −0.795 | −0.564 |
| 1 | massachusetts | 1750/1781 | −0.7067 | −0.4400 | 0.2667 | 0.480 | 0.806 / 0.391 | −0.831 | −0.563 |
| 1 | rhode-island | 1750/1781 | −0.6861 | −0.4211 | 0.2651 | 0.477 | 0.791 / 0.384 | −0.818 | −0.537 |
| 1 | connecticut | 1750/1781 | −0.6814 | −0.4169 | 0.2646 | 0.476 | 0.787 / 0.382 | −0.813 | −0.533 |
| 1 | new-york | 1750/1781 | −0.6602 | −0.3965 | 0.2637 | 0.475 | 0.758 / 0.380 | −0.777 | −0.533 |
| 1 | pennsylvania | 1750/1781 | −0.6116 | −0.3437 | 0.2679 | 0.482 | 0.766 / 0.390 | −0.761 | −0.444 |
| 1 | new-jersey | 1750/1781 | −0.6162 | −0.3771 | 0.2391 | 0.430 | 0.784 / 0.385 | −0.768 | −0.447 |
| 1 | delaware | 1750/1781 | −0.5963 | −0.3747 | 0.2217 | 0.399 | 0.826 / 0.398 | −0.755 | −0.416 |
| 1 | maryland | 1750/1781 | −0.5810 | −0.3393 | 0.2417 | 0.435 | 0.809 / 0.408 | −0.743 | −0.395 |
| 2 | west-virginia | 1750/1781 | −0.5298 | −0.2477 | 0.2821 | 0.508 | 0.839 / 0.450 | −0.693 | −0.334 |
| 2 | virginia | 1750/1781 | −0.5516 | −0.2732 | 0.2784 | 0.501 | 0.827 / 0.425 | −0.699 | −0.382 |
| 2 | kentucky | 1758/1817 | −0.5183 | −0.2285 | 0.2898 | 0.522 | 0.807 / 0.403 | −0.635 | −0.388 |
| 2 | tennessee | 1775/1817 | −0.5190 | −0.2146 | 0.3044 | 0.548 | 0.807 / 0.391 | −0.619 | −0.404 |
| 2 | north-carolina | 1758/1781 | −0.5307 | −0.2307 | 0.3000 | 0.540 | 0.843 / 0.423 | −0.641 | −0.405 |
| 3 | mississippi | 1793/1820 | −0.4925 | −0.2141 | 0.2783 | 0.501 | 0.875 / 0.421 | −0.581 | −0.376 |
| 3 | alabama | 1793/1820 | −0.4728 | −0.2026 | 0.2702 | 0.486 | 0.852 / 0.413 | −0.573 | −0.340 |
| 3 | georgia-(state) | 1793/1820 | −0.4716 | −0.1937 | 0.2778 | 0.500 | 0.853 / 0.427 | −0.564 | −0.350 |
| 3 | south-carolina | 1758/1817 | −0.5073 | −0.2121 | 0.2952 | 0.531 | 0.860 / 0.443 | −0.590 | −0.410 |
| 3 | florida | 1793/1821 | −0.4156 | −0.1821 | 0.2335 | 0.420 | 0.910 / 0.442 | −0.514 | −0.276 |
| 4 | texas | 1820/1828 | −0.5777 | −0.3028 | 0.2750 | 0.495 | 0.930 / 0.437 | −0.544 | −0.642 |
| 4 | oklahoma | 1799/1820 | −0.6722 | −0.3776 | 0.2946 | 0.530 | 0.879 / 0.411 | −0.660 | −0.723 |
| 4 | arkansas | 1796/1820 | −0.5782 | −0.2998 | 0.2784 | 0.501 | 0.853 / 0.410 | −0.643 | −0.516 |
| 4 | louisiana | 1799/1821 | −0.5059 | −0.2422 | 0.2637 | 0.475 | 0.928 / 0.453 | −0.573 | −0.420 |
| 5 | ohio | 1758/1781 | −0.5363 | −0.2755 | 0.2608 | 0.469 | 0.801 / 0.422 | −0.684 | −0.363 |
| 5 | indiana | 1758/1817 | −0.5580 | −0.2875 | 0.2705 | 0.487 | 0.786 / 0.389 | −0.653 | −0.463 |
| 5 | illinois | 1768/1820 | −0.6141 | −0.3122 | 0.3018 | 0.543 | 0.766 / 0.377 | −0.664 | −0.586 |
| 5 | michigan | 1758/1812 | −0.6939 | −0.3666 | 0.3273 | 0.589 | 0.864 / 0.420 | −0.752 | −0.659 |
| 5 | wisconsin | 1768/1820 | −0.7191 | −0.3252 | 0.3940 | 0.709 | 0.870 / 0.433 | −0.739 | −0.746 |
| 6 | missouri | 1796/1820 | −0.6627 | −0.3285 | 0.3342 | 0.602 | 0.796 / 0.396 | −0.689 | −0.667 |
| 6 | kansas | 1799/1820 | −0.6859 | −0.4017 | 0.2842 | 0.512 | 0.868 / 0.405 | −0.666 | −0.761 |
| 6 | nebraska | 1819/1820 | −0.6999 | −0.3737 | 0.3262 | 0.587 | 0.899 / 0.426 | −0.679 | −0.804 |
| 6 | iowa | 1775/1820 | −0.7223 | −0.3099 | 0.4124 | 0.742 | 0.817 / 0.415 | −0.723 | −0.777 |
| 7 | minnesota | 1768/1820 | −0.7811 | −0.2531 | 0.5280 | 0.950 | 1.031 / 0.509 | −0.756 | −0.897 |
| 7 | south-dakota | 1819/1820 | −0.7167 | −0.3254 | 0.3913 | 0.704 | 0.990 / 0.472 | −0.678 | −0.863 |
| 7 | north-dakota | 1796/1820 | −0.6984 | −0.2617 | 0.4367 | 0.786 | 1.212 / 0.546 | −0.626 | −0.890 |
| 8 | utah | 1849/1850 | −0.3851 | −0.2833 | 0.1019 | 0.183 | 1.017 / 0.442 | −0.366 | −0.462 |
| 8 | colorado | 1821/1844 | −0.4972 | −0.3221 | 0.1751 | 0.315 | 0.983 / 0.436 | −0.498 | −0.542 |
| 8 | arizona | 1849/1850 | −0.3296 | −0.2476 | 0.0820 | 0.148 | 1.052 / 0.462 | −0.308 | −0.385 |
| 8 | new-mexico | 1822/1849 | −0.4787 | −0.2432 | 0.2355 | 0.424 | 1.060 / 0.486 | −0.414 | −0.605 |
| 9 | california | 1849/1850 | −0.3213 | −0.3419 | −0.0206 | −0.037 | 1.029 / 0.431 | −0.310 | −0.360 |
| 9 | nevada | 1849/1850 | −0.3651 | −0.3378 | 0.0273 | 0.049 | 1.012 / 0.424 | −0.333 | −0.453 |
| 10 | montana | 1828/1848 | −0.4525 | −0.2867 | 0.1658 | 0.298 | 1.163 / 0.481 | −0.382 | −0.632 |
| 10 | wyoming | 1822/1848 | −0.4879 | −0.3443 | 0.1436 | 0.258 | 1.028 / 0.450 | −0.471 | −0.576 |
| 11 | washington | 1838/1850 | −0.3688 | −0.2636 | 0.1053 | 0.190 | 1.062 / 0.472 | −0.296 | −0.514 |
| 11 | oregon | 1849/1850 | −0.4346 | −0.3491 | 0.0855 | 0.154 | 1.036 / 0.464 | −0.361 | −0.576 |
| 11 | idaho | 1849/1850 | −0.4249 | −0.3163 | 0.1086 | 0.195 | 0.991 / 0.435 | −0.356 | −0.579 |
| — | contiguous-united-states | 1820/1820 | −0.5336 | −0.3016 | 0.2320 | 0.418 | 0.733 / 0.343 | −0.542 | −0.562 |

**Region results.** "Simple" is the unweighted mean of the region's states, which is how the simulator's regional data were built. "Area-wt" weights each state by the Area in its file header. — computed from the same files

| Region | Simple °C | Simple °F | Area-wt °C | Area-wt °F | State range °C |
|---|---|---|---|---|---|
| 1 Northeast | 0.255 | 0.46 | 0.261 | 0.47 | 0.222 to 0.268 |
| 2 Upper South | 0.291 | 0.52 | 0.292 | 0.53 | 0.278 to 0.304 |
| 3 Southeast | 0.271 | 0.49 | 0.269 | 0.48 | 0.234 to 0.295 |
| 4 South Central | 0.278 | 0.50 | 0.277 | 0.50 | 0.264 to 0.295 |
| 5 Great Lakes | 0.311 | 0.56 | 0.317 | 0.57 | 0.261 to 0.394 |
| 6 Central Plains | 0.339 | 0.61 | 0.333 | 0.60 | 0.284 to 0.412 |
| 7 Northern Plains | 0.452 | 0.81 | 0.455 | 0.82 | 0.391 to 0.528 |
| 8 Southwest | 0.149 | 0.27 | 0.153 | 0.28 | 0.082 to 0.236 |
| 9 California & Nevada | 0.003 | 0.01 | −0.001 | 0.00 | −0.021 to 0.027 |
| 10 Northern Rockies | 0.155 | 0.28 | 0.157 | 0.28 | 0.144 to 0.166 |
| 11 Pacific Northwest | 0.100 | 0.18 | 0.099 | 0.18 | 0.086 to 0.109 |
| Mean of 11 regions | 0.237 | 0.43 | | | |

### Inferences
- Area weighting changes no region by more than 0.01°F, so it doesn't matter for the simulator.
- The east–west contrast comes from opposite behaviour within 1850–1900. In the East (regions 1–3, 5), 1850–1879 was colder than 1880–1899. In the Plains and the West (regions 4, 6–11), 1880–1899 was colder than 1850–1879. All Western states have 1850–79 means around −0.30 to −0.50°C, close to the global-land 1850–79 mean (−0.448°C, computed from the [Berkeley global-land file](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/global-land-TAVG-Trend.txt)). That fits a field filled in from distant data when local stations were missing, though this is my reading, not something stated in the files.
- The "first year" values (1750 for New England, 1849–1850 for most Western states) mark where Berkeley's interpolated field passes its coverage threshold. They do not mark when local thermometers started. Berkeley's own header says regional values "include information from many additional stations that border the current region". For the West, 1850–1870 is almost all interpolation (see the station counts in Q3).

### Gaps
- Berkeley does not publish which stations go into each state series in each year, so I could not count how much of each state's 1850–1900 value comes from in-state stations.
- The state files date from January 2021. Berkeley's global product was rerun in January 2025, but I found no newer regional files in the bucket. Later versions could shift the numbers slightly.

## Q2. How uncertain is 1850–1900 in each region?

### Takeaway
Berkeley's 95% uncertainty for a single year's regional mean in 1850–1900 is about ±0.40°C in the Northeast, ±0.41–0.43°C in the South and Great Lakes, and ±0.43–0.51°C in the West and Northern Plains. For 1900–1929 it is about ±0.13–0.19°C. Taken alone, Berkeley's error bars make the West only slightly less certain than the East. The station checks in Q3 show the real gap in reliability is larger than that.

### Cited Findings
- Region means of Berkeley's uncertainty columns, averaged over each period, in °C at 95% (computed from the state files, [Berkeley Regional/TAVG](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/contiguous-united-states-TAVG-Trend.txt)):

| Region | Monthly unc 1850–1900 | Annual unc 1850–1900 | Annual unc 1900–1929 |
|---|---|---|---|
| 1 Northeast | 0.80 | 0.40 | 0.19 |
| 2 Upper South | 0.82 | 0.42 | 0.16 |
| 3 Southeast | 0.87 | 0.43 | 0.14 |
| 4 South Central | 0.90 | 0.43 | 0.13 |
| 5 Great Lakes | 0.82 | 0.41 | 0.14 |
| 6 Central Plains | 0.85 | 0.41 | 0.13 |
| 7 Northern Plains | 1.08 | 0.51 | 0.15 |
| 8 Southwest | 1.03 | 0.46 | 0.16 |
| 9 California & Nevada | 1.02 | 0.43 | 0.17 |
| 10 Northern Rockies | 1.10 | 0.47 | 0.16 |
| 11 Pacific Northwest | 1.03 | 0.46 | 0.14 |
| Contiguous US file | 0.73 | 0.34 | 0.11 |

- For comparison, state annual uncertainties for 1990–2019 are about 0.06–0.10°C, so the 1850–1900 values are roughly 5–7 times larger. — same files (e.g. Minnesota 0.509 vs 0.063, North Dakota 0.546 vs 0.072)
- Berkeley's uncertainty covers "statistical noise and spatial undersampling effects" and "random biases affecting station trends and random shifts in station baselines". The header adds that "the impact of some forms of possible systematic bias is still being studied". — [Berkeley file header](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/contiguous-united-states-TAVG-Trend.txt)
- An independent benchmark from a different dataset: GISTEMP global-mean uncertainty is about 0.05°C in recent decades and about 0.15°C in the 19th century. — [Lenssen et al. 2019](https://csas.earth.columbia.edu/sites/default/files/content/Lenssen_et_al-2019-Journal_of_Geophysical_Research__Atmospheres.pdf)

### Inferences
- The uncertainty of a 51-year mean is not given in the files. If yearly errors were independent it would be about 0.43/√51 ≈ ±0.06°C. If they were fully correlated it would stay near ±0.4°C. Undersampling errors persist while station networks stay thin, so the real answer lies in between, and plausibly ±0.1–0.2°C for a regional 1850–1900 mean. That means the region-to-region spread in the change (0.00 to 0.45°C) is only a few times the likely error. The western values in particular are not distinguishable from the eastern ones at high confidence.
- Berkeley's uncertainty for the West (about 0.46) is only slightly above the East's (about 0.40). The difference in actual local station coverage is much bigger (Q3). This suggests the formal error bars understate how much the western 1850s–1860s depend on interpolation.

### Gaps
- Berkeley does not provide period-mean uncertainties or ensemble members for regional files, so I could not compute a proper uncertainty for the difference.

## Q3. Independent checks: NOAA nClimGrid, long single-station records, literature

### Takeaway
NOAA nClimGrid agrees closely with Berkeley wherever the two overlap (1895–1899 vs 1900–1929). GHCN station records give the same overall sign and similar size (US station median about +0.10 to +0.13°C, mostly over roughly 1870–1900). Region by region they agree with Berkeley only in the Northeast, Great Lakes and the Plains (stations show even more warming in the Plains). Stations show **less** warming than Berkeley in the Southeast, Upper South, South Central, Southwest and California/Nevada, and **more** in the Pacific Northwest and Northern Rockies. The literature finds 19th-century US exposure biases of a few tenths of a °C, of uncertain sign. These are as large as the regional differences in question.

### Cited Findings
**NOAA nClimGrid vs Berkeley, 1895–1899 → 1900–1929.** This is the only overlap, five years at the end of the pre-industrial window. Region means of state differences in °C ([NOAA Climate at a Glance statewide](https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/statewide/time-series/1/tavg/12/12/1895-1929/data.csv), [Berkeley state files](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/contiguous-united-states-TAVG-Trend.txt)):

| Region | Berkeley | NOAA nClimGrid |
|---|---|---|
| 1 Northeast | −0.170 | −0.164 |
| 2 Upper South | −0.033 | −0.091 |
| 3 Southeast | +0.072 | −0.014 |
| 4 South Central | +0.184 | +0.165 |
| 5 Great Lakes | −0.081 | −0.104 |
| 6 Central Plains | +0.195 | +0.218 |
| 7 Northern Plains | +0.480 | +0.643 |
| 8 Southwest | +0.375 | +0.215 |
| 9 California & Nevada | +0.147 | +0.096 |
| 10 Northern Rockies | +0.532 | +0.621 |
| 11 Pacific Northwest | +0.321 | +0.251 |
| Contiguous US | +0.209 | +0.189 (NOAA CONUS 1895–99 = 51.25°F, 1900–29 = 51.59°F, +0.34°F) |

- Per-state values for this comparison (Berkeley / NOAA, °C): ME −0.22/−0.10, NH −0.22/−0.25, VT −0.23/−0.38, MA −0.15/−0.19, RI −0.14/−0.25, CT −0.14/−0.04, NY −0.24/−0.36, PA −0.16/−0.12, NJ −0.14/−0.01, DE −0.13/−0.06, MD −0.11/−0.05, WV −0.11/−0.23, VA −0.04/−0.15, KY −0.07/+0.04, TN +0.01/−0.06, NC +0.04/−0.06, MS +0.07/+0.10, AL +0.06/+0.09, GA +0.09/−0.07, SC +0.07/−0.14, FL +0.08/−0.05, TX +0.29/+0.33, OK +0.26/+0.26, AR +0.01/−0.09, LA +0.17/+0.17, OH −0.20/−0.29, IN −0.14/−0.18, IL −0.05/+0.04, MI −0.09/+0.02, WI +0.07/−0.11, MO +0.10/+0.07, KS +0.19/+0.13, NE +0.27/+0.38, IA +0.22/+0.29, MN +0.33/+0.32, SD +0.49/+0.71, ND +0.62/+0.90, UT +0.44/+0.54, CO +0.39/+0.27, AZ +0.21/−0.05, NM +0.45/+0.09, CA +0.05/+0.00, NV +0.24/+0.19, MT +0.58/+0.70, WY +0.49/+0.55, WA +0.29/+0.21, OR +0.32/+0.41, ID +0.35/+0.14. — same sources

**GHCN-M v4 station check.** Method: each station's monthly anomalies are taken against its own 1900–1929 calendar-month means. The 1850–1900 value is the mean of all available months. Requirements: at least 240 months in 1850–1900 and at least 20 values per calendar month in 1900–1929. QC-flagged values were dropped, and co-located duplicates within 0.2° were reduced to the longest record. Adjusted means NOAA's pairwise-homogenized qcf file and raw means qcu. Most stations start in the 1870s, so the fair comparison is Berkeley's 1870–1900 → 1900–1929 change, given in the last column. — [GHCNm v4](https://www.ncei.noaa.gov/pub/data/ghcn/v4/), [Berkeley state files](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/contiguous-united-states-TAVG-Trend.txt)

| Region | Adjusted: n / median / mean °C | Raw: n / median / mean °C | Berkeley 1870–1900→1900–29 °C | Berkeley 1850–1900→1900–29 °C |
|---|---|---|---|---|
| 1 Northeast | 35 / +0.15 / +0.16 | 42 / +0.21 / +0.14 | +0.136 | +0.255 |
| 2 Upper South | 13 / −0.06 / +0.03 | 13 / −0.01 / +0.11 | +0.177 | +0.291 |
| 3 Southeast | 10 / −0.09 / −0.08 | 12 / −0.04 / 0.00 | +0.193 | +0.271 |
| 4 South Central | 2 / +0.05 / +0.05 | 7 / +0.09 / +0.11 | +0.240 | +0.278 |
| 5 Great Lakes | 26 / +0.11 / +0.19 | 36 / +0.11 / +0.17 | +0.214 | +0.311 |
| 6 Central Plains | 13 / +0.63 / +0.65 | 19 / +0.70 / +0.70 | +0.305 | +0.339 |
| 7 Northern Plains | 5 / +0.53 / +0.51 | 7 / +0.68 / +0.56 | +0.439 | +0.452 |
| 8 Southwest | 8 / −0.05 / −0.06 | 13 / −0.21 / −0.39 | +0.145 | +0.149 |
| 9 California & Nevada | 18 / −0.16 / −0.15 | 23 / −0.42 / −0.47 | −0.014 | +0.003 |
| 10 Northern Rockies | 5 / +0.26 / +0.38 | 5 / +0.26 / +0.28 | +0.155 | +0.155 |
| 11 Pacific Northwest | 7 / +0.26 / +0.28 | 7 / +0.36 / +0.33 | +0.127 | +0.100 |
| All US | 142 / +0.10 / +0.16 | 184 / +0.13 / +0.10 | | |

- The longest records (40 or more years inside 1850–1900), as change 1850–1900 → 1900–1929 in °C, adjusted / raw:
  - New Haven CT (USW00014758, 611 months) +1.22 / +0.44
  - Providence RI +0.77 / +0.48
  - Blue Hill MA (USC00190736, a composite back to 1850) +0.15 / +0.87
  - New Bedford MA +0.14 / +0.75
  - West Chester PA +0.51 / +0.49
  - Newark NJ −0.10 / +0.60
  - Hanover NH −0.06 / +0.29
  - Canton NY +0.51 / −0.63
  - Detroit MI +0.02 / +0.01
  - Peoria IL +0.79 / +0.29
  - Marengo IL −0.17 / +0.93
  - Dubuque IA +0.17 / +0.20
  - Minneapolis/Fort Snelling MN (USW00014947) +0.42 / +0.95
  - Key West FL −0.40 / −0.31
  - Sacramento CA (USW00023271, 574 months) −0.40 / −0.21
  - San Francisco CA −0.19 / +0.16
  - Raw only: Rochester NY +0.33, Amherst MA +0.14, Leavenworth KS +1.11, Charleston SC +0.01

  Philadelphia (USW00013779, about 26–34 years in the window) gives +0.16 / +0.47. — [GHCNm v4](https://www.ncei.noaa.gov/pub/data/ghcn/v4/)
- Number of Western GHCN stations with at least 20 years in 1850–1900, and when they start:
  - California: 3 records reaching back to 1850–1853 (San Francisco, Sacramento, San Diego)
  - New Mexico: Santa Fe from 1850
  - Pacific Northwest: Vancouver WA from 1850; Boise from 1864
  - Arizona: Prescott from 1865 (raw only)
  - Montana: from 1868
  - Utah, Nevada and Wyoming: about 1870–1872

  So for 1850–1869 the Rockies and Great Basin had almost no in-region record. — [GHCNm v4](https://www.ncei.noaa.gov/pub/data/ghcn/v4/)
- Adjusted and raw values differ by about 1–2°C at some stations, e.g. Davis CA +0.20 vs −1.55, Golconda NV +0.35 vs −1.60, Napa CA −0.68 vs +0.48, Franklin PA −0.02 vs +1.55. This shows how strongly station moves and exposure changes in this era shape any single-station estimate. — [GHCNm v4](https://www.ncei.noaa.gov/pub/data/ghcn/v4/)
- St. Louis did not appear among GHCN-M v4 stations meeting the 240-month threshold, so I have no St. Louis value. — [GHCNm v4](https://www.ncei.noaa.gov/pub/data/ghcn/v4/)

**Literature on 19th-century US instrument bias**
- A 1993 *Journal of Climate* paper documents exposure practices at 118 US cooperative stations in 1883 and 394 in 1903. By 1903, 77.7% used free-standing screens, 14.5% north-wall screens and 7.8% no screen, and free-standing screens "were almost certainly not in use at cooperative stations prior to 1881". — [J. Climate 6(9):1787–1797, doi:10.1175/1520-0442(1993)006<1787:NTEAUC>2.0.CO;2 (index record)](https://research.amanote.com/publication/OapnAnQBKQvf0BhiMUlw/nonstandard-thermometer-exposures-at-us-cooperative-weather-stations-during-the-late). A search-engine summary said its abstract estimates a pre-late-1890s warm bias of about 0.2–0.3°C in annual means. I could not open the abstract (scilit returned 403) to confirm that figure, so it is unverified.
- A side-by-side experiment compared a Cotton Region Shelter with an unscreened north-wall exposure, the most common 19th-century US setup. It found the shelter about 0.5°C warmer in annual mean. The authors say this "suggests a cold bias in nineteenth century records, though a definite conclusion cannot yet be made", because some 19th-century records show warm biases. — [abstract via synapsesocial](https://synapsesocial.com/papers/W1987943467) (a 429 error blocked my fetch, so this comes from the search snippet only, unverified)
- NOAA's USHCN adjustments for station moves, instrument changes and time of observation are large, "effectively doubling" the US mean temperature trend over the past century. — [Menne et al. 2009 (USHCN v2)](https://www.ncei.noaa.gov/pub/data/ushcn/v2/monthly/menne-etal2009.pdf) (from search summary)
- Berkeley's homogenization finds breakpoints by comparing each station with its neighbours and cuts station records at those points instead of adjusting them. — [Rohde & Hausfather 2020, ESSD](https://essd.copernicus.org/articles/12/3469/2020/); the original method is [Rohde et al. 2013, Geoinfor. Geostat.: An Overview 1(2), doi:10.4172/2327-4581.1000103](https://0-doi-org.brum.beds.ac.uk/10.4172/2327-4581.1000103)

### Inferences
- **Sign.** Berkeley, raw stations and adjusted stations all agree that the East-of-Rockies interior (Great Lakes, Central and Northern Plains) and the Northeast were warmer in 1900–1929 than in the late 19th century. That result looks robust. For the Southeast and Upper South, stations from about 1870 onward show roughly no change (−0.1 to +0.1°C), where Berkeley shows +0.18–0.19°C. Berkeley's larger full-period value (+0.27–0.29°C) depends on a cold 1850–1869 that rests on few stations.
- **The West.** The checks do not support Berkeley's western pattern as a precise number. California/Nevada and the Southwest show slight **cooling** in stations, strongly so in raw data, which likely reflects early city or rooftop sites and later moves. The Pacific Northwest and Northern Rockies show **more** warming (+0.26 to +0.38°C) than Berkeley (+0.10 to +0.16°C). The fair conclusion is that the West changed by something between slightly negative and about +0.3°C, and Berkeley's values sit inside that range.
- Exposure biases of ±0.2–0.5°C before about 1890 are the same size as the regional signal, and their sign is disputed. Regional differences under about 0.2°C should not be treated as real.
- The nClimGrid overlap confirms that Berkeley's 1895–1929 levels match NOAA's to within about 0.1°C in most regions. It tests only five pre-industrial years, so it cannot validate 1850–1894.

### Gaps
- I found no peer-reviewed study that computes regional US 1850–1900 vs early-20th-century temperature directly. Berkeley appears to be the only spatially complete product covering 1850–1894 for US states.
- I could not read the full texts of the 1993 exposure paper or the north-wall experiment, so their bias figures come from abstracts or search snippets.
- My station method gives each station its own sampling window. A proper comparison would sample Berkeley over exactly the same months as each station.

## Q4. What did the world do over the same span, and why was the US warmer?

### Takeaway
Global land+ocean was flat or slightly cooler: Berkeley −0.01 to −0.02°C, HadCRUT5 −0.02°C, NOAAGlobalTemp −0.07°C. **Global land alone warmed +0.19°C**, close to the US +0.23°C. So the US was not unusual for a land area. The flat global figure comes from oceans that were relatively cool in 1900–1929.

### Cited Findings
- Berkeley Earth global land+ocean, version with air temperature over sea ice: 1850–1900 = −0.3062, 1900–1929 = −0.3174, change **−0.011°C**. Version with water temperature under sea ice: −0.2958 → −0.3174, change **−0.022°C**. Both cover 612/360 months. — [Berkeley Land_and_Ocean_complete.txt](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Global/Land_and_Ocean_complete.txt)
- HadCRUT5.0.2.0 global annual (vs 1961–1990): 1850–1900 = −0.3565, 1900–1929 = −0.3766, change **−0.020°C**. — [HadCRUT5 summary series](https://www.metoffice.gov.uk/hadobs/hadcrut5/data/HadCRUT.5.0.2.0/analysis/diagnostics/HadCRUT.5.0.2.0.analysis.summary_series.global.annual.csv)
- NOAAGlobalTemp (vs 1901–2000): 1850–1900 = −0.1694, 1900–1929 = −0.2433, change **−0.074°C**. — [NOAA Climate at a Glance global](https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/global/time-series/globe/land_ocean/12/12/1850-1935/data.csv)
- Berkeley global **land**: 1850–1900 = −0.4434, 1900–1929 = −0.2562, change **+0.187°C**. Contiguous US is +0.232°C. — [Berkeley global-land file](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/global-land-TAVG-Trend.txt)
- Within the US, Berkeley's contiguous-US means are −0.542°C for 1850–1879 and −0.562°C for 1880–1899, so nationally the 1880s–1890s were barely colder than the decades before. Regionally they were much colder in the Plains and West, by 0.1–0.26°C (e.g. ND −0.626 → −0.890, MT −0.382 → −0.632, WA −0.296 → −0.514). — [Berkeley state files](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/contiguous-united-states-TAVG-Trend.txt)
- St. Paul MN had far-below-normal winters every year from 1883 to 1888, ending a six-year cold run. The Minnesota DNR calls a Krakatoa link "arguably, if not demonstrably" reasonable. — [Minnesota DNR, winter 1887–88](https://climateapps.dnr.state.mn.us/pdf/mn_winter_1887-1888.pdf)
- Published work on Krakatoa's climate effects focuses on Eurasia and finds that winter 1883–84 was not exceptional, or that a volcanic signal cannot be separated from circulation variability. — [Polvani & Camargo 2020, ACP](https://acp.copernicus.org/articles/20/13687/2020/); [Shapiro & Foelsche 2026 preprint, EGUsphere](https://egusphere.copernicus.org/preprints/2026/egusphere-2026-5941/)

### Inferences
- The main reason "the US warmed while the globe was flat" is that land and ocean behaved differently. Land as a whole warmed about 0.19°C between these periods, and the US tracks that. Global land+ocean is dominated by sea-surface temperatures, which were cool in the 1900s–1910s. Possible causes include early-20th-century SST measurement issues, but I did not verify that here. The 1900–1929 window also contains Santa María (1902) and Katmai/Novarupta (1912), which may have cooled it. I have not verified this with sources.
- On top of that, the Plains and Northern Rockies had a cold 1880s–1890s (blizzard years in 1886–88; St. Paul's 1883–88 cold run). Krakatoa (1883) may have contributed, but published attribution is weak.
- Station and exposure changes probably add a few tenths of a °C in either direction (Q3), mostly before 1890.

### Gaps
- I did not pull a US-specific attribution study for the 1880s–1890s cold or for volcanic influence on US temperatures. The Krakatoa link remains a hypothesis in the sources I found.
- I did not compute HadSST or ERSST alone to show the ocean contribution directly.

## Q5. Recommendation for the simulator

### Takeaway
Use per-region shifts, with two caveats. The rows below use the Berkeley simple-mean values, which match how the simulator's regional data were built. Their average (+0.43°F) equals the current single shift (+0.42°F), so the US-average baseline barely moves. Show the West as low-reliability. If one decimal is preferred, a two-tier version (East and Central +0.55°F, West +0.2°F) carries the only well-supported signal.

### Cited Findings
- Recommended per-region shifts, to add to data expressed relative to 1900–1929 to get values relative to 1850–1900. Values come from the Berkeley state files ([Regional/TAVG](https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Regional/TAVG/contiguous-united-states-TAVG-Trend.txt)). Reliability ratings are my judgment, based on the Q2 and Q3 evidence above:

| Region | Shift °F | Shift °C | Reliability | Why |
|---|---|---|---|---|
| 1 Northeast | +0.46 | +0.26 | Medium–high | Many long records back to 1850. Station median from 1870 (+0.15/+0.21) matches Berkeley (+0.14). Single stations vary widely (−0.1 to +1.2) |
| 2 Upper South | +0.52 | +0.29 | Medium–low | Stations from 1870 show about 0 vs Berkeley +0.18. The value leans on a thinly observed 1850–1869 |
| 3 Southeast | +0.49 | +0.27 | Medium–low | Coastal stations show about −0.1 to 0 from 1870 vs Berkeley +0.19. nClimGrid 1895–99 also a bit lower than Berkeley |
| 4 South Central | +0.50 | +0.28 | Low–medium | Few stations before 1870 (Texas has almost none), only 2 adjusted and 7 raw stations. nClimGrid overlap agrees |
| 5 Great Lakes | +0.56 | +0.31 | Medium | Sign agrees in stations (+0.11 median) and the long records (Peoria, Dubuque); size somewhat smaller |
| 6 Central Plains | +0.61 | +0.34 | Medium | Sign robust. Stations show even more (+0.6–0.7) |
| 7 Northern Plains | +0.81 | +0.45 | Medium | Sign robust (cold 1880s). Stations agree or show more. Before 1870 mostly Fort Snelling alone |
| 8 Southwest | +0.27 | +0.15 | Low | Stations show −0.05 adjusted / −0.21 raw. In-region record starts about 1850 (Santa Fe), most about 1870 |
| 9 California & Nevada | +0.01 | +0.00 | Low | Berkeley about 0. Stations show −0.16 adjusted / −0.42 raw. Sign uncertain |
| 10 Northern Rockies | +0.28 | +0.16 | Low | No in-region record before 1868. Stations show more (+0.26 to +0.38) |
| 11 Pacific Northwest | +0.18 | +0.10 | Low | Stations show more (+0.26 to +0.36). Before 1864 only Vancouver WA |
| Simple mean | +0.43 | +0.24 | | Current single shift: +0.42°F (contiguous-US file) |

### Inferences
- **Why per-region.** Berkeley, the source the simulator already uses, shows a consistent pattern within each region (state spreads within a region are small, Q1). The East-of-Rockies vs West contrast also appears in the regional cold-1880s history and in the 1895–99 nClimGrid overlap. A single +0.42°F understates the shift for the Plains (+0.6 to +0.8°F) and overstates it for California/Nevada (about 0°F).
- **Why caution.** The difference between regions (0 to 0.8°F) is only a few times the likely error of a regional 1850–1900 mean. In 6 of 11 regions, independent station data disagree with Berkeley's value by 0.15–0.4°C (0.3–0.7°F), in both directions. Use the shifts as Berkeley's best estimate, not as measured facts, and label regions 8–11 (and arguably 2–4) as "largely interpolated before about 1870".
- **Simpler fallback.** If the simulator should avoid false precision: regions 1–7 at **+0.55°F** (Berkeley mean 0.56) and regions 8–11 at **+0.20°F** (Berkeley mean 0.19; stations scatter from about −0.4 to +0.6°F around it). This keeps the one contrast that most evidence supports.
- **Keeping one shift** for all regions is still defensible if the simulator's main output is the US average. The per-region mean (+0.43°F) is essentially the same as +0.42°F, so national results would not change. Only regional "warming since pre-industrial" displays would.
- The re-check confirms the existing +0.42°F (0.232°C). The global comparison usually quoted with it (Berkeley global −0.01°C) is also confirmed (−0.011°C for the air-over-sea-ice version). HadCRUT5 (−0.02) and NOAAGlobalTemp (−0.07) agree that the globe was flat to slightly cooler.

### Gaps
- No product other than Berkeley gives spatially complete US state values for 1850–1894, so the recommendation cannot be cross-validated with a second gridded dataset over the full window.
- The reliability ratings are qualitative judgments built from the comparisons above, not a formal error analysis.
