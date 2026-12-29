"""Streamlit: set how volatile the currencies are and when invoices are raised, and see how far the conventions part."""

from __future__ import annotations

import explore as E
import pandas as pd
import streamlit as st

LABEL = {"avg": "monthly average rate", "month_end": "month-end rate", "prior_month_end": "prior month-end rate",
         "payment": "rate on the payment date"}

st.set_page_config(page_title="Revenue moved after the close", layout="wide")
st.title("Revenue moved after the close")
st.caption("A fictional ledger in four currencies, exactly flat in local terms, converted to USD by each common rate "
           "convention. Rates are simulated, not market data. Every gap is against the rate on the invoice date.")

c1, c2, c3, c4 = st.columns(4)
vol = c1.number_input("Volatility, x the assumed 7% to 10% a year", 0.25, 4.0, 1.0, step=0.25, key="vol")
late = c2.number_input("Invoices raised in the last 3 days, %", 0.0, 100.0, 0.0, step=10.0, key="late") / 100
after = int(c3.number_input("Closed month re-read after, days", 1, 180, 30, key="after"))
limit = c4.number_input("Movement you can accept, %", 0.05, 10.0, 0.5, step=0.05, key="limit") / 100

rates, led = E.make_rates(vol_scale=vol), E.make_ledger(end_loaded=late)
g = E.gap_table(E.monthly(led, rates)).drop(index="spot")
move = E.restatement(led, rates, [after]).move.abs()
m1, m2, m3 = st.columns(3)
m1.metric("Closest convention to the invoice-date rate", LABEL[g.mean_abs.idxmin()], f"{g.mean_abs.min():.2%} mean gap",
          delta_color="off")
m2.metric("History at today's rate: mean move", f"{move.mean():.2%}")
m3.metric("Largest month", f"{move.max():.2%}")
if move.max() > limit:
    st.error(f"A dashboard that converts history at today's rate moves a closed month by up to {move.max():.2%} within "
             f"{after} days, more than the {limit:.2%} you accept. Store the USD value at the booking rate instead.")
else:
    st.success(f"Read again {after} days later, every closed month stays within {limit:.2%}.")
st.dataframe(pd.DataFrame({"revenue converted at": [LABEL[m] for m in g.index],
                           "mean monthly gap": [f"{v:.2%}" for v in g.mean_abs],
                           "largest month": [f"{v:.2%}" for v in g.max_abs],
                           "24-month total": [f"{v:+.2%}" for v in g.total]}), hide_index=True, width="stretch")
st.caption("Assumptions: 400 invoices a month in EUR, GBP, JPY and AUD labels, paid 30 to 60 days after the invoice "
           "date; rates follow a seeded random walk with no drift. 24 fictional months.")
