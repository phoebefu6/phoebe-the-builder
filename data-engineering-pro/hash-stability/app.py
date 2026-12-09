"""Streamlit: paste one record; see which hashing recipes give it the same key in a new process and after a harmless change."""

from __future__ import annotations

import json
import os

import explore as E
import streamlit as st

st.set_page_config(page_title="Hash stability", layout="wide")
st.title("The dedupe key changed between runs")
st.caption("One record, ten ways to hash it. Each key is computed in fresh Python processes with different hash "
           "seeds, then again after three changes that leave the record meaning the same thing.")

raw = st.text_area("Record (JSON object)", json.dumps({k: v for k, v in E.FLAT.items()}, ensure_ascii=False), height=90)
as_set = st.checkbox("Treat list values as sets", value=True)
try:
    row = json.loads(raw)
    assert isinstance(row, dict) and row
except (ValueError, AssertionError):
    st.error("Paste one JSON object, for example {\"order_id\": \"A-1001\", \"qty\": 3}.")
    st.stop()
if as_set:
    row = {k: (frozenset(map(str, v)) if isinstance(v, list) else v) for k, v in row.items()}

batches = {"base": [row]}
batches.update({label: [fn(row)] for label, fn in E.CHANGES})
runs = [E.worker(batches, seed) for seed in (1, 2, 3)]


def verdict(name: str, label: str) -> str:
    base, got = runs[0][name]["base"], runs[0][name][label]
    if isinstance(base, str) or isinstance(got, str):
        return "error"
    return "same key" if got == base else "KEY CHANGED"


table = []
for name in E.NAMES:
    keys = [r[name]["base"] for r in runs]
    err = isinstance(keys[0], str)
    line = {"recipe": name, "key in process 1": keys[0][:70] if err else keys[0][0][:16],
            "three new processes": "error" if err else ("same key" if len({k[0] for k in keys}) == 1 else "KEY CHANGED")}
    line.update({label: verdict(name, label) for label, _ in E.CHANGES})
    table.append(line)
stable = sum(all(v == "same key" for k, v in line.items() if k not in ("recipe", "key in process 1")) for line in table)
st.metric("Recipes that kept one key through every change", f"{stable} of {len(table)}")
st.dataframe(table, width="stretch")
st.info("The built-in hash() is salted per process. Printed forms and JSON depend on column order, on 3 vs 3.0 and on "
        "how an accent is stored. A key that survives needs a written spec: sorted field names, a type tag per value, "
        "one Unicode form, one number form, and a refusal for types it does not know.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (probe, collisions, 1,000 re-delivered orders, Python against Node, 30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("hash_stability.png"):
    st.image("hash_stability.png")
