# Converting US Policy Emissions Effects into Temperature Effects, and Climate Central's Climate Shift Index

Research date: 2026-12-03. Scope: (1) the Climate Shift Index (CSI); (2) US share of global emissions; (3) published temperature estimates for specific US policies; (4) CAT/UNEP global warming outlooks; (5) indirect effects; (6) NCA5 US regional warming. Context for the report writer: the simulator uses TCRE ≈ 0.45 °C per 1000 GtCO2, with US regions warming 1.3–1.9× the global rate. A conversion recipe and worked examples are in the Inferences of section 3.

Note on source access: nca2023.globalchange.gov did not resolve (DNS failure) when I tried it. The NCA5 site has been offline since 2025, so NCA5 numbers below come from mirrors (toolkit.climate.gov, NCSU/OSU PDF copies) and from press coverage. Several search results were summaries rather than full-text reads, and I say so where it matters.

---

## 1. Climate Central's Climate Shift Index (CSI): definition, scale, calculation, link to policy

### Takeaway
The CSI is a real-time attribution index. For a given location and day, it gives the ratio of how often that day's high or low temperature occurs in today's climate to how often it would occur in a counterfactual world without human-caused warming. It runs on an 11-level scale from −5 to +5 (level 1 means at least 1.5× more likely; level 5 means at least 5× more likely). It measures the present-day climate signal only. It is not a projection, and I found no published analysis that links specific policies to changes in CSI.

