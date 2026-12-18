# Which Pipeline Is Expensive?

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/pipeline-cost-per-row/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/pipeline-cost-per-row/demo.ipynb)

> The cost dashboard ranked the pipelines by cost per row, and the one that was wasting the most money came out as the cheapest of eight.

![left: how well each unit metric ranks pipelines by the money their fix would save; right: each pipeline's bill split into real work and warehouse minimum](pipeline_cost.png)

## The short version

NOT a bill split (see built `warehouse-cost-attribution`, Day 161) or a pre-flight query check (`query-cost-guard`, Day 231):
this build asks **which unit cost tells you where the money can be saved**.

Eight fictional pipelines are billed run by run for 180 days. Each runs on its own smallest warehouse, billed per second
with a 60-second minimum and a 60-second idle tail before it suspends. Each pipeline also gets a fix: the cheapest version
its readers would accept (switch it off if nobody reads it, refresh only as often as needed, go incremental where the data
allows). Then six unit-cost metrics rank the pipelines, and each ranking is scored against the money the fixes save over
the last 30 days. **The money is a model**: run times come from row counts and the throughputs in `ASSUMPTIONS`, not from a
real warehouse. Every number below is in `evidence.txt`.

| metric | rank agreement with the money a fix saves | names as dearest |
|---|---|---|
| total cost | 0.88 | fx rates |
| cost per new row | 0.85 | fx rates |
| cost per table row | 0.81 | fx rates |
| cost per read | 0.76 | legacy KPI report (nobody reads it) |
| cost per row loaded | **0.10** | fx rates |
| cost per refresh | **0.05** | orders (full rebuild) |

Rank agreement is Spearman: 1 means the same order, 0 means no relation.

## What it found

- **Cost per row loaded calls the waste efficient.** The orders table is loaded two ways. The full rebuild loads the whole
  table again every hour, so per row loaded it is the **cheapest pipeline of eight**, and the incremental load looks
  **1,488x dearer**. In money, the full rebuild costs **4.8x** more ($191 vs $39 a month) and is the second-biggest saving.
- **The dearest pipeline moves 300 rows a day.** The fx rates job runs every five minutes. Each run takes seconds, but each
  one wakes the warehouse and pays the minimum plus the idle tail: **94%** of its $465 a month is waiting. The clickstream
  job, 6,000,000 rows a day, costs $40.
- **Who is expensive depends on the warehouse.** Put the same eight on a warehouse that is already busy and the minimum
  disappears: fx rates drops to $29 and the full rebuild becomes the biggest saving. Across the whole estate, **74%** of the
  modelled bill is minimum billing and idle tail.
- **A unit cost cannot tell fixable from unfixable.** The orders full rebuild and the finance ledger cost almost the same per
  new row ($24.28 vs $23.42 per million). One can go incremental; the ledger has late restatements and must stay full.
- **A full rebuild gets dearer every day.** As the table grows, its cost per new row climbs 1.7x from the first week to the
  last; the incremental load stays flat. A monthly unit cost hides the trend.
- **79% of the bill is avoidable**, $685 of $865 a month, from five pipelines: two refresh less often, one goes
  incremental, one does both, one is switched off.

The money-saved leader and every rank agreement hold across 10 seeds (cost per new row moves between 0.68 and 0.85).

Limits: the money is a model on simulated run times. Each pipeline is given its own warehouse, which is the worst case for
the minimum; a shared warehouse changes the ranking, as shown. Compute that overlaps on one warehouse, storage, and the cost
of the downstream reads are left out. The fix assumes you know how often readers need the data; finding that out is the
hard part in practice.

## Business Impact
- **Before:** a cost dashboard sorted by cost per row, which points at the high-volume pipelines and away from the waste.
- **After:** pipelines ranked by the money their fix would save, with the fix named, and a check on how much of the bill
  is the warehouse minimum.
- **Estimated ROI:** on this fictional estate, $685 of $865 a month, about 79% of the bill.

## Tech Stack
Python, numpy, matplotlib, Streamlit. No cloud account or API key needed.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (describe one pipeline, see its unit costs, its fix and what the fix saves):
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
Built while studying FinOps for data platforms (unit economics, chargeback, warehouse billing models).
Applies: unit-cost design, billing minimums and idle time, rank correlation as a test of a metric.

## Impact Note
- **Who benefits:** data platform leads who have to say which pipelines to fix first, and finance partners reading a cost
  dashboard.
- **Potential risks:** the fix assumes readers' needs are known. Cutting refreshes or switching a pipeline off on these
  numbers alone can break a report somebody uses rarely but relies on; confirm with the readers first.
