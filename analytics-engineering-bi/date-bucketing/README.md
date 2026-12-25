# The Month Totals Moved Overnight

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/analytics-engineering-bi/date-bucketing/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=analytics-engineering-bi/date-bucketing/demo.ipynb)

> Someone changed the week start from Monday to Sunday, and a third of the month totals moved by 20% or more, in a shop whose sales never changed.

![left: a shop with identical weeks charted through three readers, where year-based week numbers show two short weeks at New Year 2027 and whole weeks show a flat line; right: 2026 month totals built from a weekly table under Monday and Sunday weeks, swinging between about 286 and 358 thousand around the steadier totals by day](week_audit.png)

## The short version

"The week" of a date is not one thing. Fifteen real readers (DuckDB 1.5.3, SQLite 3.51.1, pandas 2.1.4, polars 1.41.2,
Python 3.11) were asked for the week of every day from 2024 to 2027, and a fictional shop with identical weeks was
pushed through the results. Every number is in `evidence.txt`.

| reader | Fri 1 Jan 2027 is in | days in that group |
|---|---|---|
| DuckDB `date_trunc('week')`, `time_bucket`, pandas `to_period('W')`, polars `truncate('1w')` | 2026-12-28 | 7 |
| pandas `resample('W')` | **2027-01-03** (the same 7 days, named by their Sunday) | 7 |
| DuckDB `yearweek`, SQLite `%G-%V` | 2026-W53 | 7 |
| DuckDB `year(d), week(d)`, pandas `dt.year` + `isocalendar().week`, polars `dt.year()` + `dt.week()` | **2027-W53** | 3 |
| DuckDB and Python `%Y-%U` | 2027-U00 | 2 |
| SQLite `%Y-%W` | 2027-W00 | 3 |

## What it found

- **One day, six names.** 1 January 2027 is in ISO week 53 of 2026. Three readers that join the calendar year to the
  ISO week number call it `2027-W53`, which sorts as the last row of 2027, after `2027-W52`.
- **The same mistake merges days a year apart.** `year(d), week(d)` puts 9 days in `2024-W01`: the first week of
  January 2024 and 30 and 31 December 2024, 366 days apart.
- **Sunday is 0, 6 or 7.** The filter "day number at least 5" keeps Friday and Saturday in DuckDB `dayofweek`,
  Saturday and Sunday in pandas, and all three in polars: 35.0%, 37.8% or 53.1% of this shop's week.
- **Week numbers that restart in January draw a drop that did not happen.** With `%U`, a shop that never changes
  shows -35% then -65% at New Year 2027. Whole weeks show a flat line.
- **A 53-week year grows by itself.** Summed by ISO week-year, the flat shop grows +1.92% in 2026 and falls -1.89% in
  2027, and "same week last year" leaves 2026-W53 with no partner.
- **A weekly table cannot give month totals.** Each week is filed under one month, so months hold 4 or 5 weeks. The
  gap to the totals by day runs from -17.65% to +21.19%, and the flat shop appears to move between -27.55% and +25.00%
  month over month.
- **That is why the totals moved overnight.** Changing the week start from Monday to Sunday moves 16 of 48 months, by
  20% or 25% each. Totals built from days do not move.
- **Two correct weekly tables can fail to join.** pandas `resample('W')` and DuckDB `date_trunc('week')` build the same
  209 groups and share 0 labels.
- **A common SQLite idiom is wrong on Mondays.** `date(d, 'weekday 1', '-7 days')` puts every Monday in the week
  before, so its weeks run Tuesday to Monday. `date(d, 'weekday 0', '-6 days')` is right.

**Negative results and limits.** Eight of the fifteen readers agree exactly on whole Monday weeks; the trouble is in
week *numbers* and in labels, not in truncation. No reader here makes whole Sunday weeks by default. The week-start comparison (direction of the week-over-week change
differs in 26.6% of weeks between Monday and Sunday weeks, 11.5% when the move is above 5%) comes from 200 shops with
noise and no trend, which is the case where the choice matters most; with a real trend it would matter less. The shop
is invented and weekend-heavy, so the sizes are examples.

**Not run here.** BI tools and warehouses with a week-start setting (for example Snowflake `WEEK_START`, Excel
`WEEKNUM` return types) were not run. Fiscal 4-4-5 calendars are not covered.

## Business Impact
- **Before:** a weekly dashboard and a monthly report disagree, a January chart shows a drop, and the cause is looked
  for in the data.
- **After:** weeks are named by a date, month totals come from days, and the week start is written next to the metric.
- **Estimated ROI:** an assumption, not a measurement: one reconciliation of a few hours avoided each time a setting or
  a tool changes.

## Tech Stack
Python, DuckDB, SQLite, pandas, polars, NumPy, matplotlib, Streamlit, pytest, Docker.

## Demo

**[Run the interactive demo notebook →](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (pick any date, then roll weeks up to months):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Reproduce every number: `python evidence.py && python make_chart.py && python build_notebook.py`.

## Learning Connection
Built while studying analytics engineering and metric design.
Applies: ISO 8601 week dates, week-start conventions, time bucketing, calendar effects in period comparisons.

## Impact Note
- **Who benefits:** analysts who publish weekly numbers, and anyone who reads a weekly and a monthly report side by side.
- **Potential risks:** the week start can be chosen to make a promotion or a bad week look better. Fix it before
  looking at the numbers.
