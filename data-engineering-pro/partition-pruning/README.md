# The Filter Did Not Prune

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/partition-pruning/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/partition-pruning/demo.ipynb)

> The query asked for one day of a partitioned table and read all of it - not because of a function around the date column, as the usual advice says, but because the filter was on the timestamp instead of the partition column, or because the date column was stored as text.

![partition pruning grid](partition_pruning.png)

## The short version

NOT a partition writer (see built `parquet-partitioner`, Day 63): this build **measures what readers skip** on a
table that is already partitioned. A fictional events table, written as Hive-partitioned Parquet: 90 days x 2 regions
= 180 files (`dt=2026-03-04/region=eu/part-0.parquet`), 1,200 rows each, row groups of 200, seeded
`Generator(229)`, seeds 1-30. Seventeen WHERE clauses that look harmless go through four real readers:

- **DuckDB** 1.5 (types `dt` as DATE from the path);
- **the same DuckDB with `hive_types_autocast = false`** (keeps `dt` as text, the way many catalogs register it);
- **pyarrow.dataset** 14 and **pandas `read_parquet(filters=)`** (both read `dt` as text).

Every reader goes through one counting fsspec filesystem, so a query is **pruned** only if it opened no more than
the files holding its rows (plus the one file every reader opens for the schema), **scanned** if it opened more,
**wrong** if it returned the wrong row count with no error, **refused** if it raised. Nothing is read off an EXPLAIN
plan. Every number is in `evidence.txt`.

| reader (17 queries) | pruned | scanned | wrong, no error | refused | cannot express |
|---|---|---|---|---|---|
| DuckDB (dt as DATE) | **14** | 3 | 0 | 0 | 0 |
| DuckDB (dt as text) | 8 | 5 | **1** | 3 | 0 |
| pyarrow.dataset | 7 | 3 | **1** | 1 | 5 |
| pandas filters= | 4 | 3 | **1** | 1 | 8 |

## What it found

- **A function on the partition column did not stop pruning.** `CAST(dt AS VARCHAR)`, `strftime(dt, '%Y-%m')`,
  `dt + INTERVAL 1 DAY` and even a **Python UDF** on `dt` all opened only the files they needed in DuckDB, and
  pyarrow pruned its string-slice and lower-case forms too. Both evaluate the filter on the partition values taken
  from the paths, so the folk rule does not apply to them.
- **Filtering on the timestamp instead of the partition column opens every file.** `event_ts` within the day returns
  exactly the rows of `dt = '2026-03-04'` and opens 180 files instead of 3: **26.2x the bytes** in DuckDB (row-group
  statistics skip most data pages, but every footer is read) and 37.9x in pyarrow. Adding the redundant `dt`
  predicate brings every reader back to 3 files.
- **Left as text, `dt` breaks pruning for joins and subqueries.** With typed partitions DuckDB prunes a join
  against a DATE promo table to 7 files; with `dt` as text the same join opens all 180 (**28.4x the bytes**), and
  `dt = (SELECT max(d) ...)` reads 77.2x the bytes. An `IN (SELECT ...)` is refused outright.
- **An unpadded date returns nothing, with no error.** `dt >= '2026-3-1'` is a date to DuckDB with typed
  partitions (63 files, correct). To every reader that holds `dt` as text it is a string comparison, and
  `'2026-03-04' >= '2026-3-1'` is false: **0 rows, want 74,400**, in pyarrow, pandas and text-typed DuckDB. It is
  the fastest cell in the grid (1 file) and the wrong one.
- **pyarrow and pandas refuse a DATE literal** against their text `dt` (`no kernel matching input types (string,
  date32[day])`) - loud, which is the better failure.
- Expected and confirmed: an `OR` with a data column (`amount > 400`) and an unsorted column (`customer_id`) open all
  180 files everywhere; on `customer_id` row-group statistics save nothing (100% of a full scan).
- **Structural, not statistical:** the verdict-and-file-count grid is identical in all 30 seeds.

## Business Impact
- **Before:** a dashboard query "for yesterday" scans the whole table every refresh, and the review advice ("don't
  put functions on the partition column") points at the wrong line; a text-typed date column silently drops rows.
- **After:** one run counts the files and bytes each real query opens in the engines you use, and flags the two
  patterns that actually cost: filters on a data column without the partition predicate, and text-typed partitions.
- **Estimated ROI:** a timestamp-only filter on a 180-file table reads 26-38x the bytes it needs; on a warehouse
  billed by bytes scanned, adding one `dt` predicate is that factor off the bill for every such query.

## Tech Stack
Python, DuckDB, pyarrow.dataset, pandas, fsspec (counting filesystem), numpy, matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (pick the queries, change the seed):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything (about four minutes): `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb --ExecutePreprocessor.timeout=900 && python3 -m pytest -q`

## Learning Connection
Built while studying predicate pushdown, Hive partitioning and Parquet row-group statistics alongside the
pipeline-correctness series.
Applies: measuring what a query reads instead of trusting a rule of thumb about what it should read.

## Impact Note
- **Who benefits:** analytics engineers and data platform teams with partitioned lakehouse tables; anyone reviewing
  dashboard SQL for scan cost.
- **Potential risks:** one table shape (one file per partition, local disk); object stores, Spark, Trino and
  Snowflake external tables prune by their own rules and may differ. "Pruned" allows the one schema file every
  reader opens. The counting filesystem routes DuckDB through Python fsspec, which is slower than its native reader;
  bytes are comparable within a reader, not across readers. Every value is fictional.
