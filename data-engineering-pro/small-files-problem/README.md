# The Table Is Two Million Files

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/small-files-problem/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/small-files-problem/demo.ipynb)

> The streaming job landed a file a minute for a year, and now every query against the table spends its time asking for footers - nobody can say whether compacting it is worth the job, or what to compact it to.

![small files: read calls by file count, and MB read for one hour by layout](small_files.png)

## The short version

NOT a partition-pruning test (see built `partition-pruning`, Day 229) nor a warehouse bill split (see built
`warehouse-cost-attribution`, Day 161): this build **measures what a small file costs a reader** and when compaction
pays. One fictional day of 1,000,000 events (seeded `Generator(230)`) is written in arrival order, the way a streaming
sink lands it, as 1 file with 1 row group, 1 file with 8 row groups, and 8, 64, 512 and 4,096 files. Three queries -
a one-column `SUM`, one hour by `event_ts`, one `customer_id` - go through **DuckDB** 1.5 and **pyarrow.dataset** 14,
both reading through one counting fsspec filesystem that records files opened, **read calls** (what becomes a ranged
GET on an object store) and bytes. Every answer is checked against the true result.

Money and remote latency are a **model** on top of those counts, and every input is written down in `ASSUMPTIONS`
(S3 Standard list price $0.0004 per 1,000 GETs, 30 ms to first byte, 16 requests in flight, 200 MB/s, 2,000 queries a
day) so a sceptic can change any line and re-run. Every number is in `evidence.txt`.

| layout (same 1,000,000 rows) | read calls, full query | MB on disk | GET USD a year (model) | remote s per query (model) |
|---|---|---|---|---|
| 8 files | 16 | 20.46 | $8.32 | 0.074 |
| 64 files | 128 | 23.83 | $41.03 | 0.300 |
| 512 files | 1,024 | 25.31 | $302.66 | 2.022 |
| 4,096 files | **8,192** | 32.44 | **$2,410.31** | **15.705** |

## What it found

- **Two reads per file, whatever the file holds.** DuckDB issues exactly 2 read calls per file for the full query - the
  footer, then the column chunk - at 8, 64, 512 and 4,096 files (pyarrow the same, plus one call for the schema). Requests, request cost and remote
  latency follow the **file count**, not the data. Extrapolated at that measured rate, a 2,000,000-file table needs
  **$1.61 and 2.1 h of requests per full query** before a byte of data streams, which is why it times out rather than
  merely costing money.
- **Small files are also bigger.** 4,096 files take **1.59x the disk** of 8 files: each repeats its schema and footer
  and compresses a shorter run.
- **Compaction costs one query.** Rewriting the 4,096 files as 8 reads every file once - exactly the 8,192 calls of
  one full query - so in request money it **pays back after 2 queries**. The break-even is not the hard question;
  cadence is, and each compaction costs about one full read of what it compacts.
- **Over-compaction has its own bill.** One file with a single row group reads **5.7x the bytes** for one hour of
  events that the same file with 8 row groups reads (14.77 MB vs 2.59 MB): one row group carries one min/max for
  `event_ts`, so nothing can be skipped. Compact to a sensible row-group size, not to one row group.
- **Small files lose on filtered queries too.** The hour query reads 6.4-12.5x the bytes on 4,096 files that it
  reads on 8 over 10 seeds, because every footer is fetched before any file can be skipped.
- **Correctness is never the problem:** 0 wrong answers in every layout, reader and seed - small files are pure cost.
- Local SSD wall time agrees in direction (4,096 files about an order of magnitude slower than 8 in DuckDB) but is
  printed, never asserted; the remote seconds are the model, not a measurement.
- **Structural, not statistical:** the full-scan files-and-calls grid is identical in all 10 seeds.

Negative result: compute for the compaction is left out of the break-even on purpose. Locally it took 0.57 s for
1,000,000 rows; at any plausible per-second compute price that is far below the $0.0033 of GETs it saves on the very
next query, so adding it would not move the answer from 2 queries.

## Business Impact
- **Before:** a table fed by a streaming sink slows down month by month; compaction is argued about as a vague
  "best practice", and when it does run it sometimes writes one huge row group that makes time-range queries worse.
- **After:** one run counts the reads each layout costs in the engines you use, turns them into an annual request
  bill and latency under assumptions you can edit, and shows that compaction pays back in about one query.
- **Estimated ROI:** on this fictional table, 4,096 files to 8 cuts the modelled GET bill from $2,410.31 to $8.32 a
  year and the modelled full-query latency from 15.7 s to under 0.1 s.

## Tech Stack
Python, DuckDB, pyarrow.dataset, pyarrow.parquet, fsspec (counting filesystem), numpy, matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (pick layouts, change the latency and queries-a-day assumptions):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything (about four minutes): `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb --ExecutePreprocessor.timeout=900 && python3 -m pytest -q`

## Learning Connection
Built while studying Parquet file layout (footers, row groups, column-chunk statistics) and object-store request
pricing alongside the data-platform-economics track.
Applies: measuring I/O through a filesystem wrapper instead of trusting a rule of thumb, and separating what is
counted from what is modelled.

## Impact Note
- **Who benefits:** data engineers who own streaming sinks and lakehouse tables, and the platform lead who has to
  justify a compaction job.
- **Potential risks:** the dollar and latency figures are a model on list prices with every engine cache ignored -
  a lower bound on requests, not a quote. Real engines cache footers across queries; measure your own engine before
  quoting a saving. All data is fictional.
