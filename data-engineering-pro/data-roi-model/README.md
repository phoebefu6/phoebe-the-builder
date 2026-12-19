# Is the Data Team Worth It?

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/data-roi-model/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/data-roi-model/demo.ipynb)

> The data team's value slide said 3x, and the CFO could only argue with the total, so nobody learned which part of it was true.

![left: the value case from headline to hostile against the team's cost; right: the assumptions that move it most, coloured by the evidence behind them](roi_case.png)

## The short version

NOT a bill split (see built `warehouse-cost-attribution`, Day 161) or a single-decision calculator (`expected-value-calc`,
Day 157): this build turns a data team's value claim into an **assumptions register** a sceptic can attack row by row.

A fictional team costs $2.2M a year and claims value from eight initiatives: a churn model, a retention dashboard, CRM
segmentation, fraud rules, an inventory forecast, self-serve BI, data quality fixes and a pricing dashboard. Every claimed
dollar is a product of named rows (27 in all). Each row has the team's point value, the CFO's plausible low and high, and
its evidence: measured, experiment, benchmark or opinion. Everything is fictional; every number below is in `evidence.txt`.

| stance | annual value | ROI |
|---|---|---|
| sum of the claims | $6.64M | 3.02x |
| after the overlap cap | $6.11M | 2.78x |
| evidence floor (opinion and benchmark rows at the CFO's low) | $1.18M | **0.54x** |
| hostile (every row at its low) | $0.79M | 0.36x |

## What it found

- **Three initiatives claimed 144% of one gain.** The churn model, the dashboard and the CRM segments each take a share
  of the retention gain finance measured ($1.2M). Together they claim $1.73M. Capping them at the measured gain takes the
  case from 3.02x to 2.78x.
- **96% of the headline rests on at least one opinion.** Only the inventory forecast is built entirely from measured,
  tested or benchmarked rows.
- **The case is 0.54x at the evidence floor.** Keep every measured and tested number, put only the opinions and
  benchmarks at the CFO's low, and the team does not pay for itself.
- **A simulation of your own ranges cannot be sceptical for you.** Drawn independently, the optimistic rows cancel out:
  P10 1.65x and no chance of losing money. Let the opinions move together (one team wrote them all) and the chance of ROI
  below 1 is 4.8%. Neither run gets near the floor. The team's own point values also sit above the median of their own
  ranges (2.78x vs 2.01x).
- **The biggest row is whether freed hours become cash.** Self-serve BI saves 24,000 analyst hours on paper; if no hire
  is avoided, $2.04M of the claim is gone. Four opinions knocked to their low, worst first, take the case below 1x.
- **Most of the retention argument is not worth having.** 8 of the 9 retention rows move the total by $0 at their low,
  because the overlap cap absorbs them.
- **Measure one thing first.** From the floor, restoring a single row restores break-even (1.01x): the share of fraud the
  old process would NOT have caught. That is the measurement to fund, not the easiest one.

The simulation answers hold across 10 seeds (independent P10 1.64-1.66x; correlated P(ROI < 1) 4.3-4.8%).

Limits: the register, the ranges and the formulas are fictional and made up to be plausible. Triangular ranges are a
choice, not a finding. The cap only covers a line where finance measured the total; other overlaps (fraud rules and data
quality fixes may prevent the same losses) are not modelled. Value is one year, undiscounted, with no build cost spread.

## Business Impact
- **Before:** a value slide with one total; the CFO's only move is to discount it by feel.
- **After:** a register where each dollar traces to named rows with an evidence grade, a floor next to the headline, and
  the one measurement that would settle the case.
- **Estimated ROI:** an afternoon to fill the register; it replaces a budget argument with a list of things to measure.

## Tech Stack
Python, numpy, matplotlib, Streamlit. No cloud account or API key needed.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (change the team cost and the stance, knock out one initiative's opinions, see what to measure first):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything:
```bash
python evidence.py && python make_chart.py && python build_notebook.py
python -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb
python -m pytest -q
```

## Learning Connection
Built while studying data value measurement and FinOps for data platforms (value attribution, business cases for data teams).
Applies: assumption registers, evidence grading, overlap caps, sensitivity (tornado) analysis, correlated Monte Carlo.

## Impact Note
- **Who benefits:** heads of data defending a budget, and finance partners who need to challenge one fairly.
- **Potential risks:** a register looks rigorous whatever goes into it. Ranges set by the team being judged will flatter
  it; let finance set the lows. And a 0.54x floor does not mean the team is worthless: it means the case is unproven
  until the opinions are measured.
