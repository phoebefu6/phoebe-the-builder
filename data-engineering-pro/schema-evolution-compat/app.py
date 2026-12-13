"""Streamlit: pick schema changes and see what each real reader does with them, beside the Day 98 registry verdict."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="Schema evolution compatibility", layout="wide")
st.title("The consumer broke")
st.caption("One schema change at a time through Avro, Parquet, JSON (pydantic) and Protobuf, in both directions, "
           "scored against what each reader should have returned. Fictional orders.")

seed = st.number_input("Seed", min_value=1, max_value=10_000, value=228, key="seed")
picked = st.multiselect("Changes", list(E.CHANGES), default=list(E.CHANGES), key="changes")
r = E.run(int(seed), 1000, picked or None) if picked else {}
rows = [{"change": c, "direction": d, "registry says": v["registry"][d],
         **{f: v[d][f]["outcome"].lower() + (f" ({v[d][f]['wrong']})" if v[d][f]["wrong"] else "") for f in E.FORMATS}}
        for c, v in r.items() for d in ("backward", "forward")]
st.dataframe(rows, use_container_width=True)
if r:
    t = E.tally(r)
    st.write(f"{t['cells']} reads: registry said safe and the reader was silently wrong {t['safe_but_silent']} times, "
             f"said safe and the reader refused {t['safe_but_refused']}, said break and the reader was exact "
             f"{t['break_but_exact']}.")
st.info("backward = new consumer reads old data; forward = old consumer reads new data. Compatibility is a property "
        "of the change AND the reader: Avro never returns wrong rows, Parquet and Protobuf fill gaps with nulls or "
        "zeros and carry on.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("schema_evolution_compat.png"):
    st.image("schema_evolution_compat.png")
