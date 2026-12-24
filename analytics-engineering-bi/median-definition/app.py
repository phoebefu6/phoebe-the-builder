"""Streamlit: one column (fictional, pasted or uploaded) and what every reader calls its median, p90 or p95."""

from __future__ import annotations

import re

import explore as E
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Two tools, two medians", layout="wide")
st.title("Two tools, two medians")
st.caption("The same column and the same percentile, asked of ten real readers.")

pasted = st.text_area("Your own numbers (separated by commas, spaces or new lines)", key="nums",
                      placeholder="12, 14, 15, 18 ...")
c1, c2, c3 = st.columns(3)
pct = c1.selectbox("Percentile", [50, 75, 90, 95, 99], key="pct")
n = int(c2.number_input("Fictional tickets", 2, 20_000, 20, key="n"))
seed = int(c3.number_input("Seed", 0, 10_000, 0, key="seed"))

if pasted.strip():
    try:
        x = np.array([float(v) for v in re.split(r"[,;\s]+", pasted.strip()) if v])
    except ValueError:
        st.error("Some of that is not a number. Use a full stop for decimals.")
        st.stop()
    if len(x) < 2 or not np.isfinite(x).all():
        st.error("Give at least two finite numbers. NaN is left out on purpose: the readers do not agree on it either.")
        st.stop()
else:
    x = E.column(np.random.default_rng(seed), n)

q = E.read_all(x, pct / 100)
lo, hi = min(q.values()), max(q.values())
m1, m2, m3 = st.columns(3)
m1.metric("Lowest answer", f"{lo:,.2f}")
m2.metric("Highest answer", f"{hi:,.2f}")
m3.metric("Different answers", len({round(v, 2) for v in q.values()}))

limit = st.number_input("Target: at most", value=float(round((lo + hi) / 2, 2)), key="limit")
passed = [k for k, v in q.items() if v <= limit]
if 0 < len(passed) < len(q):
    st.error(f"{len(passed)} of {len(q)} readers say the target is met. Write the definition next to the target.")
else:
    st.success("Every reader gives the same verdict on this target.")

st.dataframe(pd.DataFrame([{"reader": E.READERS[k], f"p{pct}": round(v, 3), "meets target": v <= limit,
                            "above the largest value": v > x.max()} for k, v in q.items()]),
             hide_index=True, use_container_width=True)
st.subheader("The nine Hyndman-Fan definitions")
st.dataframe(pd.DataFrame([{"type": t, "NumPy method": E.TYPES[t], f"p{pct}": round(v, 3)}
                           for t, v in E.by_type(x, pct / 100).items()]), hide_index=True, use_container_width=True)
