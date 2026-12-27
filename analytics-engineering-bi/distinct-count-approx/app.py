"""Streamlit: pick a true number of distinct ids and see what each real reader returns, then test a weekly change."""

from __future__ import annotations

import explore as E
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Close enough to be wrong", layout="wide")
st.title("Close enough to be wrong")
st.caption("An approximate distinct count is one draw from a range. Fictional random ids; DuckDB and polars are run "
           "live, next to a hand-written HyperLogLog.")

c1, c2 = st.columns(2)
n = int(c1.number_input("True distinct ids", 1, 500_000, 10_000, step=1_000, key="n"))
seed = int(c2.number_input("Seed", 0, 999, 7, key="seed"))
ids = E.fresh_ids(np.random.default_rng(seed), n)
got = E.count_one(ids)
m1, m2, m3 = st.columns(3)
m1.metric("Exact", f"{got['exact']:,d}")
m2.metric("DuckDB approx_count_distinct", f"{got['duckdb']:,d}", f"{got['duckdb'] / got['exact'] - 1:+.1%}")
m3.metric("polars approx_n_unique", f"{got['polars']:,d}", f"{got['polars'] / got['exact'] - 1:+.1%}")
rows = [{"sketch": f"hand-written HLL, {2 ** p:,d} registers", "estimate": round(E.hll(ids, p)),
         "error": f"{E.hll(ids, p) / got['exact'] - 1:+.1%}", "textbook standard error": f"{E.theory(p):.2%}"}
        for p in E.HAND_P]
st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

st.subheader("Did unique visitors grow this week?")
c3, c4, c5 = st.columns(3)
growth = c3.number_input("True growth, %", 0.5, 50.0, 2.0, step=0.5, key="growth") / 100
retained = c4.number_input("Returning visitors, %", 0.0, 100.0, 80.0, step=10.0, key="retained") / 100
sites = int(c5.number_input("Fictional sites", 20, 300, 100, step=20, key="sites"))
rng = np.random.default_rng(seed + 1)
groups = []
for _ in range(sites):
    groups += E.two_weeks(rng, 5_000, growth, retained)
c = E.count_groups(E.table(groups))
wrong = {k: float(((c[k].to_numpy()[1::2] / c[k].to_numpy()[0::2] - 1) < 0).mean()) for k in E.READERS}
m4, m5 = st.columns(2)
m4.metric("DuckDB shows a fall", f"{wrong['duckdb']:.0%}")
m5.metric("polars shows a fall", f"{wrong['polars']:.0%}")
if max(wrong.values()) > 0.05:
    st.error(f"Visitors rose {growth:.1%} at every site. The approximate count reports a fall at "
             f"{max(wrong.values()):.0%} of them: the change is smaller than the error of the count.")
else:
    st.success("The change is larger than the error of both counts: the direction is safe to read.")
st.caption("Each site has 5,000 visitors last week. Rule of thumb: a change is readable when it is several times "
           "the standard error of the reader that counted it.")
