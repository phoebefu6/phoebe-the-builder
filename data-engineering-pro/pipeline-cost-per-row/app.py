"""Streamlit: describe one pipeline and see what it costs, what each unit metric says about it, and what a fix saves."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="Pipeline cost per row", layout="wide")
st.title("Which pipeline is expensive?")
st.caption("A model, not a bill: run times are simulated from row counts and the rates in ASSUMPTIONS ($3 a credit, "
           "smallest warehouse, 60 s minimum, 60 s auto-suspend). Your warehouse and prices will differ.")

c1, c2, c3 = st.columns(3)
mode = c1.selectbox("Load type", ["full", "incr", "merge"], key="mode",
                    format_func={"full": "full rebuild", "incr": "incremental", "merge": "merge"}.get)
rows0 = c1.number_input("Rows in the table today", 0.0, 5e9, 40e6, step=1e6, key="rows0")
new = c2.number_input("New rows per day", 0.0, 1e9, 250e3, step=1e3, key="new")
runs = c2.number_input("Refreshes per day", 1, 1440, 24, key="runs")
need = c3.number_input("Refreshes per day readers need (0 = nobody reads it)", 0, 1440, 24, key="need")
reads = c3.number_input("Reads per day downstream", 0, 100_000, 60, key="reads")
can_incr = st.checkbox("The data allows an incremental load", True, key="can_incr")
shared = st.checkbox("Runs on a warehouse that is already busy (no minimum, no idle tail)", False, key="shared")

p = dict(mode=mode, rows0=rows0, new=new, runs=int(runs), need=int(need), reads=int(reads), fail=0.02, can_incr=can_incr)
a = {**E.ASSUMPTIONS, **({"auto_suspend_s": 0.0, "min_billed_s": 0.0} if shared else {})}
r = E.study(pipelines={"yours": p}, a=a)["rows"]["yours"]

m1, m2, m3 = st.columns(3)
m1.metric("Last 30 days", f"${r['m']['total cost']:,.2f}")
m2.metric("Saved by the fix", f"${r['saved']:,.2f}")
m3.metric("Fix", r["fix"])
st.dataframe([{"metric": k, "value": "no reader" if v == float("inf") else round(v, 4),
               "unit": "USD" if k == "total cost" else "USD per million rows" if "row" in k else "USD"}
              for k, v in r["m"].items()], use_container_width=True)
st.caption("Cost per row loaded rewards a full rebuild for loading the whole table again. Compare against the money "
           "a fix saves, not against other pipelines' unit costs.")

if os.path.exists("pipeline_cost.png"):
    st.image("pipeline_cost.png")
