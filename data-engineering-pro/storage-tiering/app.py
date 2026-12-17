"""Streamlit: describe one dataset and see its yearly bill under six lifecycle policies, fee by fee."""

from __future__ import annotations

import os

import explore as E
import numpy as np
import streamlit as st

st.set_page_config(page_title="Storage tiering", layout="wide")
st.title("Cold storage was not cheaper")
st.caption("One year of S3 charges, day by day, after switching a lifecycle rule on over a year of existing data. Rates: AWS "
           "public price list, US East (N. Virginia), 2026-12-14. Your negotiated or regional rates will differ.")

c1, c2, c3 = st.columns(3)
gb = c1.number_input("GB written per day", 0.1, 140.0, 20.0, key="gb", help="Above this, cheaper volume rates start to apply.")
size_kb = c1.number_input("Typical object size (KB)", 1.0, 5_000_000.0, 131_072.0, key="size_kb")
keep = c2.number_input("Days kept before deletion (0 = forever)", 0, 3650, 0, key="keep")
part = c2.slider("Share of the data one read touches", 0.01, 1.0, 1.0, key="part")
warm = c3.number_input("Reads per month, first 30 days", 0.0, 300.0, 30.0, key="warm")
cold = c3.number_input("Reads per month, after 30 days", 0.0, 300.0, 0.1, key="cold")
skip = st.checkbox("Skip objects under 128 KB (S3's default since September 2024)", True, key="skip")

ds = dict(gb=gb, size=size_kb * E.KB, keep=keep or 10**6, part=part,
          reads=lambda age, d: np.where(age < 30, warm, cold) / E.MONTH)
r = E.run(datasets={"yours": ds}, size_filter=skip)["yours"]
base = r["leave in Standard"]["total"]
win = min(r, key=lambda p: r[p]["total"])
m1, m2 = st.columns(2)
m1.metric("Cheapest on the bill", win)
m2.metric("Yearly bill", f"${r[win]['total']:,.0f}", f"{r[win]['total'] - base:,.0f} against Standard", delta_color="inverse")
st.dataframe([{"policy": p, "promised by storage rates": round(v["sticker"], 2), "billed": round(v["total"], 2),
               **{f: round(v["usd"][f], 2) for f in E.FEES}, "partition reads that waited": v["waits"]} for p, v in r.items()],
             use_container_width=True)

st.subheader("Break-even for this object size")
rows = []
for c in list(E.CLASSES)[1:]:
    m, x = E.payback_months(c, ds["size"]), E.reads_to_lose(c, ds["size"])
    rows.append({"class": c, "move repaid in": "never" if m is None else f"{m:,.1f} months",
                 "full reads a month that undo it": "any" if x <= 0 else f"{x:.2f}", "minimum stay, days": E.CLASSES[c]["min_days"]})
st.dataframe(rows, use_container_width=True)

if os.path.exists("storage_tiering.png"):
    st.image("storage_tiering.png")
