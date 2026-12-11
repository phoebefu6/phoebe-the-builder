"""Streamlit: switch the three lateness hazards on and off and see what each watermark strategy drops and how long it waits."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="Watermark lateness", layout="wide")
st.title("The late events never landed")
st.caption("One fictional day of courier events, four regions = four partitions, revenue per 5-minute event-time "
           "window, scored against the truth.")

seed = st.number_input("Seed", min_value=1, max_value=10_000, value=227, key="seed")
hz = st.multiselect("Hazards", E.HAZARDS, default=E.HAZARDS, key="hazards")
r = E.run(int(seed), tuple(hz))
st.write(f"{r['events']:,} events, {r['late_over_2min']:,} arrive more than 2 minutes late.")
rows = [{"strategy": k, "events dropped": v["dropped"], "revenue lost %": v["dropped_pct"],
         "underground couriers lost %": v["under_dropped_pct"], "windows first wrong": v["first_wrong"],
         "windows final wrong": v["final_wrong"], "wait p99 s": v["lat_p99"], "corrections": v["updates"]}
        for k, v in r["strategies"].items()]
st.dataframe(rows, use_container_width=True)
st.info("A global watermark drops a stalled partition's backlog; a per-partition minimum waits on an idle one; an "
        "idleness timeout cannot tell the two apart. Only allowed lateness with corrections (or a batch) is exact.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("watermark_lateness.png"):
    st.image("watermark_lateness.png")
