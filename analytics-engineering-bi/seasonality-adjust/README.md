# Is This Growth, or Is It December?

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/analytics-engineering-bi/seasonality-adjust/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=analytics-engineering-bi/seasonality-adjust/demo.ipynb)

> Sales are up on last month, but it is December and they always are. The seasonally adjusted number that should settle it can point the wrong way, changes after it is printed, and quietly removes a campaign that really worked.

![left: one fictional shop's monthly sales with December peaks, the STL-adjusted line and the true underlying level; right: a real 20% December campaign from 2023, share still visible in the adjusted December at each close: classical 100% falling to 69%, month averages 87% to 64%, robust STL 95% to about zero, STL 48% to below zero](season.png)

## The short version

Seasonal adjustment takes the usual month pattern out of a series. This build makes 100 fictional shops whose
underlying level is known, closes 48 months one at a time using only the sales available that day, and scores four
adjustments, two unadjusted readers and two repairs against the truth. Every number is in `evidence.txt`.

| Reader of the newest month | Level direction right | Months to call a turn | False call in the year before |
|---|---|---|---|
| Month on month, not adjusted | 57.6% | 6 | 67.0% |
| Year on year | 69.8% | 8 | 0.0% |
| STL | 59.9% | 6 | 44.0% |
| STL after a weekday correction | 64.2% | 5 | 9.0% |
| Same, last 3 months against 3 before | 70.1% | 6 | 0.0% |
| Always says "up" | 61.8% | never | 0.0% |

## What it found

- **One adjusted month is worth very little.** Plain STL gets the direction right in 59.9% of closes. Always saying
  "up" gets 61.8%. Even with the true month pattern and calendar known the score is only 64.8%, because one month of
  noise is about as large as one month of growth.
- **Three months against three is the repair.** With a weekday correction first, it is right in 70.1% of closes, and
  in 85.2% when the level really moved by 1% or more. It calls a turn in a median of 6 months, against 8 for year on
  year.
- **The history is redrawn.** Two years later STL shows the opposite direction for 28.1% of the changes it first
  printed. The simplest method, fixed month averages, flips 6.0%.
- **A yearly campaign disappears into the season.** Every December from 2023 gets a real 20% lift. STL shows 47.9% of
  it at the first close and 6.3% a year later. The classical method still shows 69.4% in 2026.
- **One bad month comes back a year later.** April 2024 loses 40% of its sales, once. Plain STL then adds a
  false +23.72% to April 2025. Robust STL adds -0.58%.
- **No method wins both.** Robust STL ignores the bad month, and also ignores a real turn: in 27.0% of shops it has
  not called it after 12 months.

**Negative results and limits.** STL has a small typical miss (1.50 points against 2.49 for classical), but that is
not better sight: when only the newest month rises 10%, STL passes 47.9% of the rise through and files the rest as
season. With three years of history it passes 26.4%. Year on year does well here (69.8%) partly because growth in
these shops persists from month to month. The weekday correction uses the true weekday shares; estimated ones would
do worse. Two other seeds gave the same ranking of the three-month reader, always "up" and plain STL.

**Not run here.** X-13ARIMA-SEATS, which official statistics use and which forecasts ahead to steady the newest
month. Moving holidays such as Easter or Lunar New Year. Weekly or daily data. Real company data.

## Business Impact
- **Before:** the December review argues over whether a rise is real, then the adjusted history changes in January.
- **After:** one rule in the metric definition: weekday correction, then three adjusted months against three, with the
  first print kept. Yearly campaigns are measured outside the adjusted series.
- **Estimated ROI:** an assumption, not a measurement: one review meeting a quarter not spent on seasonality.

## Tech Stack
Python, NumPy, pandas, statsmodels, matplotlib, Streamlit, pytest, Docker.

## Demo

**[Run the interactive demo notebook](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges
above to run it live.

For the Streamlit app, which also takes a CSV of monthly totals:
```bash
pip install -r requirements.txt
streamlit run app.py
```

To reproduce every number: `python evidence.py` (about a minute), then `python make_chart.py` and `pytest -q`.

## Learning Connection
Built for the KPI governance track of the FDE portfolio.
Applies: seasonal decomposition, calendar effects, real-time against revised data, scoring a reader against a baseline.

## Impact Note
- **Who benefits:** analysts and finance partners who report monthly numbers with a yearly pattern.
- **Potential risks:** the sizes depend on how these fictional shops were built. Test the rule on your own history
  before writing it into a definition.
