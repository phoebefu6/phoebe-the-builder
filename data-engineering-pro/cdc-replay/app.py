"""Streamlit: switch the three delivery hazards on and off and see what each of nine appliers gets wrong."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="CDC replay", layout="wide")
st.title("The replay double-counted")
st.caption("20,000 fictional change events on 2,000 accounts; every applier is SQL run in SQLite. "
           "Mirror = current balances, ledger = summed amounts.")

seed = st.number_input("Seed", min_value=1, max_value=10_000, value=226, key="seed")
hz = st.multiselect("Delivery hazards", E.HAZARDS, default=E.HAZARDS, key="hazards")
r = E.run(int(seed), tuple(hz))
st.write(f"Log: {r['log']:,} messages ({r['kinds']['retry']} retried late, {r['kinds']['ops replay']:,} re-sent), "
         f"{r['crashes']} consumer crashes.")
rows = []
for name, v in r["appliers"].items():
    if name.startswith("mirror"):
        wrong = v["stale"] + v["zombie"] + v["missing"]
        detail = f"stale {v['stale']}, zombie {v['zombie']}, missing {v['missing']}"
    else:
        wrong = v["accounts_wrong"]
        detail = f"over {v['over']:,}, under {v['under']:,}"
    rows.append({"applier": name, "wrong": wrong, "detail": detail, "ids held": v["ids_held"]})
st.dataframe(rows, use_container_width=True)
st.info("Only two appliers are exact under every hazard: the mirror with LSN guard + tombstones, and the ledger "
        "that keeps every event id it has ever applied.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("cdc_replay.png"):
    st.image("cdc_replay.png")
