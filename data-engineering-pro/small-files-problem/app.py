"""Streamlit: pick file layouts, see read calls, MB read and the modelled object-store cost of the same queries."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="Small files", layout="wide")
st.title("The table is two million files")
st.caption("The same 1,000,000 fictional events written as 1 to 4,096 Parquet files, three queries through DuckDB "
           "and pyarrow.dataset, counted by a filesystem that records every file opened, read call and byte. Cost "
           "and remote latency are a model on top of the counts - change the assumptions below.")

seed = st.number_input("Seed", min_value=1, max_value=10_000, value=230, key="seed")
picked = st.multiselect("Layouts", list(E.LAYOUTS), default=list(E.LAYOUTS), key="layouts")
qpd = st.number_input("Queries a day", min_value=1, max_value=1_000_000, value=2000, key="qpd")
fb = st.number_input("First-byte latency (ms)", min_value=1.0, max_value=500.0, value=30.0, key="fb")


@st.cache_data(show_spinner="Writing the layouts and reading them through two readers...")
def go(seed: int, picked: tuple) -> dict:
    return E.run(seed, list(picked), timing=False)


rows = []
if picked:
    r = go(int(seed), tuple(picked))
    a = {**E.ASSUMPTIONS, "first_byte_ms": float(fb)}
    for lay, v in r["layouts"].items():
        for q, m in v["q"].items():
            d = m["duckdb"]
            rem = E.remote_model(d["calls"], d["bytes"], v["files"], a)
            rows.append({"layout": lay, "query": q, "files opened": d["files"], "read calls": d["calls"],
                         "MB read": round(d["bytes"] / 1e6, 2), "correct": d["ok"],
                         "remote s (model)": rem["secs"], "USD a year (model)": round(rem["usd"] * qpd * 365, 2)})
st.dataframe(rows, use_container_width=True)
st.info("Every file costs about two reads (footer, then data) whatever it holds, so request count, cost and "
        "remote latency grow with the FILE count, not the data. Compacting costs about one full query's reads, so "
        "it pays back almost at once - but compacting to one row group makes time-range queries read 5.7x more.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence"):
        st.code(open("evidence.txt").read())
if os.path.exists("small_files.png"):
    st.image("small_files.png")
