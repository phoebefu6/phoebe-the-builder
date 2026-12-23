"""Streamlit: one table of a fictional store chain (or your own CSV), and every 'overall rate' a tool would print."""

from __future__ import annotations

import math

import explore as E
import pandas as pd
import streamlit as st

st.set_page_config(page_title="The dashboard total does not match the rows", layout="wide")
st.title("The dashboard total does not match the rows")
st.caption("Conversion is orders / visits. Averaging the rate column gives every row one vote, however few visits it had.")

up = st.file_uploader("Your own table (CSV with columns visits and orders, one row per group)", type="csv", key="csv")
if up is not None:
    d = pd.read_csv(up)
    if not {"visits", "orders"} <= set(d.columns) or not (d.visits > 0).any():
        st.error("The CSV needs numeric columns visits and orders, with at least one row where visits > 0.")
        st.stop()
    d["rate"] = d.orders / d.visits.where(d.visits > 0)
    d["store"] = range(len(d))
    d["format"] = d["format"] if "format" in d else "all"
else:
    c1, c2, c3 = st.columns(3)
    world = c1.selectbox("Store size and conversion", list(E.WORLDS), key="world")
    closed = c2.slider("Chance a store is closed on a day", 0.0, 0.3, 0.05, 0.01, key="closed")
    seed = int(c3.number_input("Month (seed)", 0, 10_000, 0, key="seed"))
    d = E.make_month(seed, world, closed)

truth = E.true_rate(d)
gap, cov = E.gap_identity(d)
m1, m2, m3 = st.columns(3)
m1.metric("SUM(orders) / SUM(visits)", f"{truth:.2%}")
m2.metric("AVG(rate)", f"{truth + gap:.2%}", f"{gap * 100:+.2f} pp", delta_color="off")
m3.metric("Explained by -cov(visits, rate) / mean(visits)", f"{cov * 100:+.2f} pp")
if abs(gap) * 100 >= 0.5:
    st.error(f"AVG(rate) reads {'high' if gap > 0 else 'low'} by {abs(gap) * 100:.2f} pp: "
             f"{'small' if gap > 0 else 'large'} rows convert better, and each row gets one vote.")
else:
    st.success(f"AVG(rate) is within {abs(gap) * 100:.2f} pp here, because row size and rate are barely related. "
               "That can change next month; SUM / SUM cannot drift.")

rows = [{"reader": E.READERS[k], "answer": "nan" if math.isnan(v) else f"{v:.2%}",
         "gap (pp)": None if math.isnan(v) else round((v - truth) * 100, 2)} for k, v in E.read_all(d).items()]
st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
st.caption("Every answer is what DuckDB, SQLite, pandas or NumPy returned on this table. The store chain is fictional.")
