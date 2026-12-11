# The Late Events Never Landed

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/watermark-lateness/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/watermark-lateness/demo.ipynb)

> One region's producer stalled for 25 minutes at the dinner peak; when it caught up, the live revenue dashboard threw away every one of those orders without an error, and couriers working underground lost 39% of their revenue every day.

![watermark lateness](watermark_lateness.png)

## The short version

A streaming job publishing revenue per 5-minute window has to decide when a window is finished. It decides with a
watermark ("nothing older than this is still coming") and silently drops whatever arrives after. This build sends
one fictional day of courier events (a food-delivery app, seeded `Generator(227)`, 59,254 events, four regions =
four input partitions) through eight strategies and scores each against the true revenue per window. Three ordinary
hazards:

- **offline couriers:** 5% of events come from couriers working underground; their app queues events until it
  reconnects (60% delayed, mean 10 minutes, up to 2 hours);
- **producer stall:** region 1's producer buffers 18:00-18:25 and flushes it, in order, at 18:25;
- **idle partition:** region 3 closes 01:00-06:00, so its partition carries nothing.

The watermark semantics follow the engines' documented behaviour - global max event time minus a delay (Spark's
`withWatermark`), and the minimum over input partitions with an optional idleness timeout (Flink, Beam) - simulated
in numpy, not run on the engines. Every number is in `evidence.txt`.

| strategy (all three hazards) | events dropped | revenue lost | underground couriers lost | windows wrong (first / final) | p99 wait |
|---|---|---|---|---|---|
| processing-time windows | 0 | 0% | 0% | 286 / 286 of 288 | 0 s |
| global watermark, 10 s | 2,086 | 3.57% | 46.6% | 260 / 260 | 25 s |
| global watermark, 2 min | 1,835 | 3.16% | 39.1% | 248 / 248 | 2m20s |
| global watermark, 30 min | 67 | 0.12% | 2.3% | 56 / 56 | 30m17s |
| per-partition min, 2 min | 1,018 | 1.72% | 34.1% | 203 / 203 | **4h46m** |
| per-partition min, 2 min, idle 1 min | 1,814 | 3.12% | 38.3% | 245 / 245 | 3m11s |
| per-partition min + idle + 2 h updates | **0** | 0% | 0% | 245 / **0** (1,814 corrections) | 3m11s |
| nightly batch at 01:00 | 0 | 0% | 0% | 0 / 0 | 24h40m |

## What it found

- **A global watermark drops a stalled partition's backlog whole.** The other three regions keep moving it, so all
  705 buffered dinner-peak events from region 1 land behind it: 22.7% of that window's revenue missing, the same at a
  10-second or a 2-minute delay. Only a delay longer than the stall (30 minutes) saves them.
- **A per-partition minimum saves the backlog and then waits on an idle partition.** It drops nothing from the stall
  (it waits up to 25 minutes), but with region 3 closed overnight it holds every night window for hours: p99 wait
  4h46m.
- **The idleness timeout cannot tell idle from stalled.** Marking a silent partition idle after 1 minute removes the
  overnight wait and drops exactly the same 705 stalled events as the global watermark. A partition with no traffic
  and a partition whose producer is stuck look identical from the consumer.
- **Late data is not random.** Underground couriers are 5% of events and lose 39.1% of their revenue under a
  2-minute watermark; everyone else loses 1.25% (all of it the stall). "96.8% complete" hides a group that is short
  by more than a third. The delay curve is flat to 2 minutes, then 30 minutes recovers almost everything (0.12%
  lost) and exact needs 2 hours.
- **Exact live numbers cost corrections.** Allowed lateness of 2 hours with updates ends with 0 wrong windows in all
  30 seeds, but its first published answer is wrong in 245 of 288 windows and it sends 1,814 corrections downstream.
  Every consumer has to accept a changed number.
- **Processing-time windows lose nothing and are wrong almost everywhere:** 286 of 288 windows, the worst +123%,
  because the stall's 25 minutes are booked to 18:25.
- Negative: on a clean day a 2-minute delay is exact for every watermark strategy; a 10-second global delay drops 22
  events to ordinary network jitter.

## Business Impact
- **Before:** the watermark delay is set once to "a couple of minutes", the dashboard looks complete, and a producer
  outage or an offline segment quietly vanishes from the live numbers and every report built on them.
- **After:** one run shows, per strategy, what is dropped, who loses it, and what waiting or correcting costs, so
  the delay, the idleness timeout and the allowed lateness are chosen against the actual late-arrival profile.
- **Estimated ROI:** one avoided "why does finance's number not match the live dashboard" investigation (typically
  days across data and finance) and a courier-pay or SLA metric that no longer under-reports the offline group.

## Tech Stack
Python, numpy (vectorised watermarks over the arrival-ordered log), matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (switch each hazard on and off, change the seed):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything (under 30 seconds): `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb && python3 -m pytest -q`

## Learning Connection
Built while studying stream-processing time semantics (event time, watermarks, allowed lateness, idleness)
alongside the pipeline-correctness series.
Applies: scoring a streaming job against the late-arrival hazards it will actually meet, not only network jitter.

## Impact Note
- **Who benefits:** data engineers running event-time aggregations (Spark, Flink, Beam, ksqlDB); owners of live
  revenue, ops or pay dashboards fed by mobile clients.
- **Potential risks:** hazard rates (5% underground, a 25-minute stall, a 5-hour closure) are assumptions and set the
  sizes; the mechanisms do not depend on them. Engines are simulated from their documented semantics, not run;
  per-key state cost of the 2-hour allowed lateness is not priced. Every value is fictional.
