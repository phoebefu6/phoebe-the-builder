"""Streamlit: pick WHERE clauses and see which reader pruned, scanned every file, refused, or returned wrong rows."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="Partition pruning", layout="wide")
st.title("The filter did not prune")
st.caption("One Hive-partitioned Parquet table (90 days x 2 regions = 180 files), the same WHERE clauses through "
           "DuckDB, DuckDB with dt left as text, pyarrow.dataset and pandas read_parquet(filters=), counted by a "
           "filesystem that records every file opened and byte read. Fictional events.")

seed = st.number_input("Seed", min_value=1, max_value=10_000, value=229, key="seed")
picked = st.multiselect("Queries", list(E.QUERIES), default=list(E.QUERIES), key="queries")


@st.cache_data(show_spinner="Reading the table through four readers...")
def go(seed: int, picked: tuple) -> dict:
    return E.run(seed, list(picked))


rows = []
if picked:
    r = go(int(seed), tuple(picked))
    for q, v in r["queries"].items():
        row = {"query": q, "rows wanted": v["want_rows"], "files holding them": v["need_files"]}
        for rd in E.READERS:
            m = v[rd]
            row[rd] = ("-" if m is None else "refused" if m["verdict"] == "REFUSED"
                       else f"{m['verdict'].lower()} - {m['files']} files, {m['pct_of_full']}%")
        rows.append(row)
st.dataframe(rows, use_container_width=True)
st.info("Pruning is decided by what the engine can evaluate on partition VALUES: a function or even a Python UDF on "
        "dt still prunes. What breaks it is a filter on a data column (event_ts) instead of dt, an OR with a data "
        "column, or dt left as text and compared with a DATE (a join, a subquery) - and a text dt compared with "
        "'2026-3-1' returns no rows with no error.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("partition_pruning.png"):
    st.image("partition_pruning.png")
