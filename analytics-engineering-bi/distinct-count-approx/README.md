# Close Enough to Be Wrong

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/analytics-engineering-bi/distinct-count-approx/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=analytics-engineering-bi/distinct-count-approx/demo.ipynb)

> Unique visitors rose 1% at every site, and the dashboard showed a fall at nearly half of them, because the fast distinct count it used is off by 13% and nobody had measured it.

![left: the error of one approximate distinct count on 100 tables of 100,000 ids, wide for DuckDB and a 64-register sketch, narrow for polars and a 16,384-register sketch; right: the share of weeks where the report shows a fall although unique visitors rose, by true growth, for DuckDB and polars](approx_audit.png)

## The short version

An approximate distinct count (HyperLogLog) trades a little accuracy for a lot of speed, and the usual line is "about
2% off". Two real readers (DuckDB 1.5.3 `approx_count_distinct`, polars 1.41.2 `approx_n_unique`) and a hand-written
HyperLogLog counted the same fictional random ids. The truth is always the exact `COUNT(DISTINCT)` of the same rows.
Every number is in `evidence.txt`.

| | DuckDB `approx_count_distinct` | polars `approx_n_unique` |
|---|---|---|
| Spread of one answer (sd, mean of four sizes) | **12.49%** | 0.58% |
| Worst single answer at 100,000 ids | 42.48% off | 2.14% off |
| Answers within 2% of the truth, 1,000 ids | 8% | 100% |
| Exactly right at 10 distinct ids | 39.0% of tables | 99.5% |
| Visitors rose 1%: report shows a fall | 45.7% of sites | 10.7% |
| Names the true top campaign of 20 | 43.0% of months | 100.0% |
| Wrong calls on a "1,000 members" rule | 24.1% | 1.1% |
| A true 5.00% conversion rate prints as | 2.78% to 7.88% | 4.88% to 5.09% |

## What it found

- **The error bound belongs to the tool, not to the algorithm.** The textbook standard error is 1.04 / sqrt(registers):
  13.00% with 64 registers, 0.81% with 16,384. DuckDB's answers spread like a 64-register sketch and polars' like a
  16,384-register one, a gap of 21.5x. The hand-written sketch lands on the textbook figure at all three sizes.
- **The size of the table does not rescue it.** DuckDB's spread is 11.11% at 100 ids and 13.59% at 100,000.
- **A small change is unreadable.** When every site truly grew 1%, DuckDB's count shows a fall at 45.7% of sites and
  prints anything from -44.8% to +80.1%. At a true +20% it still shows a fall at 18.7%.
- **Returning visitors help, a little.** The same id hashes the same way both weeks, so part of the error cancels.
  With 80% returning, DuckDB's wrong-way rate at +20% drops from 18.7% to 7.0%, and polars' at +1% from 10.7% to 1.3%.
- **Rankings shuffle.** Twenty campaigns 5% apart: DuckDB names the true leader in 43.0% of months and once ranks it
  7th.
- **A threshold leaks both ways.** On a "publish at 1,000 members" rule DuckDB publishes 245 segments that are too
  small (one has 800) and withholds 238 that qualify. polars makes 21 wrong calls in 2,000.
- **A ratio carries both errors.** 500 identical stores at 5.00% conversion print 2.78% to 7.88%; only 44.4% of them
  land between 4.5% and 5.5%.
- **The column type changes the answer.** The same 100,000 customers count as 96,025 as BIGINT, 103,902 as DOUBLE,
  106,510 as text and 89,315 as text with a prefix in DuckDB. polars gives 98,742 to 101,127.

**Negative results and limits.** The approximate count is fully repeatable: row order, 30 copies of every row and 1,
2 or 8 threads all give the same answer, so a wrong figure will not flicker, it will stay wrong. polars at +5% growth
or more never pointed the wrong way, named the top campaign every time, and is exactly right for 91.0% of tables
with 50 ids: at that precision the approximation is safe for most dashboard reading. "Behaves like 64 registers" is
read off the measured spread, not off DuckDB's source code. The ids are random numbers, so the counts are examples;
the rates depend on how close your comparisons sit to each other.

**Not run here.** Speed and memory, which are the reason to use a sketch at all. Other engines (BigQuery, Snowflake,
Redshift, Spark, ClickHouse, Trino, PostgreSQL HLL extension) and their precision settings. Merging stored sketches
across days. Approximate quantiles.

## Business Impact
- **Before:** a fast distinct count is swapped in to speed up a dashboard, and week-on-week moves, league tables and
  minimum-size rules start changing for no business reason.
- **After:** the error of the engine in use is measured once, printed next to the metric, and exact counts are kept
  for rankings, thresholds, ratios and small groups.
- **Estimated ROI:** an assumption, not a measurement: one false "visitors fell" investigation avoided per week on
  a dashboard that tracks small changes.

## Tech Stack
Python, DuckDB, polars, NumPy, matplotlib, Streamlit, pytest, Docker.

## Demo

**[Run the interactive demo notebook →](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (pick a count and a weekly change):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Reproduce every number: `python evidence.py && python make_chart.py && python build_notebook.py`.

## Learning Connection
Built while studying analytics engineering and metric design.
Applies: HyperLogLog and its standard error, measuring a tool against exact truth, reading a change against the
error of the count behind it.

## Impact Note
- **Who benefits:** analysts and BI owners who report unique users, reach or audience sizes from large tables.
- **Potential risks:** these figures are for two library versions and random ids. Do not quote them for another
  engine or version; rerun the study there.
