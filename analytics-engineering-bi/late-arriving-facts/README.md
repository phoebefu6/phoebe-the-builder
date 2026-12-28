# Last Month's Number Changed

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/analytics-engineering-bi/late-arriving-facts/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=analytics-engineering-bi/late-arriving-facts/demo.ipynb)

> The month closed, the number went to the board, and a week later the dashboard showed a different one, because orders keep reaching the warehouse after the month they belong to has ended.

![left: the share of a month's final revenue held in the warehouse by days after month-end, 97.77% at month-end, 99.50% three days later, 99.84% after fourteen days; right: the daily chart on one evening, where the newest three days show 93%, 88% and 65% of their final figures](late_facts.png)

## The short version

A fictional shop stamps every order with the day it happened and the day it reached the warehouse. Each way of
producing "the month's number" is run in DuckDB 1.5.3 on the same 262,992 orders over 21 months. The truth is the sum
of every order once all of them have landed. Every number is in `evidence.txt`.

The feed lags are assumptions, not measurements: web orders (70%) land the same day, store orders (20%) the next
day, marketplace orders (10%) after three days, and 1.5% of all orders are late corrections that land 4 to 60 days
after the event.

| How the number is produced | What happens |
|---|---|
| Snapshot at month-end | 2.23% short on average, 3.02% in the worst month |
| Snapshot at month-end + 3 days | 0.50% short; still restated by more than 0.25% in 20 of 21 months |
| Snapshot at month-end + 7 days | 0.34% short |
| Month-to-date on day 3, against last month recomputed today | pace reads 18.32 pp too low, wrong direction in 10 of 21 months |
| Month-to-date on day 3, against last month as it stood on its day 3 | pace right to +0.13 pp |
| Latest 7 days against the 7 before, read each evening | shows a fall on 625 of 638 days; sales truly fell on 321 |
| Booked by arrival date | never restates; month total off by 0.31% on average |
| Loader with a high-water mark, no lookback | 31.11% of revenue never loads |
| The same loader with a 3-day lookback | 1.49% never loads |

## What it found

- **A three-day lag on a tenth of orders moves the month by 2%.** The month-end snapshot is 2.23% short. With 30% of
  orders on the three-day feed it is 4.01% short, and with all of them 10.37%.
- **The weekday the month ends on changes the size.** February 2026 ends on a Saturday and is 3.02% short. June 2026
  ends on a Tuesday and is 1.77% short. Weekends sell more, so more revenue is still in transit.
- **Waiting three days removes the feeds, not the corrections.** At month-end the marketplace feed owns 41.8% of the
  gap, the store feed 29.3% and late corrections 28.9%. Three days later late corrections own all of it.
- **The month-to-date pace is wrong only when the two sides are read at different ages.** On day 3 the figure is
  18.05% short. Against last month as it stood on its own day 3 the lag cancels. Against last month recomputed today
  it reads 18.32 pp too low on day 3 and still 2.65 pp too low on day 25.
- **The daily chart dips at the right edge every day.** Today's bar holds 68.9% of its final revenue and yesterday's
  88.8%. Of 317 evenings when the latest week was truly up, the chart showed it down on 304. Leaving out the newest
  three days cuts the gap from -7.73 pp to -0.59 pp.
- **A loader can turn late into never.** A daily load that keeps rows newer than the newest event date it holds
  drops every store, marketplace and correction row: 81,782 of 262,992 orders. A 3-day lookback loses the 1.49% in
  corrections, a 14-day lookback 0.49%. A lookback that inserts without deleting the window first counts revenue
  +245.0%.
- **One late file is worse than the usual lag.** When the store feed for 26 to 30 June lands on 6 July, June closed
  at + 3 days is 3.92% short against 0.38% in a normal June, and a loader with a 3-day lookback never loads 4.81% of
  that month. A 7-day lookback still loses 3.15%.
- **A month takes weeks to finish.** A month holds 99.90% of its final number 18.2 days after it ends on average, 26
  days at the longest.

**Negative results and limits.** The lag does no harm to a comparison when both sides are the same age: the
like-for-like month-to-date pace is within 0.13 pp on every day tested. Booking by arrival date is a sound way to
never restate; its error is small (largest +0.71%, the month after the December peak) because the amount leaving
each month is close to the amount entering. The close table is close to arithmetic: the shortfall is the revenue of
the last days times the share still in transit. The value is in the pace, right-edge and loader studies, which follow
from it and are less obvious. Every figure depends on the assumed lags. With your own lag distribution the method
holds and the numbers change.

**Not run here.** Restatements that lower a number (refunds, cancellations, deduplication). Slowly changing
dimensions arriving after their facts. Streaming watermarks, which `data-engineering-pro/watermark-lateness` covers.
Accounting rules on period cut-off. Warehouses other than DuckDB.

## Business Impact
- **Before:** the month is closed on the first working day, the number is restated later, and each restatement
  costs an explanation to finance and a little trust in the dashboard.
- **After:** the arrival lag of each feed is measured, the close day is chosen from the restatement the business
  accepts, month-to-date is compared like for like, and the loader's lookback covers the longest lag seen.
- **Estimated ROI:** an assumption, not a measurement: one "why did last month change" investigation avoided per
  month-end.

## Tech Stack
Python, DuckDB, pandas, NumPy, matplotlib, Streamlit, pytest, Docker.

## Demo

**[Run the interactive demo notebook →](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (set the slow feed's share, its lag and the close day):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Reproduce every number: `python evidence.py && python make_chart.py && python build_notebook.py`.

## Learning Connection
Built while studying analytics engineering and metric design.
Applies: event time against load time, snapshot against recomputed measures, sizing an incremental lookback window.

## Impact Note
- **Who benefits:** analysts, BI owners and finance partners who report a monthly number from data that arrives late.
- **Potential risks:** the lags here are invented. Do not quote these percentages for a real business; measure the
  lag of each real feed and rerun the study.
