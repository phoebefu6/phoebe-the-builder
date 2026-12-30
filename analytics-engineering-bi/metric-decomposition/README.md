# Which Driver Moved It?

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/analytics-engineering-bi/metric-decomposition/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=analytics-engineering-bi/metric-decomposition/demo.ipynb)

> Revenue moved, three drivers moved with it, and the bridge slide names a different main driver depending on which bar the analyst put first, or leaves part of the change with no owner at all.

![left: one revenue change of +48.1k split between visits, conversion and order value, each driver shown with the range of bars it gets over the six waterfall orders and markers for the one-at-a-time, Shapley and log-mean bridges; right: as the typical change per driver grows from 2% to 40%, the share of cases where the waterfall orders name different largest bars rises from 2.1% to 30.4% and the median left over of the one-at-a-time bridge from 1.3% to 25.0%](bridges.png)

## The short version

Revenue = visits x conversion x order value. When all three move at once, the change has to be split between them.
This build runs every common split on the same fictional changes: the one-at-a-time bridge, the waterfall in each
bar order, the average of all orders (Shapley) and the log-mean method (LMDI). Every number is in `evidence.txt`.

All data is fictional and seeded: 5,000 before/after pairs per size of change, each driver changing independently.
A joint change has no true split between its drivers, so the bridges are compared with each other, not with a right
answer. This is not a decomposer (`kpi-tree` in this repo already is one); it measures how far the choice of bridge
moves the answer.

| Bridge | What happens when drivers move about 10% each |
|---|---|
| One at a time, others held at before | median 6.28% of the change left with no owner; a tenth or more in 34.5% of cases |
| Waterfall, order chosen by the analyst | adds up; the six orders name different largest bars in 9.3% of cases |
| One at a time, stretched to add up | adds up; a bar gets the opposite sign to Shapley in 2.4% of cases |
| Average of all orders (Shapley) | adds up, no order to choose, works with zero and negative drivers |
| Log-mean (LMDI) | adds up, within 0.081% of Shapley, no answer when a driver is zero or negative |

## What it found

- **One change, two main drivers.** Visits +15.0%, conversion -5.0%, order value +16.0%. The waterfall adds up in
  every order, and visits is the largest bar in 3 of 6 orders while order value is in the other 3 of 6. Order
  value's bar runs from 56.9% to 68.8% of the change.
- **The one-at-a-time bridge does not add up.** The median left over is 1.26% of the change when drivers move 2%
  each, 6.28% at 10% and 24.99% at 40%. In 4.5% of cases at 10% the left over is larger than the change itself,
  because the drivers pulled in opposite directions. Holding the others at the after value leaves the opposite sign
  in 99.5% of cases.
- **The waterfall order matters more as changes grow.** The six orders name different largest bars in 2.1% of cases
  at 2% per driver, 17.1% at 20% and 30.4% at 40%. At 10% the widest bar swings by 25% or more of the change in
  21.0% of cases.
- **The yearly bridge is not the sum of the monthly bridges.** Both add up to the same yearly change. The widest bar
  differs by a median of 12.1% of the change for a fixed-order waterfall, 9.4% for Shapley and 9.2% for LMDI.
- **Zero and negative drivers break the log method.** On 300 fictional product lines with new launches and negative
  margins, LMDI has no answer on 72 of 300 lines holding 30.5% of the absolute profit change. Shapley answers on
  300 of 300. On new lines a units-first waterfall gives units from 45.5% to 288.1% of the change.

**Negative results and limits.** Shapley and LMDI nearly agree: they name different largest bars in 0.00% of cases
at 10% per driver and 0.48% at 40%, so the choice between those two rarely matters on positive drivers. With positive
drivers a waterfall bar never changes sign with the order (0.0% at every size). Splitting conversion into two rates
does not move LMDI's bar for visits (0.000%) and moves Shapley's by a median of 0.027%. No method removes the gap
between the yearly and the summed monthly bridge. The drivers here change independently; correlated drivers would
give different sizes.

**Not run here.** Additive trees and mix effects across segments (see `segment-mover`). Ratio metrics with a sum in
the denominator. Trees with more than four drivers. Real company data.

## Business Impact
- **Before:** the bridge slide changes its story when someone reorders the bars, or carries an "other" bar nobody
  can explain.
- **After:** one bridge is written into the metric definition: Shapley by default, a waterfall only with a stated,
  fixed order.
- **Estimated ROI:** an assumption, not a measurement: one review meeting a month not spent arguing which driver
  was the main one.

## Tech Stack
Python, NumPy, pandas, matplotlib, Streamlit, pytest, Docker.

## Demo

**[Run the interactive demo notebook](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges
above to run it live.

For the Streamlit app:
```bash
pip install -r requirements.txt
streamlit run app.py
```

To reproduce every number: `python evidence.py`, then `python make_chart.py` and `pytest -q`.

## Learning Connection
Built for the KPI governance track of the FDE portfolio.
Applies: driver-tree attribution, Shapley values, log-mean Divisia decomposition, stating the method in a metric
definition.

## Impact Note
- **Who benefits:** analysts and finance partners who present a "what moved the number" bridge.
- **Potential risks:** no bridge is the true split. Shapley is a convention too; presenting it as the cause of the
  change would overstate what the arithmetic can show.
