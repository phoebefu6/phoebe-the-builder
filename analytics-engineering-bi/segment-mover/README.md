# Which Segment Moved the Metric?

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/analytics-engineering-bi/segment-mover/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=analytics-engineering-bi/segment-mover/demo.ipynb)

> Conversion fell, the segment scan named a culprit, and nothing about that segment had changed: only the traffic mix had.

![left: share of 300 fortnights in which each segment scan gives the right answer, when one segment broke, when only the traffic mix changed, and when nothing changed; right: how often each scan names the broken segment as the break gets bigger](scan_audit.png)

## The short version

NOT a driver tree (see built `kpi-tree`, Day 107, which splits a KPI across its formula drivers), a single-metric
significance test (`metric-diff`, Day 121) or an anomaly alert (`metric-alerting`, Day 104): this build audits the
**automated segment scan** that answers "which segment moved it?" by looking at every slice at once.

A fictional shop: 6 countries x 3 devices x 5 channels x 2 visitor types (180 cells), 300,000 visits a week. Two weeks
are simulated in three worlds where the answer is known:

- **planted** - Android users in Germany (4.2% of traffic) convert 30% worse in week 2.
- **mix** - no conversion rate changes anywhere; paid social goes from 18% to 30% of visits.
- **null** - nothing changes.

Six methods scan all 107 slices of depth 1 and 2. Every number below is in `evidence.txt`.

| method | segment broke | only the mix changed | nothing changed |
|---|---|---|---|
| `pct_change` - largest % move | 44.3% | 0.0% | 0.0% |
| `raw_z` - largest z, flag p < 0.05 | **88.7%** | 0.0% | 2.0% |
| `bonferroni` | 71.0% | 0.0% | 96.0% |
| `bh` - Benjamini-Hochberg, rank by z | 71.0% | 0.0% | 95.7% |
| `bh_contribution` - BH, rank by contribution | 55.7% | 0.0% | 95.7% |
| `mix_first` - shift-share, then BH, rank by z | 66.3% | **99.7%** | 95.7% |

## What it found

- **A mix shift makes every scan blame a segment.** With no rate changed anywhere, BH still flags 14.04 slices on
  average and four of five scans named `country=US` in the example fortnight. The slices' rates really did move:
  their channel mix moved. Multiplicity correction controls noise, not confounding. `channel=paid_social`, the only
  thing that changed, is flagged in 1.7% of fortnights because its own rate never moved.
- **Split the change first.** On the 180 cells, total change = rate effect + mix effect, exactly. In the mix world
  the headline fell -0.227 pp, of which the mix was -0.277 pp and the rate +0.050 pp. Asking that first is right in
  99.7% of mix fortnights and 98-100% on five other seeds; BH alone is right in 0%.
- **The break nobody would investigate.** A 30% drop in a 4.2% slice moved the headline -0.006 pp. Scan every week,
  not only when the headline moves.
- **Uncorrected scanning always finds something.** In quiet weeks `raw_z` flags at least one of 107 slices 98.0% of
  the time and `pct_change` flags 15.80 slices moving 10% or more. BH keeps it to 4.3%.
- **Percentage change picks small slices.** Its top slice holds a median 1.4% of traffic when nothing changed.
- **Ranking by contribution picks the parent.** `country=DE` and `device=android` carry the same lost conversions as
  the broken child plus noise, so contribution ranking names a parent 11.0% of the time, and gets *worse* as the break
  grows: 68.0% at a 40% drop, 48.5% at 50%, while BH ranked by z reaches 98.0% and 100%.

**Negative results and limits.** `mix_first` costs 4.7 points of power when a segment really broke (66.3% vs 71.0%):
on a quiet headline the mix noise sometimes outweighs a real but small rate effect. A 20% drop in the same slice is
found 16.0% of the time by BH; small breaks in small slices need more traffic or a longer window, not a better scan.
The shift-share is done on one partition (the 180 cells); a mix shift in a dimension you do not record will show up
as a rate effect. Slices deeper than two dimensions are not scanned. Conversions are independent Bernoulli draws,
so day-of-week effects and repeat visitors are not modelled.

## Business Impact
- **Before:** a metric falls, an analyst or a segment-explorer tool ranks slices by percentage change or significance,
  and the team spends a sprint on a segment that never changed.
- **After:** one answer per fortnight - the traffic mix, a named segment that survives correction, or nothing - with the
  rate/mix split that justifies it.
- **Estimated ROI:** one wrong-culprit investigation avoided a month is 2-5 analyst-days; the broken-button case here
  is found in a fortnight where the headline gave no reason to look.

## Tech Stack
Python, NumPy, SciPy (two-proportion z, Benjamini-Hochberg), shift-share decomposition, matplotlib, Streamlit, pytest,
Docker.

## Demo

**[Run the interactive demo notebook →](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (plant a break, shift the traffic mix, see the verdict):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Reproduce every number: `python evidence.py && python make_chart.py && python build_notebook.py`.

## Learning Connection
Built while studying KPI governance and root-cause analysis for metric movements.
Applies: shift-share (rate vs mix) decomposition, multiple-testing control across a slice scan, and scoring a
diagnostic against worlds with a known answer.

## Impact Note
- **Who benefits:** analysts and product teams who answer "why did the metric move?" every week, and anyone buying a
  segment-explorer tool.
- **Potential risks:** the shop is fictional and the slice set is small; a real scan over thousands of slices needs
  the same correction and the same mix question first, but its power will be lower. A named segment is a lead to
  check, not a cause.
