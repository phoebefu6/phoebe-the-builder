# Revenue Moved After the Close

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/analytics-engineering-bi/fx-conversion-timing/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=analytics-engineering-bi/fx-conversion-timing/demo.ipynb)

> Finance and the dashboard report different revenue for the same month from the same invoices, because each one converted foreign currency at a different exchange rate, and the dashboard's figure for a closed month keeps moving.

![left: the monthly gap of four rate conventions against the invoice-date rate over 24 months, the monthly average within 0.04%, the month-end rate 0.63% away on average and the payment-date rate 0.89%; right: full-year 2025 revenue as a dashboard converting at today's rate shows it on each day of 2026, falling from 28.64 million to 27.42 million and back](fx_timing.png)

## The short version

One fictional ledger of 9,600 invoices in four currencies over 24 months is converted to USD by every common rate
convention. Every month repeats the same invoices, so local sales are exactly flat and every movement in USD comes
from the rate. Every number is in `evidence.txt`.

The rates are simulated, not market data: a seeded random walk with no drift and an assumed yearly volatility of 7%
to 10%. The currency codes are labels. There is no single true USD figure, so every gap is measured against the rate
on the invoice date.

| Revenue converted at | What happens |
|---|---|
| Monthly average rate | 0.04% from the invoice-date figure in a typical month |
| Month-end rate | 0.63% away on average, 1.71% in the widest month |
| Prior month-end rate | 0.58% away on average, 1.73% in the widest month |
| Rate on the payment date | 0.89% away on average, 3.11% in the widest month |
| Today's rate, applied to all history | a closed month moves 0.93% within 30 days and 1.74% within 90 |
| A rate stored with two decimals | revenue in the currency quoted near 0.0067 is overstated by +61.969% |

## What it found

- **The conventions agree on the total and disagree on the month.** Over 24 months the month-end rate lands -0.01%
  from invoice-date conversion. In single months it is up to 1.71% away, and in December 2025 the five conventions
  spread 3.33% apart.
- **A flat business shows growth.** At fixed rates growth is 0.00% every month. At invoice-date rates the months run
  from -2.25% to +1.48%, and the four booking conventions do not all agree on the direction in 15 of 23 months.
- **Converting history at today's rate restates every closed period.** A closed month read 30 days later has moved
  by 1% or more in 10 of 24 months. Full-year 2025 read through 2026 ranges over 4.45% and changes on 261 of 365
  days.
- **The monthly average is close only when billing is spread out.** With 90% of invoices raised in the last three
  days its gap grows from 0.04% to 0.52%, and the month-end rate becomes the closer one at 0.14%.
- **Booked value and cash differ on most invoices.** Paid 30 to 60 days later, 71.5% of invoices settle more than
  1% away from the booked value and 28.1% more than 3% away. Months run from -3.11% to +1.43%.
- **Rate precision breaks small quotes.** In a DuckDB DECIMAL column with two decimals, 0.0067 is stored as 0.01.
  With four decimals the total is off +0.044% but one invoice by up to 0.868%. Quoting units per USD is accurate at
  two decimals.

**Negative results and limits.** Which monthly average is used hardly matters: business days only moves a month by
0.0253% and averaging the inverse quote by 0.0092%. Realised differences on payment net to -0.14% over two years,
because the simulated rates have no drift; a trending currency would not net out. Every gap scales in line with
volatility (the month-end gap is 0.63% at the assumed volatility and 1.28% at double), so the sizes here depend on
the assumed volatility and on one rate path. Over 20 other paths the month-end gap runs from 0.37% to 0.83%.

**Not run here.** Real market rates. Accounting standards on which rate is allowed. Unrealised revaluation of open
balances. Hedging. Engines other than DuckDB for the stored-rate study.

## Business Impact
- **Before:** finance and the dashboard report different revenue for the same month, and each month-end someone
  reconciles them by hand.
- **After:** one convention is written into the metric definition, the USD value is stored at booking, and a
  constant-currency view is labelled as one.
- **Estimated ROI:** an assumption, not a measurement: one "why does the dashboard not match finance" reconciliation
  avoided per month-end.

## Tech Stack
Python, DuckDB, pandas, NumPy, matplotlib, Streamlit, pytest, Docker.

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
Built for the analytics and BI track of the FDE portfolio.
Applies: metric definition for multi-currency revenue, restatement control, decimal precision in a rate table.

## Impact Note
- **Who benefits:** analytics engineers and finance partners who own a multi-currency revenue metric.
- **Potential risks:** the sizes come from simulated rates with assumed volatility. Do not quote them as market
  facts; rerun the method on your own ledger and rate table.
