"""Streamlit: set how much revenue rides a slow feed and when the month is closed, and see how short the number is."""

from __future__ import annotations

import explore as E
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Last month's number changed", layout="wide")
st.title("Last month's number changed")
st.caption("A fictional shop whose orders reach the warehouse after they happen. Each month's number is taken as a "
           "snapshot in DuckDB and compared with the final figure once every order has landed.")

c1, c2, c3, c4 = st.columns(4)
share = c1.number_input("Orders on the slow feed, %", 0.0, 100.0, 10.0, step=5.0, key="share") / 100
lag = int(c2.number_input("Slow feed lag, days", 0, 10, 3, key="lag"))
close = int(c3.number_input("Number taken, days after month-end", 0, 30, 0, key="close"))
limit = c4.number_input("Restatement you can accept, %", 0.05, 5.0, 0.5, step=0.05, key="limit") / 100

feeds = {k: v for k, v in {"web": ((1 - share) * 7 / 9, 0), "store": ((1 - share) * 2 / 9, 1),
                           "marketplace": (share, lag)}.items() if v[0] > 0}
con = E.connect(E.make_orders(start="2026-01-01", days=240, per_day=150, feeds=feeds))
ks = sorted({0, 1, 2, 3, 5, 7, 14, 30, close})
t = E.close_table(con, ks, first="2026-02-01", last="2026-06-01")
t["short"] = 1 - t.seen / t.final
now = t[t.k == close]
m1, m2, m3 = st.columns(3)
m1.metric("Mean shortfall at this close", f"{now.short.mean():.2%}")
m2.metric("Largest month", f"{now.short.max():.2%}")
m3.metric("Later restated upward by", f"{(now.final - now.seen).mean():,.0f} a month")
if now.short.max() > limit:
    safe = [k for k in ks if t.short[t.k == k].max() <= limit]
    hint = f"The first close that stays inside it is month-end + {safe[0]} days." if safe else \
        "No close within 30 days stays inside it: the late corrections are larger than the limit."
    st.error(f"Closed {close} days after month-end, the number is restated by up to {now.short.max():.2%}, "
             f"more than the {limit:.2%} you accept. {hint}")
else:
    st.success(f"Closed {close} days after month-end, every month stays within {limit:.2%} of its final number.")
table = t.groupby("k").short.agg(["mean", "max"]).reset_index()
st.dataframe(pd.DataFrame({"number taken": [f"month-end + {k} d" for k in table.k],
                           "mean shortfall": [f"{v:.2%}" for v in table["mean"]],
                           "largest month": [f"{v:.2%}" for v in table["max"]]}), hide_index=True, width="stretch")
st.caption("Assumptions: web orders land the same day, store orders the next day, 1.5% of all orders are late "
           "corrections that land 4 to 60 days after the event. Four fictional months, Feb to May 2026.")
