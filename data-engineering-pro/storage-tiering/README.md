# Cold Storage Was Not Cheaper

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/storage-tiering/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/storage-tiering/demo.ipynb)

> The price list said cold storage would cut the bill by three quarters. A year later it was down by one quarter, because nobody had counted what it costs to move the data, read it back, or delete it early.

![left: the cut each policy promises against the cut on the bill; right: each dataset's bill under each policy as a share of Standard](storage_tiering.png)

## The short version

NOT a retention tool (see built `retention-enforcer`, Day 96) or a bill split (`warehouse-cost-attribution`, Day 161):
this build asks whether **moving data to a colder class pays at all**, once every fee is counted.

Six fictional datasets (45 GB a day kept for good, plus 100 GB a day of snapshots kept 35 days) go through six lifecycle
policies. The bill is added up day by day for the first year after the rule is switched on, over a year of existing data.
The same reads hit every policy. Rates are the AWS public price list for US East (N. Virginia), published 2026-12-14;
the minimum stays and size rules are from the S3 user guide. Every number below is in `evidence.txt`.

| policy | promised by storage rates | on the bill | partition reads that waited for a restore |
|---|---|---|---|
| leave in Standard | - | $7,841 | 0 |
| Infrequent Access at 30 days | 39% off | 14% off | 0 |
| textbook: IA 30, Glacier 90, Deep Archive 180 | 74% off | 26% off | 7,826 |
| Glacier Instant Retrieval at 30 days | 70% off | 8% off | 0 |
| Deep Archive at 30 days | 81% off | 23% off | 10,169 |
| Intelligent-Tiering | 66% off | **36% off** | 0 |
| **best policy per dataset, no waiting** | | **47% off** ($4,135) | 0 |

## What it found

- **The cheapest class is not the cheapest bill.** Deep Archive promises the most and comes third of five.
- **Re-read data pays to come back.** The training set is read in full every two weeks. Under the textbook rule its storage
  falls from $2,269 to $383 and its reading bill rises to $2,683. Glacier Instant Retrieval nearly doubles its total (196%).
- **Short-lived data pays for days it was gone.** Snapshots deleted at day 35 spend five days in a class with a 30-day
  minimum. The textbook rule adds $374 of early-deletion charges, and every fixed rule costs more than doing nothing.
- **Small objects can never win.** Moving is charged per object, and the archive classes add 40 KB to each one. A 20 KB
  object repays its move to Deep Archive after **19.5 years**; in the two instant classes it never does, because it is
  billed as 128 KB.
- **S3's newer default protects you from that.** Since September 2024, lifecycle rules skip objects under 128 KB. Switch
  that off and the textbook rule turns the logs' $369 into **$5,106**. Pack the logs into 128 MB objects first and the same
  rule costs $84, packing compute not included.
- **Where the promise is true:** the audit trail. Large, kept for good, never read: Deep Archive costs 13% of Standard.
- **One backfill is expensive.** Reading the whole lake once takes back 72% of the year's saving under Glacier Instant
  Retrieval and 13% to 28% under the others. Intelligent-Tiering has no retrieval fee, but a read moves everything back to
  the top tier, which adds $525, the most of any policy.
- **Year two is better, but not for everyone.** The textbook rule reaches 49% off and Intelligent-Tiering 52%. The
  snapshots stay dearer under every fixed rule.

Break-even lines, from the rates alone:

| class | smallest object whose move is repaid in 12 months | full reads a month that cancel the saving |
|---|---|---|
| Infrequent Access | 108 KB | 1.05 |
| Glacier Instant Retrieval | 98 KB | 0.63 |
| Glacier Flexible Retrieval | 151 KB | 1.24 |
| Deep Archive | 208 KB | 0.86 |

All 10 seeds pick the same winner for every dataset, and the textbook cut stays between 26.2% and 26.4%. The engine is
checked against a second implementation written separately, for every dataset and policy.

Limits: a read touches every object in a daily partition, which is how a lake is queried but not how a photo store is.
Restores use the standard speed and keep a copy for seven days. Uploads, requests to list, and data transfer are left out
because they are the same under every policy. Volume discounts above 50 TB are ignored. The size of the gap depends on this
mix of datasets; the break-even lines do not.

## Business Impact
- **Before:** one lifecycle rule for the whole bucket, justified by the storage column of the price list.
- **After:** a rule per dataset, from three questions: how big are the objects, how long do they live, how often is old
  data re-read.
- **Estimated ROI:** on this fictional lake, choosing per dataset saves $3,705 a year against $2,068 for the textbook rule,
  with no read waiting for a restore.

## Tech Stack
Python, numpy, matplotlib, Streamlit. No cloud account or API key needed.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (describe your own dataset: size, lifetime, reads):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything (under a minute): `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb && python3 -m pytest -q`

## Learning Connection
Built while studying FinOps and object storage pricing on the data-platform-economics track.
Applies: turning a price list into a full cost model, and checking it against an independent implementation.

## Impact Note
- **Who benefits:** platform and FinOps leads about to switch on a lifecycle rule.
- **Potential risks:** rates change and differ by region and contract. Put your own in `CLASSES` before acting. Access logs
  from a quiet year understate the cost of the next backfill. All datasets are fictional.
