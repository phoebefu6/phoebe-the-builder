# SCD2 Builder: History Was Overwritten

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/scd2-builder/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/scd2-builder/demo.ipynb)

> We keep customer history so we can ask what tier someone was on in March, and the answer is wrong: seven ways to build that history all pass the clean test, and six of them lose versions or give wrong past answers once the data has nulls, same-day changes, late events or deletes.

![Wrong point-in-time answers per SCD2 builder](scd2_builder.png)

## What it measures

A generator writes the true version history of 2,000 fictional customers over 120 days (5,695 versions), then
delivers it two ways: nightly snapshots and a change-event feed. Seven builders turn a delivery into a type-2
dimension. Each one is scored against the truth on versions lost, row count, wrong current rows, overlapping rows
and 240,000 point-in-time questions (every customer, end of every day). The two SQL builders run in SQLite and the
pandas builder uses real pandas comparisons, so the NULL behaviour is the engine's own.

| Builder | Wrong answers, every hazard at once | Versions lost, of 5,695 |
|---|---:|---:|
| snapshot diff, SQL `<>` | 20,230 | 1,129 |
| snapshot diff, pandas `!=` | 4,617 | 716 |
| snapshot diff, null-safe + deletes | 92 | 717 |
| events, stamped at load time | 3,596 | 682 |
| events, close-current at event time | 3,106 | 65 |
| events, close-current, drop late | 11 | 65 |
| events, rebuild by event time | 0 | 0 |

## What it found

- **The clean fixture passes all seven.** With one change per customer per day, no nulls, nothing late and no
  deletes, every builder reproduces the history exactly.
- **`<>` and `!=` fail in opposite directions.** SQL `<>` is NULL when either side is NULL, so a phone going from
  missing to a number is not a change: 473 versions lost, 19,498 wrong answers. pandas `!=` says a missing phone
  never equals a missing phone, so every such customer gets a new version every night: 71,162 extra rows and no
  wrong answer.
- **A nightly snapshot cannot hold what did not last the day.** 716 versions start and end inside one day. Same-day
  changes cost the snapshot builders 726 versions and zero end-of-day answers.
- **Close-the-current-row assumes events arrive in order.** Late events alone give 842 wrong answers when stamped
  at load time and 232 when closed at event time. With same-day changes and deletes in the same feed the load-time
  stamp reaches 3,596.
- **Dropping late events is tidy and still loses them:** 11 wrong answers, 65 versions gone.
- **Deletes stay current forever** in the two builders that never close a missing key: 4,772 wrong answers.
- **A replayed batch changed no answers** in this study. It only added 44 rows to the two builders with no guard.
- **The one that matched** keeps every event once, orders by event time and derives the intervals: 5,695 rows,
  nothing lost, nothing wrong, in all 30 seeds. The SQL `<>` builder ranged 18,372-22,224 wrong answers.

Not measured: how often real feeds are late, replayed or skipped. The rates here (8% of events late, two replayed
batches, three missed nights, 6% of customers deleted) are assumptions. The direction of each result does not
depend on them; the sizes do. The event-time rebuild also needs the full event log kept, which costs storage this
study does not price.

## Business Impact
- **Before:** The SCD2 load passes its tests, and months later a point-in-time report disagrees with the source and nobody can say which rows are wrong.
- **After:** Each builder is scored against a known history, hazard by hazard, so the team can see which pattern loses what before it is in production.
- **Estimated ROI:** One avoided history backfill (typically days of engineer time plus a restated report).

## Tech Stack
Python 3.11, SQLite (stdlib `sqlite3`), pandas, numpy, matplotlib, Streamlit, pytest. No external database.

## Demo

**[Run the interactive demo notebook →](demo.ipynb)** — pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app:
```bash
pip install -r requirements.txt
streamlit run app.py
```

Reproduce the study and the chart:
```bash
python evidence.py && python make_chart.py && python build_notebook.py
pytest -q
```

## Learning Connection
Built while studying dimensional modelling and change data capture (Data Engineering Pro).
Applies: type-2 slowly changing dimensions, effective dating, NULL-safe comparison, event time against load time, idempotent rebuilds.

## Impact Note
- **Who benefits:** Data engineers and analytics engineers who own a customer or product dimension that reports join to by date.
- **Potential risks:** The hazard rates are invented, so the counts are not a forecast for any real feed. All customers, cities and phone numbers are fictional.
