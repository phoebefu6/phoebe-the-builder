# The Top 10 Has 12 Rows

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/analytics-engineering-bi/top-n-with-ties/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=analytics-engineering-bi/top-n-with-ties/demo.ipynb)

> The bonus went to "the top 10", and which 10 got it was decided by the order the rows happened to be loaded in.

![left: share of 200 months whose top-10 list changed when the same rows were reloaded in another order, for eight readers; right: rows shown across 20 pages of a tied leaderboard, with and without a tiebreak](tie_audit.png)

## The short version

NOT a ranking or scoring tool: this build audits what eight real readers return when asked for "the top N" of a table
whose N-th place is tied, and whether they return the same rows twice.

A fictional sales team: 200 reps, deals per month ~ Poisson(12), a bonus for "the top 10 by deals", 200 months.
DuckDB 1.5.3, SQLite 3.51.1 and pandas 2.1.4 were run; nothing about an engine is modelled. Every number below is in
`evidence.txt`.

| reader | rows for "top 10" (mean, max) | months the list changed when rows were reloaded |
|---|---|---|
| DuckDB `ORDER BY deals DESC LIMIT 10` | 10.00, 10 | **83.0%** |
| DuckDB `ROW_NUMBER() <= 10` | 10.00, 10 | 83.0% |
| SQLite `ORDER BY deals DESC LIMIT 10` | 10.00, 10 | 83.0% |
| pandas `nlargest(10)` | 10.00, 10 | 83.0% |
| pandas `sort_values().head(10)` | 10.00, 10 | 83.0% |
| DuckDB `RANK() <= 10` | **12.78, 21** | 0.0% |
| DuckDB `DENSE_RANK() <= 10` | **99.14, 152** | 0.0% |
| DuckDB `ORDER BY deals DESC, rep_id LIMIT 10` | 10.00, 10 | **0.0%** |

## What it found

- **The top 10 has 12 rows.** In the first month 5 reps are clearly above the cut and 7 are tied on 19 deals for the
  last 5 seats. `RANK() <= 10` returns 12 rows, averages 12.78 over 200 months and reached 21.
- **`DENSE_RANK() <= 10` is not "top 10 people".** It counts distinct deal totals, so it returned 100 rows in the first
  month and 99.14 on average: half the team.
- **Every `LIMIT`-style reader returns exactly 10, which is why nobody notices it is choosing.** Reload the same rows
  in another order (a re-ingest, a new partitioning) and the paid list changes in 83.0% of months: exactly the months
  whose 10th place is a tie that splits. A mean of 5.19 reps a month, up to 12, are in or out by row order alone.
- **Engines disagree on the same file.** DuckDB `LIMIT`, SQLite `LIMIT`, `nlargest` and `sort_values().head`, given one
  file in one order, picked the same 10 in only 18.0% of months.
- **Ties come from the metric's grain.** 10th place splits on a tie in 83.0% of months by deal count, 23.0% by revenue
  rounded to $1k, 0.0% by revenue to the cent.
- **The same query on the same table is not repeatable.** On 1,000,000 rows with 1,000 score levels, DuckDB's default
  8 threads returned 17 different top-100s in 30 identical runs; one thread or a tiebreak returned 1.
- **Paging repeats rows, even on one thread.** Twenty pages of 100 with `LIMIT/OFFSET` and no tiebreak showed 778
  repeats on 8 threads and 762 on one thread, and as many rows that beat the cut never appeared on any page. A unique
  key last in the `ORDER BY` gave 0 and 0.

**Negative results and limits.** Forcing one thread does make a single query repeatable (1 distinct answer in 30), so
it hides the problem in a test and leaves pagination broken. Sections 5 and 6 measure nondeterminism, so their counts
(17 sets, 778 repeats) move between runs; the 1-thread and tiebreak rows did not. Only DuckDB was tested at a million
rows; SQLite and pandas were tested on the 200-rep board, where SQLite and pandas are deterministic for a fixed load
order. `FETCH FIRST n ROWS WITH TIES` is the standard SQL answer and DuckDB does not support it; `RANK` is the portable
equivalent. A tiebreak only makes the answer repeatable: whether `rep_id` is a fair way to choose is a business rule.

## Business Impact
- **Before:** a "top 10" bonus, leaderboard or league table comes out of `ORDER BY ... LIMIT`, and a re-ingest silently
  changes who is on it; a paged BI table shows some rows twice and others never.
- **After:** the tie at the cut is reported (who is in on merit, who is tied for how many seats) and the query states
  the rule: pay everyone tied (`RANK`) or break ties on a key someone agreed to.
- **Estimated ROI:** one disputed bonus or league-table position avoided a quarter; minutes to add a unique key to
  every paged query.

## Tech Stack
Python, DuckDB, SQLite, pandas, NumPy, matplotlib, Streamlit, pytest, Docker.

## Demo

**[Run the interactive demo notebook →](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (pick N and the metric's grain, see who is in by row order):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Reproduce every number: `python evidence.py && python make_chart.py && python build_notebook.py`.

## Learning Connection
Built while studying analytics engineering and SQL semantics for reporting.
Applies: window functions (`ROW_NUMBER`, `RANK`, `DENSE_RANK`), deterministic ordering, keyset vs offset pagination,
and testing a query against reloads rather than one run.

## Impact Note
- **Who benefits:** analysts who publish leaderboards, sales-ops teams paying top-N bonuses, and anyone building paged
  tables or APIs over `ORDER BY`.
- **Potential risks:** the sales team is fictional; real ties depend on your metric's grain and team size. A tiebreak
  makes the answer repeatable, not fair: choose it with the people it pays.