### Cited Findings
- Definition: the CSI "indicates how climate change has altered the frequency of daily temperatures in any location around the world." — [Climate Central, Climate Shift Index page](https://www.climatecentral.org/climate-shift-index)
- It covers "both the daily high and low temperatures at a given location" and is based on "the ratio of the local frequency of a particular daily temperature in the current climate to the estimated frequency of that temperature in a world without human-caused climate change." — [Climate Central, "Introducing the Climate Shift Index" (June 21, 2022)](https://climatecentral.org/climate-matters/introducing-the-climate-shift-index)
- The scale has 11 levels: "five positive, five negative, and one representing no change." Positive levels mean the temperature has become "more likely or, equivalently, more common" because of human-caused climate change. Levels −1 to −5 mean temperatures "becoming less likely or less common." — [Climate Central intro](https://climatecentral.org/climate-matters/introducing-the-climate-shift-index)
- "The Climate Shift Index ranges from -5 to +5." Level 5 means the temperature is "occurring at least 5 times more frequently" than in a world without human-caused carbon pollution, and level 4 means at least 4×. A value of −2 means two times less likely. Level 5 events are "exceptional" and "candidates for more detailed analysis." When the methods disagree on whether climate change played a role, the day is assigned 0. — [Climate Central CSI page](https://www.climatecentral.org/climate-shift-index)
- Level 1 ("Moderate") means "climate change made the conditions at least 1.5 times more likely" and "indicates a detectable climate influence." For levels 2 and up, the level number is the frequency multiple. Level 5 ("Exceptional") means "at least 5x more likely, potentially far more." — [Climate Central U.S. CSI Map tool](https://climatecentral.org/tools/climate-shift-index) and [csi.climatecentral.org](https://csi.climatecentral.org). (I got this from search snippets of these pages, not a full-text fetch.)
- Calculation: "we average together two complementary ways of estimating how climate change has altered the frequency of a temperature." (a) A model-based method uses 22 climate models run with and without historical greenhouse-gas emissions. (b) An observation-based method uses 30 years of observed daily temperatures with the global-warming influence removed. "The final Climate Shift Index is built from the average of the observation-based and model-based estimates." — [Climate Central CSI page](https://www.climatecentral.org/climate-shift-index)
- Peer-reviewed basis: Gilford et al. (2022), "A multi-method framework for global real-time climate attribution," *Advances in Statistical Climatology, Meteorology and Oceanography* (ASCMO) 8, 135. Technical documentation: [CC-TAS methods doc v2](https://assets.ctfassets.net/cxgxgstp8r5d/1Lp10KKgzy8jEp5nbPdovf/68abc3f8c1c7a8bbcfa9655f6db58eb5/methods-doc-v2.pdf). — [ASCMO paper](https://ascmo.copernicus.org/articles/8/135/2022/); [Climate Central CSI page](https://www.climatecentral.org/climate-shift-index)
- Version 2 of the methods documentation took effect in March 2023, so the methods have changed since launch. — [Climate Central release notes](https://climatecentral.org/release-notes) (search snippet)
- Related products: a global CSI was introduced in October 2022 ([Climate Central](https://climatecentral.org/climate-matters/introducing-the-global-climate-shift-index)). There is an Ocean CSI (Giguere et al. 2024, "Attributing daily ocean temperatures to anthropogenic climate change") and a Tropical Cyclone CSI (Gilford et al. 2024, "Human-caused ocean warming has intensified recent hurricanes"). Gilford 2024 is not the air-temperature CSI method. — [Climate Central attribution resources](https://climatecentral.org/attribution-resources); [Data & Methodology page](https://app.climatecentral.org/dataviz/people-exposed-to-climate-change-dec2024-feb2025/data-and-methodology)
- The CSI site offers 3-day CSI forecasts and daily updates. It makes no long-term projections and no policy recommendations. — [Climate Central intro](https://climatecentral.org/climate-matters/introducing-the-climate-shift-index); [CSI page](https://www.climatecentral.org/climate-shift-index)

### Inferences
- The CSI is a likelihood ratio (probability ratio, PR), the standard quantity in extreme-event attribution, binned into integer levels and capped at 5. Its counterfactual is a world without human-caused warming, roughly pre-industrial. The simulator's baseline is 1900–1929, which already contains about 0.2–0.3 °C of anthropogenic warming, so the two baselines differ slightly. The CSI is measured against "no climate change," not against 1900–1929.
- Link to the future and to policy: the CSI for a given day rises as the warm shift in the local temperature distribution grows. More cumulative CO2 means more global warming, more regional warming, and more days at high CSI levels. So policy affects future CSI values only indirectly, through warming levels. Because the scale saturates at 5, many summer days in a warmer world would sit at level 5 whatever the policy. Differences between policies would show up mainly in how many days reach level 3 or higher, not in the peak level.
- A simulator could show a "CSI-like" indicator by comparing the projected regional mean shift with typical day-to-day temperature variability. That would be the student's own construct, not Climate Central's official method.

### Gaps
- I found no published analysis (from Climate Central or anyone else) that maps specific policies, or future emissions scenarios, onto future CSI values or level frequencies.
- I could not open the official FAQ for its exact level-2 and level-3 wording. The thresholds above for levels 1 and 5 come from Climate Central tool-page snippets.

---

## 2. US share of current and cumulative global emissions

### Takeaway
The US produces about 13% of current global fossil CO2, roughly 5 GtCO2/yr. It has the largest cumulative total of any country: about 542 GtCO2 from 1850 to 2025, a little over 20% of the global total including land use (about 23% of fossil CO2 since 1751 per OWID).

### Cited Findings
- Global Carbon Budget 2025: the US is "13% of global emissions" (fossil CO2). US emissions were projected to grow 1.9% in 2025 (range −0.2% to +4.1%), driven by 7.5% growth in coal emissions. — [CICERO GCB 2025 press release (PDF)](https://www.cger.nies.go.jp/gcp/pdf/20251113/CarbonBudget2025_CICERO_press_E.pdf)
- Global fossil CO2 was projected at a record 38.1 GtCO2 in 2025, up about 1.1%. — [Carbon Brief GCB 2025 analysis](https://www.carbonbrief.org/analysis-fossil-fuel-co2-emissions-to-set-new-record-in-2025-as-land-sink-recovers/); [CSIRO](https://www.csiro.au/en/news/All/Articles/2025/November/Global-Carbon-Budget-2025)
- A search summary of a CSIRO page for a 2026 budget reported the US still at about 13% of global fossil emissions, with a projected US increase of about 1.3% in 2026 and a global total of about 38.2 Gt. I did not fetch this page, and its stated explanation (an increase driven by a drop in coal) did not make sense. Treat it as unverified. — [CSIRO Global Carbon Budget page](https://www.csiro.au/en/research/environmental-impacts/emissions/Global-greenhouse-gas-budgets/Global-carbon-budget)
- Total global GHG emissions were 57.7 GtCO2e in 2024, up 2.3%. — [UNEP Emissions Gap Report 2025](https://www.unep.org/resources/emissions-gap-report-2025)
- Carbon Brief (Jan 2026): the US emitted about 542 GtCO2 from 1850 to 2025, counting fossil, cement and land use. That is "more than a fifth" of the global 2,651 GtCO2. US per-capita cumulative emissions are about 7× China's, more than 2× the EU's and 25× India's. — [Carbon Brief, "World's biggest historic polluter – the US – is pulling out of UN climate treaty"](https://www.carbonbrief.org/analysis-worlds-biggest-historic-polluter-the-us-is-pulling-out-of-un-climate-treaty/)
- The earlier Carbon Brief version (2021): the US emitted more than 509 GtCO2 from 1850 to 2021, about 20% of the 2,504 GtCO2 global total, consistent with IPCC/GCP figures. — [Carbon Brief, "Which countries are historically responsible for climate change?"](https://www.carbonbrief.org/analysis-which-countries-are-historically-responsible-for-climate-change)
- Our World in Data: the US share of global CO2 since 1751 is 23.28% (fossil-based, a different method from Carbon Brief's). — [OWID US profile](https://ourworldindata.org/co2/country/united-states) (search snippet)
- With colonial-era emissions reassigned to colonial powers, the US is still first at 21% (China 12%). — [Carbon Brief, colonial rule analysis](https://www.carbonbrief.org/revealed-how-colonial-rule-radically-shifts-historical-responsibility-for-climate-change/)

### Inferences
- Applying the simulator's TCRE: 542 GtCO2 × 0.45 °C/1000 GtCO2 ≈ 0.24 °C of today's global warming comes from US CO2 alone (about 0.15–0.34 °C using the AR6 TCRE likely range). This is consistent with the "about one-fifth of warming" framing.
- 13% of 38.1 Gt ≈ 5.0 GtCO2/yr of US fossil CO2. Each year at that level adds about 0.0022 °C of global warming (≈0.004 °F). For a US region warming 1.3–1.9× the global rate, that is about 0.003–0.004 °C per year of US emissions.

### Gaps
- I did not check the US share of total GHGs (including CH4 and N2O) from EDGAR or Climate Watch. It is roughly 11%, but I did not verify that figure this session.

---

## 3. Published estimates of how specific US policies change global temperature by 2100

### Takeaway
Single US laws, on their own, change 2100 global temperature by about 0.001–0.03 °C in direct-emissions accounting. Whole-economy US pathways (business-as-usual vs. deep decarbonisation or net zero) differ by about 0.1–0.3 °C. The small figures come mostly from critics (Cato, AEI, Lomborg), and they depend heavily on whether cuts are assumed to persist after the policy period. They also exclude technology spillovers and the effect on other countries' ambition.

### Cited Findings
**Clean Power Plan (2015)**
- EPA's own Federal Register estimate for the proposed rule: 0.007–0.016 °C less warming by 2100 (as quoted by Cato). — [Cato blog](https://www.cato.org/blog/002degc-temperature-rise-averted-vital-number-missing-epas-numbers-fact-sheet)
- Michaels & Knappenberger (Cato), using MAGICC: about 0.018 °C (rounded to 0.02 °C) averted by 2100. — [Cato blog](https://www.cato.org/blog/002degc-temperature-rise-averted-vital-number-missing-epas-numbers-fact-sheet); [Knappenberger House testimony, Nov 2015 (PDF)](https://science.house.gov/sites/republicans.science.house.gov/files/documents/HHRG-114-SY-WState-PKnappenberger-20151118.pdf)
- Zycher (AEI) on the final rule: 0.019 °C using MAGICC, and about 0.009–0.01 °C after netting out base-case reductions. Reason's headline: "−0.015 Degree By 2100." — [Reason, Aug 10, 2015](https://reason.com/2015/08/10/obamas-clean-power-plan-would-reduce-glo/)

**Inflation Reduction Act (2022)**
- Lomborg (WSJ op-ed, 2022), using the UN-report climate model (MAGICC is implied but not named in what I found): 0.0009 °F to 0.028 °F (≈0.0005–0.016 °C) by 2100. The low end assumes cuts stop after 2030, and the high end assumes they continue to 2100. — [Headline USA summary](https://headlineusa.com/murdock-ira-barely-dent-warming/); [WSJ via Watts Up With That](https://wattsupwiththat.com/2022/08/25/wsj-the-inflation-reduction-act-does-little-to-reduce-climate-change/) (secondary, advocacy outlets)
- Lomborg also claimed that if the US went to net zero immediately and stayed there all century, warming would be only about 0.3 °F (≈0.17 °C) lower by 2100. — [Headline USA](https://headlineusa.com/murdock-ira-barely-dent-warming/)
- I found no peer-reviewed MAGICC or FaIR study of the IRA's 2100 temperature effect.

**US nationwide action vs. subnational only**
- One study found that, compared with action by states, cities and businesses alone, "U.S. nationwide climate action avoids 0.03°C–0.09°C of global warming." The model was not identified in the snippet. — [OSTI](https://www.osti.gov/pages/servlets/purl/1864139)

**Whole-US pathways (Carbon Brief, 2017; SimMod model; rest of world on RCP2.6)**
- Additional 2100 warming relative to a US "deep reduction" path (80% cut by 2050, net zero by 2100): high business-as-usual (rising US emissions) gives "just under 0.3C". Flat emissions near 2005 levels give "just under 0.2C". An 8-year delay (new administration in 2025) gives about 0.02 °C, and a 4-year delay less than 0.01 °C. Carbon Brief calls these "purely illustrative" and gives no formal uncertainty range. — [Carbon Brief, "Meeting Paris pledges would prevent at least 1C of global warming" (2017)](https://carbonbrief.org/analysis-meeting-paris-pledges-would-prevent-at-least-one-celsius-global-warming)
- The same article reviewed nine studies of the effect of all countries' Paris pledges: about 1.1 °C less warming in 2100 on average (range 0.17–1.6 °C). Lomborg (2015) is the low outlier because it assumes no further cuts after 2030. — [Carbon Brief 2017](https://carbonbrief.org/analysis-meeting-paris-pledges-would-prevent-at-least-one-celsius-global-warming)

**US withdrawal from Paris / 2025 policy reversal**
- UNEP Emissions Gap Report 2025: the US withdrawal from the Paris Agreement offsets about 0.1 °C of the improvement in projections (methodological updates account for another 0.1 °C), "meaning that the new NDCs themselves have barely moved the needle." — [UNEP EGR 2025](https://www.unep.org/en/publications/report/emissions-gap-report-2025); [UN News](https://news.un.org/en/story/2025/11/1166255)

**Emissions-only policy effects (convertible with TCRE)**
- Carbon Brief (Mar 2024): a Trump win (repeal of the IRA and Biden EPA rules) could add about 4 GtCO2e to US emissions by 2030, based on Bistline et al. 2023 and Rhodium Taking Stock 2023. Valued with the EPA social cost of carbon, that is more than $900bn in damages. It gave no temperature figure. — [Carbon Brief](https://www.carbonbrief.org/analysis-trump-election-win-could-add-4bn-tonnes-to-us-emissions-by-2030/)
- CAT (Oct 2026 update): Trump-era policy changes (the OBBB plus rescinded vehicle and power-plant standards) raise 2030 US emissions by about 600–1,000 MtCO2e (11–23%) compared with the Biden-era projection. — [CAT USA](https://climateactiontracker.org/countries/usa/)
- Rhodium: the House OBBB raised 2035 emissions by 500–730 MtCO2e. Taking Stock 2025 projects a 26–35% cut below 2005 by 2035, down from 38–56% in the 2024 edition. Another model run gave 31–51% below 2005 in 2035 without the bill and 27–44% with it. — [Rhodium, final OBBB](https://rhg.com/research/assessing-the-impacts-of-the-final-one-big-beautiful-bill/); [Taking Stock 2025 (PDF)](https://rhg.com/wp-content/uploads/2025/09/Taking-Stock-2025.pdf)
- Other OBBB estimates: Princeton REPEAT projects 25% below 2005 by 2035 with the OBBB vs. 32% without. C2ES finds about 8% higher US emissions. A Rhodium July 2026 report projects 27–41% below 2005 by 2040. — via [Scientific American](https://www.scientificamerican.com/article/republicans-one-big-beautiful-bill-act-will-raise-u-s-climate-emissions/), [Semafor (Jul 30, 2026)](https://semafor.com/article/07/30/2026/us-emissions-reductions-set-to-falter-on-trump-energy-policies), [Roosevelt Institute (Jul 2026)](https://rooseveltinstitute.org/2026/07/where-americas-clean-energy-manufacturing-and-emissions-trajectories-stand-one-year-after-the-obbb/) (search snippets; I did not read the primary reports in full)

**Waxman-Markey (2009), US NDC 50–52%, US net zero 2050**
- The US 2030 NDC was 50–52% below 2005 (including land use). CAT rated it "Almost sufficient" against modelled domestic pathways before the downgrade. — [CAT targets, 2024-11-13](https://climateactiontracker.org/countries/usa/2024-11-13/targets/)
- Climate Interactive published a Nov 2025 US briefing statement (with MIT Sloan and UML), but the snippet gave no temperature figure. — [Climate Interactive briefing (PDF)](https://img.climateinteractive.org/2025/11/6R-WCS-Briefing-Statement-USA-v19.pdf)

### Inferences
**Conversion recipe (the simulator's method):**
ΔT_global (°C) ≈ ΔCumulative CO2 (GtCO2) × 0.45 / 1000. ΔT_US region ≈ ΔT_global × 1.3–1.9 (NCA5 average ≈ 1.4). °F = °C × 1.8.
- The AR6 likely range for TCRE is 0.27–0.63 °C per 1000 GtCO2, so any single estimate carries about ±40% (IPCC AR6 WG1 SPM D.1.1, https://www.ipcc.ch/report/ar6/wg1/chapter/summary-for-policymakers/). This range is from my background knowledge of AR6 and was not re-fetched this session.
- TCRE applies to CO2. For CO2e totals that include methane, it overstates the long-run effect and understates the near-term effect (see section 5).

**Worked examples** (my arithmetic, not published numbers):
- Carbon Brief's 4 GtCO2e by 2030: 4 × 0.00045 ≈ 0.0018 °C global ≈ 0.0025 °C (0.0045 °F) for the US average at 1.4×.
- CAT's 0.6–1.0 Gt/yr extra in 2030. If sustained for 2030–2100 (70 yr): 42–70 Gt → 0.019–0.032 °C global → about 0.025–0.06 °C (0.05–0.11 °F) for US regions at 1.3–1.9×. If it lasts only 2026–2035 (about 5–8 Gt): about 0.002–0.004 °C global.
- US goes to zero immediately and stays there to 2100: about 5 Gt/yr × 75 yr ≈ 375 GtCO2 → about 0.17 °C global (0.10–0.24 °C with the TCRE range) → about 0.22–0.32 °C (0.4–0.6 °F) for US regions. This matches Lomborg's "0.3 °F global" and Carbon Brief's 0.2–0.3 °C BAU-vs-deep-reduction gap, so the simulator's simple TCRE approach reproduces published MAGICC and SimMod magnitudes.
- Clean Power Plan scale check: about 0.02 °C ↔ about 44 GtCO2 avoided cumulatively, consistent with roughly 0.4–0.5 Gt/yr over about 85 years.
- **Main driver of the spread:** whether the policy's reductions are assumed to end when the policy period ends (Lomborg's low case, EPA's 2030 cut-off) or to persist or deepen through 2100. A second driver is whether indirect effects (technology spillovers, other countries' policies) are counted.

### Gaps
- I found no Waxman-Markey temperature estimate this session. Cato/Knappenberger produced MAGICC numbers for it at the time, which I did not verify.
- I found no published 2100 temperature effect specific to the US 50–52% NDC, US net zero 2050, or the OBBB, whether from Climate Interactive (C-ROADS/En-ROADS), Carbon Brief, or a peer-reviewed study.
- I did not locate Rhodium's own temperature translations, if any exist.

---

## 4. CAT rating of US policy; global warming under current policies vs. pledges vs. net zero

### Takeaway
CAT rates the US "Critically insufficient" overall. If every country matched US effort, warming would exceed 4 °C. Global outcomes for 2100: about 2.6–2.8 °C under current policies, about 2.3–2.5 °C if NDCs are fully implemented, and about 1.9 °C in the optimistic case where all net-zero pledges are met.

### Cited Findings
- CAT USA (updated 13 Oct 2026): overall "Critically insufficient". Policies & action "Highly insufficient" (<4 °C world). NDC target vs. modelled domestic pathways "Critically insufficient" (4 °C+ world). Fair share "Critically insufficient". Climate finance "Critically insufficient". Net-zero target: "No target". "Warming would exceed 4°C" if all countries followed the US approach. Under current policies, 2030 emissions would be 20–25% below 2005 (excluding LULUCF), compared with the earlier Biden-era projection of about 30–40%. — [CAT USA](https://climateactiontracker.org/countries/usa/)
- The OBBB cuts the projected 2030 EV share of new light-duty sales by 40–60% and halves annual wind and solar additions after 2030. — [CAT USA](https://climateactiontracker.org/countries/usa/)
- CAT downgraded the US from "Insufficient" (Nov 2024) to "Critically insufficient" on 22 Sep 2025, describing it as the most significant policy rollback it has analysed. — [CAT press release](https://climateactiontracker.org/press/release-cat-downgrades-us-to-critically-insufficient/); [CAT 2025-09-22](https://climateactiontracker.org/countries/usa/2025-09-22/); [Carbon Pulse](https://carbon-pulse.com/437443/?site=cpp)
- CAT global: current policies lead to about 2.7 °C ("As the climate crisis worsens, the warming outlook stagnates"). — [CAT](https://climateactiontracker.org/publications/the-climate-crisis-worsens-the-warming-outlook-stagnates/)
- UNEP Emissions Gap Report 2025 ("Off Target," 4 Nov 2025): current policies lead to up to 2.8 °C (down from 3.1 °C in EGR 2024). Full NDC implementation gives 2.3–2.5 °C (EGR 2024: 2.6–2.8 °C). Conditional NDCs plus all net-zero pledges give 1.9 °C (unchanged). Paris alignment requires 35% (2 °C) and 55% (1.5 °C) cuts below 2019 by 2035. Exceeding 1.5 °C is "very likely within the next decade." By 30 Sep 2025, only 60 Parties (63% of emissions) had new 2035 NDCs. — [UNEP EGR 2025](https://www.unep.org/en/publications/report/emissions-gap-report-2025); [UNEP press statement](https://www.unep.org/en/news-and-stories/statements/emissions-gap-report-2025-executive-director-press-statement)
- Context: a peer-reviewed review notes a "growing consensus" that central 21st-century warming is now likely below 3 °C, and cautions that current-policy scenarios are neither a ceiling nor a floor. — [SAGE journal](https://journals.sagepub.com/doi/10.1177/29768659241304854)
- The new CMIP7 scenarios drop "no-policy" baselines in favour of current, strengthened or weakened policy worlds. — [Carbon Brief CMIP7 explainer](https://www.carbonbrief.org/explainer-the-cmip7-emissions-scenarios-and-how-they-explore-future-climate-change)

### Inferences
- In simulator terms, at the US average of about 1.4× the global rate (relative to the 1900–1929 baseline, after adjusting for the roughly 0.2–0.3 °C offset from pre-industrial): 2.7 °C global ≈ 3.8 °C (6.8 °F) US average, and 1.9 °C global ≈ 2.7 °C (4.8 °F). The gap between current policies and pledges (about 0.8 °C global) is far larger than any single US law's direct effect.

### Gaps
- I did not obtain the UNEP EGR 2025 uncertainty ranges (EGR usually gives a 66% range around each central value) or the CAT 2026 global update, if one exists.

---

## 5. Indirect effects: technology spillovers, leakage, short-lived climate pollutants

### Takeaway
Direct-emission accounting probably understates the effect of US industrial policy, because US deployment lowers clean-technology costs worldwide. Leakage pushes in the other direction. The available estimates are model-dependent and sparse.

### Cited Findings
- Rhodium/Breakthrough Energy: US-driven cost reductions in clean hydrogen, direct air capture and sustainable aviation fuel could speed global deployment in 2030–2050, by up to about 65 MtCO2/yr of extra cuts on average. Most of the benefit falls after 2030 and outside the US. Rhodium notes that the tools for quantifying such effects are limited. — [Rhodium, Emerging Climate Technology & the IRA](https://rhg.com/research/emerging-climate-technology-ira)
- Hong (U. Pittsburgh, AEA 2026 working paper): a dynamic trade model with learning-by-doing finds that the IRA's equipment subsidy cuts global CO2 by about 0.27% by lowering world clean-equipment prices and speeding decarbonisation abroad. It is a preliminary working draft. — [AEA 2026 program](https://www.aeaweb.org/conference/2026/program/paper/FSzf7s4e)
- Leakage: a GTAP-based study notes that the IRA uses subsidies, not carbon pricing, and that production could shift to countries with weaker rules and raise emissions abroad. — [GTAP resource](https://www.gtap.agecon.purdue.edu/resources/res_download.asp?D_ID=12348)
- MIT CEEPR WP 2025-01 reviews how to evaluate spillovers from the IRA and the EU Green Deal. I did not extract quantitative results. — [MIT CEEPR (PDF)](https://ceepr.mit.edu/wp-content/uploads/2025/01/MIT-CEEPR-WP-2025-01.pdf)
- Carbon Brief (2024): the extra 4 Gt from a Trump win "would negate – twice over – all of the savings from deploying wind, solar and other clean technologies around the world over the past five years." — [Carbon Brief](https://www.carbonbrief.org/analysis-trump-election-win-could-add-4bn-tonnes-to-us-emissions-by-2030/)

### Inferences
- Methane (lifetime about 12 years) and HFCs act quickly. Cuts in them lower warming within decades but do not add up the way CO2 does, so a TCRE-only simulator cannot represent methane or HFC rules (EPA oil and gas methane rules, the IRA methane fee, the AIM Act HFC phasedown). Background knowledge, not verified this session: the UNEP/CCAC Global Methane Assessment (2021) estimated that a 45% global methane cut could avoid about 0.3 °C by the 2040s (https://www.ccacoalition.org/resources/global-methane-assessment-full-report). The Kigali Amendment HFC phasedown is commonly cited as avoiding up to about 0.4 °C by 2100. Re-verify both before citing.
- The 65 MtCO2/yr spillover is about 1.3% of current US CO2. Over 2030–2050 it totals about 1.3 Gt, worth about 0.0006 °C via TCRE. The larger, unquantified spillover is the learning-curve effect on solar, batteries and EVs.

### Gaps
- I found no quantified estimate of the global temperature effect of US-induced cost declines in solar, batteries or EVs, and no estimate of the effect of US policy on other countries' ambition (the diplomatic channel).
- I did not verify US-specific methane or HFC rule temperature numbers this session.

---

## 6. US regional warming (NCA5, 2023)

### Takeaway
NCA5 projects US average warming of about 1.4 °C (2.5 °F) for each 1 °C of global warming, with more warming in the North and West. The contiguous US has already warmed 2.5 °F since 1970 and Alaska 4.2 °F, with the US warming about 60% faster than the global average. I could not retrieve a full region-by-region table at 2, 3 and 4 °C because the NCA5 website is offline.

### Cited Findings
- "For every additional 1 °C of global warming, the average U.S. temperature is projected to increase by around 2.5 °F (1.4 °C), with greater warming occurring in the northern and western parts of the country." — NCA5 Overview, via [toolkit.climate.gov NCA5 Ch1](https://toolkit.climate.gov/NCA5_Ch1_Overview); PDF mirrors: [NCSU](https://secasc.ncsu.edu/wp-content/uploads/sites/178/2025/07/NCA5_Ch1_Overview.pdf), [OSU](https://byrd.osu.edu/sites/default/files/2023-11/NCA5_Ch1_Overview.pdf)
- At 2 °C global warming, much of the northeastern and western US could see "a week to a month fewer days below 32 °F". Warm-night increases are "particularly concerning in the Southeast and Southern Great Plains". The NCA5 Atlas maps days ≥105 °F at 2 °C and 4 °C. — [NCA5 Atlas StoryMap](https://storymaps.arcgis.com/stories/0c8f2a21bd8d438fb4503e13cee8c682); [toolkit.climate.gov](https://toolkit.climate.gov/NCA5_Ch1_Overview)
- Observed: the contiguous US has warmed 2.5 °F since 1970 and Alaska 4.2 °F. The US has warmed about 60% faster than the planet since 1970. Alaska is warming 2–3× faster than the global average. — [NCA5 Ch2 Climate Trends, toolkit.climate.gov](https://toolkit.climate.gov/NCA5_Ch2_Climate-Trends); [Fortune](https://fortune.com/2023/11/14/national-climate-assessment-america-warming-60-percent-faster/); global comparison of 1.7 °F per AP via [PBS NewsHour](https://www.pbs.org/newshour/science/climate-change-harms-daily-life-across-the-united-states-new-federal-report-finds)
- NCA5 narrowed equilibrium climate sensitivity to 4.5–7.2 °F (2.5–4 °C) per CO2 doubling. — search summary of NCA5 materials ([EPA NCA5 presentation](https://www.epa.gov/system/files/documents/2023-12/fifth-national-climate-assessment-presentation.pdf))
- Earlier, non-NCA5 study: the Northeast is the fastest-warming CONUS region, about 3 °C when global warming reaches 2 °C (a ratio of about 1.5×). — [Karmalkar & Bradley 2017, PLOS ONE](https://pmc.ncbi.nlm.nih.gov/articles/PMC5226673)
- Regional values at each global warming level can be queried in the NCA5 Atlas (atlas.globalchange.gov). Availability in late 2026 is uncertain. — [NCA5 Atlas StoryMap](https://storymaps.arcgis.com/stories/0c8f2a21bd8d438fb4503e13cee8c682)

### Inferences
- The simulator's 1.3–1.9× regional multipliers are consistent with NCA5. The CONUS average is 1.4×. The Northeast and northern and western regions sit at the high end (Northeast about 1.5×, PLOS ONE), the Southeast at the low end, and Alaska higher still (2–3× observed).
- At 1.4×: 2 °C global → about 2.8 °C (5.0 °F) US average, 3 °C → about 4.2 °C (7.6 °F), 4 °C → about 5.6 °C (10.1 °F), relative to pre-industrial. Relative to 1900–1929, subtract roughly 0.2–0.4 °F.

### Gaps
- I could not get the NCA5 Chapter 2 regional table or figure (warming by NCA region at 2, 3 and 4 °C, or under SSP2-4.5 and SSP5-8.5 by 2100), because nca2023.globalchange.gov is offline (DNS failure) and the toolkit PDF was too large to fetch. The report writer should present only the 1.4× average and the qualitative "north and west warm more" pattern as NCA5 findings.
