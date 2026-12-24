# Two Tools, Two Medians

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/analytics-engineering-bi/median-definition/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=analytics-engineering-bi/median-definition/demo.ipynb)

> Two tools were asked for the 95th percentile of the same twelve tickets; one said 60 hours, the other said 107, and neither one had a bug.

![left: the p95 of twelve tickets in ten readers, from 60.00 hours in polars to 107.25 in Python's statistics.quantiles, which is above the longest ticket; right: teams passing a 90-hour target, from 78 to 147 of 200, against 103 that truly meet it](quantile_audit.png)

## The short version

A percentile usually falls between two rows, and tools differ on what to do there. Ten real readers (DuckDB 1.5.3,
SQLite 3.51.1, pandas 2.1.4, polars 1.41.2, Arrow 14.0.2, Python 3.11) were run on the same fictional ticket times.
Every number is in `evidence.txt`.

| reader, twelve tickets, hours | p50 | p90 | p95 |
|---|---|---|---|
| DuckDB `quantile_cont`, pandas `quantile`, Arrow `quantile`, Python `quantiles(inclusive)` | 31.00 | 59.20 | 75.75 |
| DuckDB `quantile` (the discrete version) | **24.00** | 60.00 | 95.00 |
| polars `quantile` | **38.00** | 60.00 | **60.00** |
| SQLite `ORDER BY x LIMIT 1 OFFSET n*p` | 38.00 | 60.00 | 95.00 |
| DuckDB `approx_quantile` | 31.00 | 70.50 | 91.50 |
| Arrow `tdigest` | 31.00 | 60.00 | 95.00 |
| Python `statistics.quantiles` | 31.00 | 84.50 | **107.25** |

## What it found

- **One library can hold two medians.** polars `median()` says 31.00 and `quantile(0.5)` says 38.00. DuckDB `median`
  says 31.00 and `quantile(x, 0.5)` says 24.00.
- **A p95 can be larger than every value.** `statistics.quantiles` extrapolates by default: 107.25 hours, when the
  longest ticket took 95.
- **The definition decides who passes.** 200 fictional teams, 20 tickets each, target "p95 at most 90 hours": pandas
  passes 142, the `OFFSET` query passes 78, 103 truly meet it, and the readers disagree on 69 teams. With 1,000 tickets
  per team they disagree on 6.
- **The common default is optimistic in small groups.** With 20 tickets, 9.04% of new tickets take longer than a type 7
  p95 (pandas, NumPy), not 5%. Type 6 gives 4.88%. At 1,000 tickets: 5.10% and 5.01%.
- **More rows do not help when the middle is empty.** Half the tickets near 4 hours, half near 50: with 100,000 rows
  the median is still anywhere from 6.24 to 33.51 hours.
- **NaN is not NULL.** For `1 2 3 4 NaN NaN NaN`, pandas says 2.50, DuckDB and polars say 4.00, NumPy says `nan`.
- **DuckDB keeps the column's decimals.** The median of 10.01 and 10.02 is 10.01 as `DECIMAL(10,2)`, 10.015 as `DOUBLE`.

**Negative results and limits.** At the median, six of the nine Hyndman-Fan definitions (types 2 and 5 to 9) never
differed in 2,000 columns; only types 1, 3 and 4 did. The gap between definitions was smaller than the sampling noise at
every size tested: at n = 20 the nine p95s span 26.98% of the true value against 31.16% noise. The difference is that
noise averages out over many teams and a definition does not. The times are invented and right-skewed, so the sizes of
these gaps are examples. How many teams pass is not the same as passing the right teams.

**A defect found on the way.** NumPy 1.26.4 `method="closest_observation"` (type 3) breaks exact ties toward the wrong
neighbour: the median of 1 to 5 comes back as 3 where the paper's rule gives 2. NumPy 2.3.5 gives 2. An earlier draft of
this build used the old method and roughly doubled the p95 gap at n = 10, so type 3 is now computed from the definition.

**Not run here.** By their documentation, R's `quantile` and Excel's `PERCENTILE.INC` use type 7, and `PERCENTILE.EXC`
uses type 6.

## Business Impact
- **Before:** a service target says "p95 under 90 hours", two tools compute it, and the meeting is about whose number
  is wrong.
- **After:** the target names its definition, and small groups are judged on a count of late tickets instead.
- **Estimated ROI:** an assumption, not a measurement: one reconciliation of a few hours avoided per shared target.

## Tech Stack
Python, DuckDB, SQLite, pandas, polars, Arrow, NumPy, matplotlib, Streamlit, pytest, Docker.

## Demo

**[Run the interactive demo notebook →](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (paste your own numbers and a target):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Reproduce every number: `python evidence.py && python make_chart.py && python build_notebook.py`.

## Learning Connection
Built while studying analytics engineering and metric design.
Applies: quantile definitions, continuous and discrete percentiles, estimator bias, NaN and DECIMAL semantics.

## Impact Note
- **Who benefits:** analysts who publish medians or percentiles, and teams measured against them.
- **Potential risks:** knowing the definitions makes it easy to pick the one that passes. Agree on it before seeing the
  numbers.

Definitions: R. J. Hyndman and Y. Fan (1996), "Sample Quantiles in Statistical Packages", *The American Statistician* 50.
