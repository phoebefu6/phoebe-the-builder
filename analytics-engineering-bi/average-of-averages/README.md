# The Dashboard Total Does Not Match the Rows

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/analytics-engineering-bi/average-of-averages/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=analytics-engineering-bi/average-of-averages/demo.ipynb)

> Every store's conversion rate on the dashboard was right, and the total underneath them was wrong by five points, because it averaged the rates.

![left: the gap between AVG(rate) and the true rate over 200 months in three worlds, centred on -5.78, +0.02 and +5.45 points; right: Berkeley 1973 admission rates for men and women under three total rows, where the sign of the difference flips](rate_audit.png)

## The short version

NOT a "which segment moved" tool (see [`segment-mover`](../segment-mover/)) and NOT about rounding a percentage column
(see [`percent-recomputer`](../percent-recomputer/)): this build audits the **total row of a rate column**.

A fictional chain of 40 stores in 4 formats, 30 days, with some store-days closed. Conversion = orders / visits.
DuckDB 1.5.3, SQLite 3.51.1, pandas 2.1.4 and NumPy 1.26.4 were run, not modelled. Every number is in `evidence.txt`.

| reader of "overall conversion" | one month | mean gap, 200 months |
|---|---|---|
| DuckDB `SUM(orders) / SUM(visits)` | **12.34%** | 0.00 pp |
| DuckDB `SUM(rate*visits) / SUM(visits)` | 12.34% | 0.00 pp |
| DuckDB and SQLite `AVG(rate)` | **17.36%** | **+5.45 pp** |
| pandas `pivot_table(margins=True)`, the `All` row | 17.36% | +5.45 pp |
| DuckDB `AVG(COALESCE(rate, 0))` | 16.52% | +4.57 pp |
| DuckDB average of each store's average | 17.43% | +5.45 pp |
| DuckDB average of 4 correct format rates | 15.70% | +3.92 pp |
| NumPy `average(rate, weights=orders)` | 14.77% | +2.27 pp |
| NumPy `average(rate, weights=visits)` | **nan** | nan every month |
| SQLite `SUM(orders) / SUM(visits)` | **0.00%** | -12.14 pp |

Gaps are for the world where big stores convert worse.

## What it found

- **A plain average gives a kiosk-day the same vote as a flagship-day.** Kiosks take 4.0% of visits and convert at
  24.21%, which pulls the total from 12.34% to 17.36%.
- **The pandas `All` row is an average of the raw rows.** With `aggfunc="mean"` it is not the true rate, and it is not
  the average of the rows shown above it either.
- **Two readers with the right idea still fail.** SQLite divides integers, so the correct formula returns 0.00%.
  `np.average` with the correct weights returns `nan` as soon as one closed day has no rate.
- **The gap is a covariance, exactly.** `AVG(rate) - SUM/SUM = -cov(visits, rate) / mean(visits)`, to within 1e-12 over
  600 months. When big stores convert better, the same `AVG` reads *low*, by 5.78 pp on average.
- **The "total" depends on the grain.** Averaging correct rates gives 17.43% by store, 15.70% by format, 12.35% by day.
- **On a real table the choice flips the sign.** Berkeley admissions, 1973: women's rate is higher in 4 of 6
  departments, the pooled total puts women 14.2 pp behind, and giving both groups the same department mix puts them
  4.3 pp ahead. The pooled figure is a correct overall rate and a poor comparison.

**Negative results and limits.** Unequal sizes alone do no harm: with size unrelated to rate the mean gap was +0.02 pp
(worst month +0.78). The trend mostly survives too: with the same stores and shifting kiosk traffic, `AVG(rate)` moved
the opposite way to the true rate in 15.0% of month pairs, against 6.0% with traffic held still (day-to-day noise), and
no true move among those flips exceeded 0.34 pp. An earlier draft showed a higher flip rate because the simulator was
partly redrawing the stores between the two months; stores are now fixed. The chain's sizes and rates are invented, so
the five-point gap is an example, not a typical value. The Berkeley table shows what an aggregate hides; it does not
prove or rule out discrimination.

## Business Impact
- **Before:** a dashboard stores the rate per row and lets the tool average it; the total disagrees with finance and
  someone spends a day finding out why.
- **After:** the table stores numerator and denominator, the rate is computed last, and an existing total can be checked
  against `SUM / SUM` with the gap explained.
- **Estimated ROI:** an assumption, not a measurement: one reconciliation of a few hours avoided per affected dashboard.

## Tech Stack
Python, DuckDB, SQLite, pandas, NumPy, matplotlib, Streamlit, pytest, Docker.

## Demo

**[Run the interactive demo notebook →](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (use the fictional chain, or upload a CSV with `visits` and `orders`):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Reproduce every number: `python evidence.py && python make_chart.py && python build_notebook.py`.

## Learning Connection
Built while studying analytics engineering and metric design.
Applies: ratio metrics, weighted means, Simpson's paradox, direct standardisation, NULL and integer-division semantics.

## Impact Note
- **Who benefits:** analysts who publish rates with a total row, and anyone reading one.
- **Potential risks:** `SUM / SUM` answers "what is our overall rate". It does not answer "which group does better";
  using it for that is the Berkeley mistake.

Data: P. J. Bickel, E. A. Hammel, J. W. O'Connell (1975), "Sex Bias in Graduate Admissions: Data from Berkeley",
*Science* 187. The same counts ship with R as `UCBAdmissions`.
