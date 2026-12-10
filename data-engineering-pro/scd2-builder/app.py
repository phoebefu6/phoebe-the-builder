"""Streamlit: switch hazards on and off; see which SCD2 builders still match the true customer history."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="SCD2 builder", layout="wide")
st.title("History was overwritten")
st.caption("Seven ways to build a type-2 customer dimension, scored against a generated true history of 500 fictional "
           "customers over 120 days. With every hazard off, all seven are exact.")

cols = st.columns(len(E.HAZARDS))
chosen = tuple(h for h, col in zip(E.HAZARDS, cols) if col.checkbox(h, value=True, key=h))
seed = int(st.number_input("Seed", min_value=1, max_value=9999, value=225, key="seed"))


@st.cache_data(show_spinner=False)
def run(seed: int, hazards: tuple) -> dict:
    return E.study(seed, hazards, n=500)


res = run(seed, chosen)
table = [{"builder": n, "rows": s["rows"], "versions lost": s["versions lost"],
          "wrong current row": s["customers with a wrong current row"],
          "overlapping": s["customers with overlapping rows"], "wrong as-of answers": s["wrong as-of answers"]}
         for n, s in res.items()]
first = next(iter(res.values()))
exact = sum(r["versions lost"] == 0 and r["wrong as-of answers"] == 0 and r["rows"] == first["true versions"] for r in table)
st.metric("Builders that match the true history", f"{exact} of {len(table)}")
st.caption(f"{first['true versions']:,} true versions, {first['as-of questions']:,} point-in-time questions "
           "(every customer, end of every day).")
st.dataframe(table, width="stretch")
st.info("SQL <> skips a change to or from NULL; pandas != sees one every night. A nightly snapshot cannot hold a version "
        "that did not last to the end of a day. Closing the current row assumes events arrive in order. The builder that "
        "matches keeps every event once, orders by event time and derives the intervals.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (2,000 customers, one hazard at a time, all at once, 30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("scd2_builder.png"):
    st.image("scd2_builder.png")
