# The Replay Double-Counted

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/cdc-replay/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/cdc-replay/demo.ipynb)

> Ops re-sent one archived hour of change events to fix a downstream bug; the balances mirror quietly reopened 84 closed accounts, and the deposits ledger, already protected against consumer crashes, came out 413,635 too high.

![cdc replay](cdc_replay.png)

## The short version

This build sends one fictional change-data-capture log (20,000 events on 2,000 accounts, seeded `Generator(226)`,
full after-image plus the amount that moved) through two sinks: a **mirror** of current balances and a **ledger**
that sums the amounts. Nine appliers, all SQL in SQLite. Delivery is at least once, through three ordinary hazards:

- **retry queue:** 2% of events fail first time and come back 500-5,000 messages later, after newer events for the
  same account (392 events);
- **ops replay:** one archived hour (1,000 events) re-sent at the end of the day;
- **consumer crash:** 8 crashes, each restarting from the last offset committed (every 500 messages). The
  "atomic offsets" consumer writes the sink and the offset in one transaction and really ROLLBACKs.

Each hazard is run alone, then all three together, then 30 more seeds. Every number is in `evidence.txt`.

| applier (all three hazards) | wrong | over 30 seeds |
|---|---|---|
| mirror: blind upsert | 374 rows (234 stale, 129 zombie, 11 missing) | 174-715 |
| mirror: blind upsert, atomic offsets | 374 rows | 174-715 |
| mirror: LSN-guarded upsert | **129 zombies** | 35-162 |
| mirror: LSN guard + tombstones | **0** | 0 every seed |
| ledger: add every message | 562 accounts, +1,266,828 net | +908,877 to +1,569,154 |
| ledger: add, atomic offsets | 336 accounts, +411,951 | +360,974 to +466,429 |
| ledger: LSN high-water mark (the mirror's guard) | 258 accounts, **-122,662** | always short: -181,556 to -84,382 |
| ledger: dedupe event ids, 1,000-message window | 336 accounts, +411,951 | +360,974 to +466,429 |
| ledger: dedupe event ids, keep all | **0** | 0 every seed |

## What it found

- **The guard loses itself on delete.** An LSN-guarded upsert stops late events overwriting newer balances, but a
  delete removes the row and its LSN, so a late or replayed update re-creates the closed account: 20 zombies from
  the retry queue alone, 84 from the ops replay. A tombstone row that keeps the LSN is exact in every seed.
- **The mirror's fix breaks the ledger.** Reused on a sum, "skip anything not newer than the highest LSN seen"
  throws away every late retry: 258 accounts short, 122,662 net, under in all 30 seeds. A mirror needs "newest
  wins"; a sum needs "each event exactly once". They are different guarantees.
- **Crash redelivery is harmless to the mirror and expensive for the ledger.** An in-order replay of a prefix ends
  in the same state, so every mirror applier is exact under crashes alone (Day 225's finding for SCD2, again). The
  ledger double-counts 992,947. Atomic offsets fix that completely.
- **Atomic offsets do not cover a second delivery.** The ops replay and the retry queue are new messages at new
  offsets, so the atomic consumer over-counts the ops replay exactly as much as the plain one (413,635).
- **Exactly-once is a memory bill.** A dedupe table of event ids makes the ledger exact only if it reaches back to
  the oldest re-send. A 500-message window (the commit interval) absorbs the crashes; every window up to 10,000
  still leaves 336 accounts wrong; exact needs all 20,000 ids, growing with every event for as long as someone
  might replay that history.
- Negative: on a clean log every applier is exact, and atomic offsets change nothing about the mirror.

## Business Impact
- **Before:** "the consumer is idempotent" is asserted once, tested against crash restarts, and the first manual
  replay or retry-queue drain silently corrupts balances or totals.
- **After:** one run shows, per sink type, which guarantee each applier actually provides under each delivery
  hazard, and what the exact one costs in state.
- **Estimated ROI:** one avoided reconciliation incident on a financial feed (typically days of finance and
  engineering time), and a dedupe store sized on purpose instead of by guess.

## Tech Stack
Python, SQLite (UPSERT with `ON CONFLICT ... WHERE`, explicit `BEGIN` / `ROLLBACK`), numpy, matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (switch each hazard on and off, change the seed):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything (about 1 minute): `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb && python3 -m pytest -q`

## Learning Connection
Built while studying stream-processing delivery semantics (at-least-once, idempotent consumers, transactional
offsets) alongside the pipeline-correctness series.
Applies: scoring a consumer against every delivery path, not only the crash restart it was designed for.

## Impact Note
- **Who benefits:** data engineers running CDC into warehouses or operational stores; owners of finance feeds where
  a double-counted event is money.
- **Potential risks:** hazard rates (2% retries, one replayed hour, 8 crashes) are assumptions and set the sizes; the
  shape of the result does not depend on them. Real brokers add ordering per partition, compaction and transactional
  producers, none of which are simulated; storage and latency costs of the exact appliers are not priced.
