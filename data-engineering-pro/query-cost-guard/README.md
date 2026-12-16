# One Query Scanned Four Terabytes

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/query-cost-guard/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/query-cost-guard/demo.ipynb)

> Someone ran one query and it read the whole four-terabyte table. The team banned SELECT * the next day, and the bill did not move - because nobody had checked which queries the rule actually stops.

![left: predicted vs really read cost for 21 queries; right: how many queries each guard judged wrongly](query_cost_guard.png)

## The short version

NOT a partition-pruning test (see built `partition-pruning`, Day 229), a bill split (`warehouse-cost-attribution`,
Day 161) or a query rewriter (`query-optimizer`, Day 108): this build **scores the guard itself**. Seven pre-flight
guards judge 21 queries before they run, then every query runs through a filesystem that counts the bytes it really reads.

The table is fictional: 600,757 events in 60 daily Parquet partitions, with a wide text payload holding 83.6% of the bytes. Bytes
are measured in DuckDB. Dollars are a **model**: the table is scaled to 4 TB and billed at $5 per TB read (the Athena list
price), against a budget of $2 a query. Every input is in `ASSUMPTIONS`, and every number below is in `evidence.txt`.

Of the 21 queries, 8 are over budget (worth $144.59 a run), 2 are runaway joins and 11 are harmless.

| guard | over budget, let through | USD let through | runaway joins let through | harmless refused |
|---|---|---|---|---|
| no `SELECT *` | 5 of 8 | $109.89 | 2 of 2 | 4 of 11 |
| must filter `dt` | 2 | $36.16 | 1 | 7 |
| must aggregate or `LIMIT` | 4 | $78.31 | 2 | 3 |
| size of the table | 0 | $0 | 0 | 11 |
| `EXPLAIN` rows x row width | 0 | $0 | 1 | 8 |
| **plan + Parquet footers** | **0** | **$0** | 2 | 3 |
| **plan + footers + join keys** | **0** | **$0** | **0** | 4 |

## What it found

- **Style rules miss the money.** Banning `SELECT *` lets $109.89 of the $144.59 through, because one wide column costs
  almost as much as all of them. It also refuses `SELECT *` inside a CTE, which reads only the columns used later ($0.95).
- **A partition filter can be there and do nothing.** `WHERE dt = X AND status = 'fail' OR amount > 900` names `dt` and
  still reads $18.44: without brackets, the `OR` is true on any day. `dt >= '2026-01-01'` passes the same rule and reads
  $17.72.
- **The plan plus the footers is a good price tag.** Add up the column chunks each scan names, in the partitions its file
  filter keeps. Where nothing is skipped at run time, the estimate is within a cent of what was read, and it misses no
  over-budget query at five different budgets from $0.50 to $10.
- **It is an upper bound, and that is its cost.** `LIMIT`, row-group min/max and filters pushed in from a join act only
  at run time, so `SELECT * ... LIMIT 10` is priced at $20.19 and reads $0.13 (150.6x). All three false refusals are of
  this kind. Give the guard an override, not a lower threshold.
- **Planner row counts fail in both directions.** Ignoring columns, they price `sum(amount)` at $19.94 (really $0.92);
  guessing selectivity, they price a $50.91 query at $11.97.
- **Runaway joins are the class to refuse rather than bill.** A one-day cross join scans **$0.03** and builds 19,669,225
  rows from 8,870. No byte budget can see it. DuckDB's planner expects that one, but on the self-join it expects 599,040
  rows and gets 18,659,541, 31x more.
- **One rule without statistics catches both:** refuse a join where neither side is matched on a declared unique key. It
  refuses one harmless query here (same-day repeat buyers), so it needs an override too.
- **Structural, not statistical:** all 10 seeds give the same verdict for every guard on every query.

Limits: the estimate can sit below the actual by up to $0.007, because DuckDB reads one extra file tail to learn the
schema. The 16 KB tail read per file is measured, and weighs more here than it would on real 4 TB files. The scoreboard
counts depend on this workload of 21 queries, which was written to cover known traps; they are not a rate for yours.

## Business Impact
- **Before:** cost rules are style rules, argued by taste. The expensive queries pass, and analysts are blocked on cheap ones.
- **After:** each query has a price before it runs, computed from metadata, and joins that multiply rows are stopped on
  their keys.
- **Estimated ROI:** on this fictional workload, one run of the 8 over-budget queries costs $144.59; the `SELECT *` ban
  stops $34.70 of it and the plan guard stops all of it.

## Tech Stack
Python, DuckDB (`EXPLAIN (FORMAT JSON)`), sqlglot, pyarrow.parquet, fsspec (counting filesystem), numpy, matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (change the budget, table size and price, or judge your own SQL):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything (about two minutes): `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb --ExecutePreprocessor.timeout=900 && python3 -m pytest -q`

## Learning Connection
Built while studying query planning and scan-based warehouse pricing on the data-platform-economics track.
Applies: reading an engine's plan as data, and scoring a policy on what it lets through as well as what it blocks.

## Impact Note
- **Who benefits:** platform leads who own a warehouse bill, and the analysts who live under its rules.
- **Potential risks:** pricing rules differ. An engine that bills every referenced column in full, `LIMIT` or not, makes
  the `LIMIT` refusal correct. Check how yours bills before copying a verdict. All data is fictional.
