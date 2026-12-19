"""Streamlit: edit the assumptions register and watch the value case move. Every row is attackable on its own."""

from __future__ import annotations

import os

import explore as E
import numpy as np
import streamlit as st

st.set_page_config(page_title="Data ROI model", layout="wide")
st.title("Is the data team worth it?")
st.caption("A fictional team and fictional numbers. Every dollar is a product of rows in the register below, so argue "
           "with a row, not with the total.")

c1, c2 = st.columns(2)
cost = c1.number_input("Team cost a year, USD", 100_000.0, 50e6, E.TEAM_COST, step=100_000.0, key="cost")
stance = c2.selectbox("Stance", ["point", "floor", "hostile"], key="stance",
                      format_func={"point": "the team's numbers", "floor": "evidence floor (opinions at the CFO's low)",
                                   "hostile": "hostile (every row at its low)"}.get)
reg = [dict(r) for r in E.REGISTER]
ini = st.selectbox("Knock one initiative's opinion rows to their low", ["(none)"] + list(E.INITIATIVES), key="knock")
if ini != "(none)":
    for r in reg:
        if r["ini"] == ini and r["ev"] == "opinion":
            r["point"] = r["low"]

v = E.stance(stance, reg)
tot = E.total(v)
sim = E.simulate_shared(n=5_000, register=reg)
m1, m2, m3 = st.columns(3)
m1.metric("Annual value", f"${tot / 1e6:,.2f}M")
m2.metric("ROI", f"{tot / cost:.2f}x")
m3.metric("P(ROI < 1), opinions move together", f"{(sim < cost).mean():.1%}")

st.subheader("Per initiative")
st.dataframe([{"initiative": n, "value USD": round(x)} for n, x in E.value(v).items()], use_container_width=True)
st.subheader("Assumptions register")
st.dataframe([{k: r[k] for k in ("ini", "label", "point", "low", "high", "ev")} for r in reg], use_container_width=True)
st.subheader("What to measure first")
st.write(", ".join(f"{r['key']} (break-even at {r['roi']:.2f}x)" for r in E.rescue(reg, cost)) or
         "already above 1x at the evidence floor")
st.caption(f"Median of the ranges: {np.median(sim) / cost:.2f}x. The overlap cap stops three retention claims from "
           "adding up to more than the retention gain finance measured.")
if os.path.exists("roi_case.png"):
    st.image("roi_case.png")
